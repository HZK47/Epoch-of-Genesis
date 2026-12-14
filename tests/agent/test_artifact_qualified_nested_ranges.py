import hashlib,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_qualified_nested_ranges as p
import artifact_rights


class NestedQualifiedTests(unittest.TestCase):
    def setUp(self):
        self.policy=artifact_rights.load_policy()
        self.source={'record_id':'manifest:000001','sha256':'1'*64,'source_url':'https://example.org/source.jar'}
        self.target={'record_id':'manifest:000002','sha256':'2'*64,'source_url':'https://example.org/target.jar'}
        self.src={'record_id':self.source['record_id'],'parent_sha256':self.source['sha256'],'parent_source_url':self.source['source_url'],'nested_path':None,'nested_sha256':None}
        self.dst={'record_id':self.target['record_id'],'parent_sha256':self.target['sha256'],'parent_source_url':self.target['source_url'],'nested_path':'META-INF/jarjar/lib.jar','nested_sha256':'3'*64}
        self.inventory=[{'record_id':self.source['record_id'],'parent_sha256':self.source['sha256'],'nested':[]},
                        {'record_id':self.target['record_id'],'parent_sha256':self.target['sha256'],
                         'nested':[{'path':self.dst['nested_path'],'sha256':self.dst['nested_sha256'],
                                    'metadata':{p.META:'Manifest-Version: 1.0\r\nImplementation-Version: 1.2.\r\n 3-beta\r\n\r\n'}}]}]
        self.pair={'status':'range_unknown','source':self.src,'target':self.dst,'declaring_mod_id':'source',
                   'dependency_mod_id':'target','dependency_type':'required','declared_side':'BOTH',
                   'declared_range':'[1.0,)','target_declared_version':'${file.jarVersion}'}
    def prepare(self):return p.prepare([self.source,self.target],self.inventory,[self.pair],ROOT,self.policy)
    def test_nested_manifest_placeholder_and_folded_value(self):
        rows,pending=self.prepare();self.assertEqual(pending,[(0,'1.2.3-beta','[1.0,)')])
        self.assertEqual(rows[0]['version_origin'],'nested_inventory_manifest_implementation_version')
    def test_unknown_range_and_missing_or_undecodable_manifest_stay_unknown(self):
        self.pair['declared_range']='>=1';rows,pending=self.prepare()
        self.assertFalse(pending);self.assertEqual(rows[0]['reason'],'unsupported_range_syntax')
        self.pair['declared_range']='[1,)'
        for manifest in (None, 'Manifest-Version: 1.0\nImplementation-Version: 1.\ufffd2\n\n'):
            self.inventory[1]['nested'][0]['metadata'][p.META]=manifest
            rows,pending=self.prepare();self.assertFalse(pending)
            self.assertTrue(rows[0]['reason'].startswith('manifest_unavailable_or_invalid'))
    def test_literal_version_is_passed_to_pinned_probe(self):
        self.pair['target_declared_version']='0.8.15+mc1.21.1'
        rows,pending=self.prepare();self.assertEqual(pending,[(0,'0.8.15+mc1.21.1','[1.0,)')])
        self.assertEqual(rows[0]['version_origin'],'declared_mod_version')
    def test_held_target_fails_before_any_manifest_read(self):
        held=next(iter(self.policy['record_ids']));self.target['record_id']=held
        self.dst['record_id']=held;self.inventory[1]['record_id']=held
        with patch.object(p.qualified,'manifest_version',side_effect=AssertionError('opened held artifact')):
            with self.assertRaises(artifact_rights.RightsHoldError):self.prepare()
    def test_provenance_and_ambiguous_nested_identity_fail_closed(self):
        self.dst['parent_source_url']='https://example.org/other.jar'
        with self.assertRaisesRegex(ValueError,'provenance'):self.prepare()
        self.dst['parent_source_url']=self.target['source_url']
        self.inventory[1]['nested'].append(dict(self.inventory[1]['nested'][0]))
        with self.assertRaisesRegex(ValueError,'ambiguous'):self.prepare()
    def test_stale_input_report_fails_closed(self):
        parent=ROOT/'.tmp';parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='nested-qualified-test-',dir=parent) as d:
            root=Path(d);catalog=root/'catalog';catalog.write_text('',encoding='utf-8')
            inv=root/'inventory';inv.write_text('',encoding='utf-8')
            report=root/'compatibility';report.write_text('',encoding='utf-8')
            with (patch.object(p,'ROOT',root),patch.object(p,'CATALOG',catalog),patch.object(p,'INVENTORY',inv),patch.object(p,'INPUT',report),
                  patch.object(p.artifact_rights,'load_policy',return_value={}),patch.object(p.artifact_rights,'held_refs',return_value=[]),
                  patch.object(p.nested,'build',return_value=[])):
                with self.assertRaisesRegex(ValueError,'stale or modified'):p.build(root)
    def test_recorded_report_keeps_selection_and_runtime_uncertain(self):
        report=[json.loads(x) for x in p.OUTPUT.read_text(encoding='utf-8').splitlines()]
        self.assertEqual(report[0]['unknown_pairs'],len(report)-1);self.assertGreater(report[0]['maven_compared'],0)
        self.assertIn('unselected',report[0]['scope']);self.assertIn('runtime compatibility',report[0]['scope'])
        self.assertTrue(report[0]['scan_incomplete']);self.assertGreater(report[0]['inventory_incomplete_parents'],0)
        matches=[x for x in report[1:] if x['source']['record_id']=='manifest:000148' and x['dependency_mod_id']=='ponder' and x['comparison_version']=='1.0.81+mc1.21.1']
        self.assertTrue(matches);self.assertTrue(all(x['maven_range_contains'] is False for x in matches))

if __name__=='__main__':unittest.main()
