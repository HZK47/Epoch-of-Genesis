import contextlib
import importlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights as rights
import jar_audit

SCANNERS = ['artifact_resources','artifact_class_overlaps','artifact_mixin_targets',
            'artifact_java_headers','artifact_legacy_datapack_paths','artifact_nested_java_headers']


class RightsPolicyTests(unittest.TestCase):
    def setUp(self):
        (ROOT / '.tmp').mkdir(exist_ok=True)
        policy = rights.load_policy()
        self.sha = sorted(policy['sha256'])[0]
        self.held = {'record_id':'manifest:000180', 'sha256':self.sha,
                     'name':'held', 'source_url':'https://example.org/held.jar', 'path':'not-read.jar'}
        self.alias = dict(self.held, record_id='manifest:000001', name='alias')

    def test_policy_guards_ids_and_same_hash_aliases(self):
        policy = rights.load_policy([self.held, self.alias])
        self.assertTrue(rights.is_held(self.held, policy))
        self.assertTrue(rights.is_held(self.alias, policy))
        with self.assertRaises(rights.RightsHoldError):
            rights.assert_allowed(self.alias, policy)
        self.assertEqual([r['record_id'] for r in rights.held_refs([self.held,self.alias],policy)],
                         ['manifest:000001','manifest:000180'])

    def test_canonical_paths_rejected_before_file_lookup(self):
        path = 'C:/EoG/.cache/mod-research/artifacts/manifest-000180--' + self.sha + '.jar'
        with patch.object(Path, 'is_file', side_effect=AssertionError('must not access held file')):
            with self.assertRaises(rights.RightsHoldError):
                jar_audit.local_path(path)
            with self.assertRaises(rights.RightsHoldError):
                jar_audit.local_path(path.upper())

    def test_missing_or_malformed_policy_fails_closed(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as temp:
            bad = Path(temp)/'policy.json'
            bad.write_text('{"schema":"wrong"}',encoding='utf-8')
            with patch.object(rights,'POLICY_PATH',bad),self.assertRaisesRegex(ValueError,'policy'):
                rights.load_policy()
            bad.write_text('{"schema":"eog-artifact-rights-hold/v1","schema":"eog-artifact-rights-hold/v1"}',encoding='utf-8')
            with patch.object(rights,'POLICY_PATH',bad),self.assertRaisesRegex(ValueError,'duplicate'):
                rights.load_policy()
            bad.unlink()
            with patch.object(rights,'POLICY_PATH',bad),self.assertRaisesRegex(ValueError,'policy'):
                rights.load_policy()

    def test_all_primary_scanners_skip_held_rows_and_hash_aliases_before_path(self):
        for name in SCANNERS:
            with self.subTest(scanner=name):
                module=importlib.import_module(name)
                with patch.object(jar_audit,'local_path',side_effect=AssertionError('held path accessed')):
                    if name == 'artifact_java_headers': rows=module.scan([self.held,self.alias],'fixture')
                    elif name == 'artifact_nested_java_headers': rows=module.scan([self.held,self.alias],'fixture')
                    elif name in ('artifact_class_overlaps','artifact_legacy_datapack_paths'): rows=module.build([self.held,self.alias],'fixture')
                    else: rows=module.build([self.held,self.alias])
                self.assertTrue(rows[0]['scan_incomplete'])
                self.assertEqual(len(rows[0]['rights_hold_skipped']),2)

    def test_nested_main_records_held_parents_and_coverage_without_opening(self):
        import nested_jar_audit as nested
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as temp:
            base=Path(temp)
            catalog=base/'catalog.jsonl'
            output=base/'nested.jsonl'
            overlaps=base/'overlaps.jsonl'
            catalog.write_text(''.join(json.dumps(r)+'\n' for r in [self.held,self.alias]),encoding='utf-8')
            with patch.object(nested,'CATALOG',catalog),patch.object(nested,'OUTPUT',output),patch.object(nested,'OVERLAPS',overlaps),patch.object(sys,'argv',['nested','--write']),patch.object(jar_audit,'local_path',side_effect=AssertionError('held path accessed')),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(nested.main(),0)
            records=[json.loads(x) for x in output.read_text(encoding='utf-8').splitlines()]
            self.assertTrue(all(r['inspection_status']=='rights_review_hold' and r['scan_incomplete'] for r in records))
            coverage=json.loads(overlaps.read_text(encoding='utf-8').splitlines()[0])
            self.assertTrue(coverage['scan_incomplete'])
            self.assertEqual(2,len(coverage['rights_hold_skipped']))

    def test_metadata_comparisons_exclude_held_records_and_aliases(self):
        import artifact_compat as compat
        import artifact_baseline as baseline
        import artifact_loader_range_conflicts as ranges
        import artifact_order_cycles as order
        policy=rights.load_policy([self.held,self.alias])
        held=dict(self.held,mod_ids=['held'],dependency_metadata_source=compat.NEOFORGE_METADATA,
                  declared_mod_versions={'held':'1'},
                  declared_dependencies={'held':[{'modId':'neoforge','versionRange':'[22,)','ordering':'BEFORE'}]})
        alias=dict(held,record_id='manifest:000001')
        normal=dict(held,record_id='manifest:000002',sha256='f'*64,mod_ids=['other'],
                    declared_mod_versions={'other':'1'},
                    declared_dependencies={'other':[{'modId':'neoforge','versionRange':'[21,22)','ordering':'BEFORE'}]})
        rows=[held,alias,normal]
        self.assertEqual([],compat.build([held,alias]))
        self.assertEqual([],baseline.build([held,alias],{'minecraft':'1.21.1','neoforge':'21.1.268'},'lock'))
        report=ranges.build(rows,{'minecraft':'1.21.1','neoforge':'21.1.268'})
        self.assertEqual(2,len(report[0]['rights_hold_skipped']))
        self.assertEqual(1,report[0]['counts']['eligible'])
        ordered=order.analyze(rows,'digest')
        self.assertEqual(2,len(ordered[0]['rights_hold_skipped']))
        self.assertTrue(ordered[0]['scan_incomplete'])
        self.assertEqual(1,ordered[0]['candidate_mod_nodes'])

    def test_data_inventory_and_derived_readers_skip_before_path(self):
        import artifact_data_inventory as inventory
        import nested_jar_audit as nested
        import artifact_tag_replacement as tag
        import artifact_recipe_overlap as recipe
        import artifact_data_map_analysis as datamap
        import uncatalogued_container_audit as uncatalogued
        policy=rights.load_policy([self.held,self.alias])
        with patch.object(jar_audit,'local_path',side_effect=AssertionError('held path accessed')):
            rows=inventory.build([self.held,self.alias])
            self.assertTrue(all(r['scan_incomplete'] and r['json_scan'] is None for r in rows))
            for fn,args in ((nested.inspect_parent,(self.alias,policy)),
                            (tag.read_tag,(self.alias,'x',policy)),
                            (recipe.read_recipe,(self.alias,'x',{},policy)),
                            (datamap.read_map,(self.alias,'x',policy)),
                            (uncatalogued.inspect_one,(ROOT,self.alias['record_id'],self.sha,{},set(),policy))):
                with self.assertRaises(rights.RightsHoldError):
                    fn(*args)


if __name__ == '__main__':
    unittest.main()
