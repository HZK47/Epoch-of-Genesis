import sys
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_nested_compat as report


def fixture():
    source={'record_id':'manifest:1','sha256':'a'*64,'source_url':'https://example.org/sodium.jar','dependency_metadata_source':report.META,
      'declared_mod_versions':{'sodium':'0.8.15'},'declared_dependencies':{'sodium':[{'modId':'veil','type':'incompatible','versionRange':'(,4.5.3)','side':'CLIENT'}]}}
    target={'record_id':'manifest:2','sha256':'b'*64,'source_url':'https://example.org/sable.jar','dependency_metadata_source':report.META,'declared_mod_versions':{'sable':'2.0.6'},'declared_dependencies':{}}
    inv=[{'record_id':'manifest:1','parent_sha256':'a'*64,'nested':[]},
         {'record_id':'manifest:2','parent_sha256':'b'*64,'nested':[{'path':'META-INF/jarjar/veil.jar','sha256':'c'*64,'metadata':{report.META:{'mods':[{'modId':'veil','version':'4.3.2'}]}}}]}]
    return [source,target],inv

class NestedCompatibilityTests(unittest.TestCase):
    def test_declared_incompatibility_and_provenance(self):
        cat,inv=fixture();rows=report.build(cat,inv);self.assertEqual(len(rows),1);r=rows[0]
        self.assertEqual(r['status'],'declared_incompatible_if_present');self.assertEqual(r['declared_side'],'CLIENT')
        self.assertEqual(r['target']['parent_sha256'],'b'*64);self.assertEqual(r['target']['nested_sha256'],'c'*64)
        self.assertEqual(r['target']['nested_path'],'META-INF/jarjar/veil.jar');self.assertIn('unselected',r['scope'])

    def test_outer_and_nested_tables_use_their_own_declared_mod_ids(self):
        cat,inv=fixture()
        cat[0]['declared_dependencies']['wrong_outer']=[{'modId':'veil','versionRange':'[1,)'}]
        inner=inv[1]['nested'][0]['metadata'][report.META]
        inner['dependencies']={'sodium':[{'modId':'sodium','versionRange':'[1,)'}],
                               'veil':[{'modId':'sodium','versionRange':'[1,)'}]}
        rows=report.build(cat,inv)
        self.assertEqual({('sodium',None),('veil','META-INF/jarjar/veil.jar')},
                         {(r['declaring_mod_id'],r['source']['nested_path']) for r in rows})
        policy=report.artifact_rights.load_policy_with_backlog(cat)
        skipped=report.rights_coverage(cat,inv,policy)['unowned_dependency_tables']
        self.assertEqual({('wrong_outer',None),('sodium','META-INF/jarjar/veil.jar')},
                         {(r['declaring_mod_id'],r['nested_path']) for r in skipped})

    def test_numeric_upper_bound_is_exclusive(self):
        cat,inv=fixture();inv[1]['nested'][0]['metadata'][report.META]['mods'][0]['version']='4.5.3'
        self.assertEqual(report.build(cat,inv)[0]['status'],'range_does_not_apply')

    def test_qualifier_remains_unknown(self):
        cat,inv=fixture();inv[1]['nested'][0]['metadata'][report.META]['mods'][0]['version']='4.3.2-beta'
        self.assertEqual(report.build(cat,inv)[0]['status'],'range_unknown')

    def test_legacy_mandatory_does_not_override_neoforge_default(self):
        cat,inv=fixture();d=cat[0]['declared_dependencies']['sodium'][0];d.pop('type');d['mandatory']=False
        self.assertEqual(report.build(cat,inv)[0]['dependency_type'],'required')
        self.assertIs(report.build(cat,inv)[0]['legacy_mandatory'],False)
        self.assertEqual(report.build(cat,inv)[0]['status'],'within_declared_range')

    def test_inventory_identity_mismatch_rejected(self):
        cat,inv=fixture();inv[1]['parent_sha256']='d'*64
        with self.assertRaisesRegex(ValueError,'identities differ'):report.build(cat,inv)

    def test_absent_nested_metadata_is_not_fabricated(self):
        cat,inv=fixture();inv[1]['nested'][0]['metadata']={}
        self.assertEqual(report.build(cat,inv),[])

    def test_unknown_dependency_type_remains_unknown(self):
        cat,inv=fixture();cat[0]['declared_dependencies']['sodium'][0]['type']='custom'
        self.assertEqual(report.build(cat,inv)[0]['status'],'dependency_type_unknown')

if __name__=='__main__':unittest.main()
