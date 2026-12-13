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
                'dependency_metadata_source':metadata,'declared_dependencies':{'test':[dep]}}

    def test_exclusive_upper_bound_flags_project_target(self):
        row=self.fixture({'modId':'minecraft','type':'required','versionRange':'[1.21,1.21.1)'})
        result=mod.build([row],{'minecraft':'1.21.1','neoforge':'21.1.268'},'b'*64)
        self.assertEqual('outside_baseline_range',result[0]['status'])
        self.assertEqual('1.21.1',result[0]['baseline_version'])
        self.assertEqual('BOTH',result[0]['declared_side'])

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
        self.assertEqual(mod.build(rows,baseline,hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest()),report)
        jei=[x for x in report if x['source_record_id']=='manifest:001303' and x['dependency_mod_id']=='minecraft']
        self.assertEqual(1,len(jei)); self.assertEqual('outside_baseline_range',jei[0]['status'])


if __name__=='__main__': unittest.main()
