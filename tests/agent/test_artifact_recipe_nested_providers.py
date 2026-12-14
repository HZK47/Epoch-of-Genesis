import copy, hashlib, importlib.util, json, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/agent'))
spec = importlib.util.spec_from_file_location('nested_provider_leads', ROOT/'tools/agent/artifact_recipe_nested_providers.py')
p = importlib.util.module_from_spec(spec); spec.loader.exec_module(p)

class NestedProviderTests(unittest.TestCase):
    def setUp(self):
        self.policy={'record_ids':frozenset(),'sha256':frozenset(),'reason':'fixture'}
        self.catalog=[{'record_id':'manifest:000001','sha256':'a'*64,'source_url':'https://example.org/one.jar'}, {'record_id':'manifest:000002','sha256':'b'*64,'source_url':'https://example.org/two.jar'}]
        lead={'namespace':'sauce','recipe_files':3,'files_without_recognized_root_condition':2}
        self.namespaces=[{'type':'coverage','schema':'eog-recipe-namespace-leads/v1','catalog_sha256_canonical':p.canonical_catalog(self.catalog)}, {'type':'candidate','record_id':'manifest:000001','sha256':'a'*64,'source_url':'https://example.org/one.jar','status':'scanned','scan_incomplete':False,'namespace_leads':[lead]}, {'type':'candidate','record_id':'manifest:000002','sha256':'b'*64,'source_url':'https://example.org/two.jar','status':'scanned','scan_incomplete':False,'namespace_leads':[]}]
        self.child={'path':'META-INF/jarjar/sauce.jar','sha256':'c'*64,'metadata':{p.META:{'mods':[{'modId':'sauce','version':'1'}]}}}
        self.inventory=[{'record_id':'manifest:000001','parent_sha256':'a'*64,'parent_source_url':'https://example.org/one.jar','scan_incomplete':False,'nested':[copy.deepcopy(self.child)]}, {'record_id':'manifest:000002','parent_sha256':'b'*64,'parent_source_url':'https://example.org/two.jar','scan_incomplete':False,'nested':[copy.deepcopy(self.child)]}]
        self.fingerprints={'catalog':'c','namespaces':'n','inventory':'i'}
    def build(self, catalog=None, namespaces=None, inventory=None, policy=None):
        return p.build(catalog or self.catalog, namespaces or self.namespaces, inventory or self.inventory, self.fingerprints, policy or self.policy)
    def test_same_parent_and_other_providers_are_distinct_and_unselected(self):
        result=self.build();self.assertEqual(1,result[0]['matched_candidate_namespace_groups']);self.assertEqual(1,result[0]['same_parent_groups'])
        lead=result[1];self.assertEqual((2,1),(lead['potential_provider_count'],lead['same_parent_provider_count']))
        self.assertEqual('manifest:000001',lead['potential_providers'][0]['record_id']);self.assertIn('unverified',lead['scope'])
    def test_held_child_is_excluded_even_when_parent_allowed(self):
        policy={'record_ids':frozenset(),'sha256':frozenset(['c'*64]),'reason':'fixture'}
        result=self.build(policy=policy);self.assertEqual(0,result[0]['matched_candidate_namespace_groups']);self.assertTrue(result[0]['scan_incomplete']);self.assertEqual(2,len(result[0]['rights_hold_nested_skipped']))
    def test_held_recipe_parent_is_not_reported_even_with_eligible_provider(self):
        policy={'record_ids':frozenset(), 'sha256':frozenset(['a'*64]), 'reason':'fixture'}
        result=self.build(policy=policy)
        self.assertEqual(0,result[0]['matched_candidate_namespace_groups'])
        self.assertEqual([{'record_id':'manifest:000001','sha256':'a'*64}],result[0]['rights_hold_skipped'])
        self.assertTrue(result[0]['scan_incomplete'])
    def test_same_id_different_artifact_is_not_same_parent(self):
        catalog=copy.deepcopy(self.catalog);catalog[1]['record_id']='manifest:000001'
        ns=copy.deepcopy(self.namespaces);ns[0]['catalog_sha256_canonical']=p.canonical_catalog(catalog);ns[2]['record_id']='manifest:000001'
        inv=copy.deepcopy(self.inventory);inv[0]['nested']=[];inv[1]['record_id']='manifest:000001'
        result=self.build(catalog=catalog,namespaces=ns,inventory=inv)
        self.assertEqual(0,result[1]['same_parent_provider_count'])
        self.assertEqual('b'*64,result[1]['potential_providers'][0]['parent_sha256'])
    def test_stale_fingerprints_missing_rows_and_wrong_sources_fail(self):
        ns=copy.deepcopy(self.namespaces);ns[0]['catalog_sha256_canonical']='0'*64
        with self.assertRaisesRegex(ValueError,'differs from catalog'):self.build(namespaces=ns)
        with self.assertRaisesRegex(ValueError,'missing catalog identities'):self.build(inventory=self.inventory[:-1])
        inv=copy.deepcopy(self.inventory);inv[0]['parent_source_url']='https://example.org/wrong.jar'
        with self.assertRaisesRegex(ValueError,'source differs'):self.build(inventory=inv)
    def test_truncation_and_input_incompleteness_are_exposed(self):
        from unittest.mock import patch
        inv=copy.deepcopy(self.inventory);inv[0]['scan_incomplete']=True
        with patch.object(p,'MAX_PROVIDERS_PER_LEAD',1): result=self.build(inventory=inv)
        self.assertEqual(1,result[1]['providers_truncated']);self.assertEqual(1,result[0]['inventory_incomplete_parents']);self.assertTrue(result[0]['scan_incomplete'])
    def test_bounded_jsonl_rejects_duplicates_and_large_files(self):
        from unittest.mock import patch
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as directory:
            path=Path(directory)/'fixture.jsonl';path.write_text('{"x":1,"x":2}\n',encoding='utf-8')
            with self.assertRaises(ValueError):p.read_jsonl(path)
            with patch.object(p,'MAX_BYTES',4),self.assertRaisesRegex(ValueError,'byte limit'):p.read_jsonl(path)

if __name__ == '__main__': unittest.main()
