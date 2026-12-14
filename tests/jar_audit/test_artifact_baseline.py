"""Check JAR declarations against pinned development versions, without launching Minecraft."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('artifact_baseline',ROOT/'tools/agent/artifact_baseline.py')
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)


class BaselineTests(unittest.TestCase):
    def fixture(self, dep, metadata='META-INF/neoforge.mods.toml'):
        return {'record_id':'manifest:000001','sha256':'a'*64,'source_url':'https://example.org/test.jar',
                'dependency_metadata_source':metadata,'declared_mod_versions':{'test':'1'},'declared_dependencies':{'test':[dep]}}

    def test_exclusive_upper_bound_uses_verified_loader_fallback(self):
        row=self.fixture({'modId':'minecraft','type':'required','versionRange':'[1.21,1.21.1)'})
        result=mod.build([row],{'minecraft':'1.21.1','neoforge':'21.1.268'},'b'*64)
        self.assertEqual('within_loader_fallback_range',result[0]['status'])
        self.assertFalse(result[0]['direct_baseline_match'])
        self.assertEqual('1.21',result[0]['loader_fallback_version'])
        self.assertTrue(result[0]['loader_fallback_applied'])
        self.assertEqual('1.21.1',result[0]['baseline_version'])
        self.assertEqual('BOTH',result[0]['declared_side'])

    def test_fallback_is_scoped_and_preserves_incompatible_semantics(self):
        baseline={'minecraft':'1.21.1','neoforge':'21.1.268'}
        row=self.fixture({'modId':'minecraft','type':'required','versionRange':'[1.20,1.21)'})
        self.assertEqual('outside_baseline_range',mod.build([row],baseline,'x')[0]['status'])
        row=self.fixture({'modId':'minecraft','type':'incompatible','versionRange':'[1.21,1.21.1)'})
        self.assertEqual('declared_incompatible_via_loader_fallback',mod.build([row],baseline,'x')[0]['status'])
        row=self.fixture({'modId':'neoforge','type':'required','versionRange':'[21.0,21.1)'})
        self.assertEqual('within_loader_fallback_range',mod.build([row],baseline,'x')[0]['status'])
        row=self.fixture({'modId':'minecraft','type':'required','versionRange':'[1.21,1.21.1)'})
        different={'minecraft':'1.21.1','neoforge':'21.1.267'}
        unknown=mod.build([row],different,'x')[0]
        self.assertEqual('outside_baseline_range',unknown['status'])
        self.assertIsNone(unknown['loader_fallback_version'])

    def test_chemistry_and_computercraft_candidates_diverge_on_pinned_loader(self):
        baseline={'minecraft':'1.21.1','neoforge':'21.1.268'}
        chemistry=self.fixture({'modId':'neoforge','type':'required','versionRange':'[21.1.200,21.1.248]'})
        computer=self.fixture({'modId':'neoforge','type':'required','versionRange':'[21.1.265,21.2)'})
        chemistry_result=mod.build([chemistry],baseline,'x')[0]
        computer_result=mod.build([computer],baseline,'x')[0]
        self.assertEqual('outside_baseline_range',chemistry_result['status'])
        self.assertFalse(chemistry_result['loader_fallback_match'])
        self.assertEqual('within_baseline_range',computer_result['status'])
        self.assertFalse(mod.in_range('21.1.248','[21.1.265,21.2)'))
        self.assertFalse(mod.in_range('21.1.265','[21.1.200,21.1.248]'))
        self.assertFalse(mod.in_range('21.0.166','[21.1.265,21.2)'))

    def test_unrecognized_versions_and_loader_do_not_assert_compatibility(self):
        row=self.fixture({'modId':'neoforge','versionRange':'21.1.216'})
        baseline={'minecraft':'1.21.1','neoforge':'21.1.268'}
        self.assertEqual('range_unknown',mod.build([row],baseline,'x')[0]['status'])
        row['dependency_metadata_source']='META-INF/mods.toml'
        self.assertEqual('loader_scope_unknown',mod.build([row],baseline,'x')[0]['status'])

    def test_report_matches_current_catalog_and_lf_canonical_lock(self):
        rows=[json.loads(x) for x in mod.CATALOG.read_text(encoding='utf-8').splitlines()]
        raw=mod.LOCK.read_bytes(); baseline=json.loads(raw)['neoforge_mdk']
        report=[json.loads(x) for x in mod.OUTPUT.read_text(encoding='utf-8').splitlines()]
        self.assertEqual('rights_hold_coverage',report[0]['type'])
        self.assertEqual(mod.build(rows,baseline,hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest()),report[1:])
        jei=[x for x in report[1:] if x['source_record_id']=='manifest:001303' and x['dependency_mod_id']=='minecraft']
        by_sha={x['source_sha256']:x for x in jei}
        expected=('792672a26e6f301916d2e234ca90311a3d9bc4ca2681fb2e4b967b07a97f0554',
                  '8aaf547432f1b4958239b036356b910692fe40f858c3073d996f56bbf7c99826',
                  'f7a9de3d7ee07eed8d293a1a1a0f6afaac556eb43c103523457bd07ebb551e7b')
        for sha in expected:
            self.assertIn(sha,by_sha)
            self.assertEqual('within_loader_fallback_range',by_sha[sha]['status'])
            self.assertFalse(by_sha[sha]['direct_baseline_match'])
            self.assertTrue(by_sha[sha]['loader_fallback_match'])


if __name__=='__main__': unittest.main()
