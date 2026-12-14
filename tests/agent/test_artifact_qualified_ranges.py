import hashlib,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_qualified_ranges as p
import artifact_rights

class QualifiedRangeTests(unittest.TestCase):
    def setUp(self):
        parent=ROOT/'.tmp';parent.mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(prefix='qualified-range-tests-',dir=parent);self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
    def test_only_bracketed_literal_ranges_are_sent_to_maven(self):
        for value in ('[1.2-beta.1,2.0)','(,1.0],[1.2,)','[1.8.4+1.21.1]'):
            self.assertTrue(p.valid_range(value),value)
        for value in ('>=1.2','1.2','any','[${x},)',' [1,2)','[1,2)\n',''):
            self.assertFalse(p.valid_range(value),value)
        self.assertTrue(p.valid_version('0.8.15+mc1.21.1'))
        self.assertFalse(p.valid_version('${file.jarVersion}'))
        self.assertFalse(p.valid_version('v\tgarbage'))
    def test_probe_output_has_exact_ordered_ids_and_safe_statuses(self):
        pending=[(2,'v','[1,)'),(9,'w','[0,)')]
        self.assertEqual(p.parse_output('2\ttrue\n9\tparse_error\n',pending),{2:True,9:None})
        for output in ('2\ttrue\n2\tfalse\n','2\ttrue\n','2\ttrue\n9\tunknown\n','2\ttrue\n10\tfalse\n'):
            with self.assertRaises(ValueError):p.parse_output(output,pending)
    def jar(self,manifest):
        path=self.root/'candidate.jar'
        with zipfile.ZipFile(path,'w') as z:
            if manifest is not None:z.writestr('META-INF/MANIFEST.MF',manifest)
        return {'record_id':'manifest:000001','sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'path':'candidate.jar'}
    def test_placeholder_uses_only_verified_manifest(self):
        row=self.jar('Manifest-Version: 1.0\r\nImplementation-Version: 1.2.\r\n 3-snapshot\r\n\r\n')
        self.assertEqual(p.manifest_version(self.root,row,artifact_rights.load_policy()),'1.2.3-snapshot')
        row['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'SHA-256 mismatch'):p.manifest_version(self.root,row,artifact_rights.load_policy())
    def test_missing_manifest_remains_unknown(self):
        row=self.jar(None)
        with self.assertRaises(KeyError):p.manifest_version(self.root,row,artifact_rights.load_policy())
    def test_held_identity_is_rejected_before_opening(self):
        policy=artifact_rights.load_policy();row={'record_id':next(iter(policy['record_ids'])),'sha256':next(iter(policy['sha256'])),'path':'missing.jar'}
        with patch.object(p.base,'checked',side_effect=AssertionError('opened held artifact')):
            with self.assertRaises(artifact_rights.RightsHoldError):p.manifest_version(self.root,row,policy)
    def make_pair(self,version='1.2.3-beta',expression='[1.0,)'):
        source={'record_id':'manifest:000001','sha256':'1'*64,'source_url':'https://example.org/source.jar'}
        target={'record_id':'manifest:000002','sha256':'2'*64,'source_url':'https://example.org/target.jar','declared_mod_versions':{'targetmod':version}}
        item={'status':'range_unknown','source_record_id':source['record_id'],'source_sha256':source['sha256'],'source_url':source['source_url'],
              'declaring_mod_id':'source','dependency_mod_id':'targetmod','dependency_type':'required','declared_range':expression,'declared_side':'BOTH',
              'target':{'record_id':target['record_id'],'sha256':target['sha256'],'source_url':target['source_url'],'declared_version':version}}
        return source,target,item
    def test_prepare_keeps_non_maven_syntax_unknown(self):
        source,target,item=self.make_pair(expression='>=1.2')
        result,pending=p.prepare([source,target],[item],self.root,artifact_rights.load_policy())
        self.assertEqual(pending,[]);self.assertEqual(result[0]['status'],'unresolved')
        self.assertEqual(result[0]['reason'],'unsupported_range_syntax')
    def test_prepare_rejects_mismatched_catalog_provenance(self):
        source,target,item=self.make_pair();item['target']['declared_version']='different'
        with self.assertRaisesRegex(ValueError,'declared version mismatch'):p.prepare([source,target],[item],self.root,artifact_rights.load_policy())
    def test_stale_pairwise_report_fails_closed(self):
        catalog=self.root/'catalog.jsonl';catalog.write_text('',encoding='utf-8')
        compat=self.root/'compatibility.jsonl';compat.write_text('',encoding='utf-8')
        with (patch.object(p,'ROOT',self.root),patch.object(p,'CATALOG',catalog),patch.object(p,'INPUT',compat),
              patch.object(p.artifact_rights,'load_policy',return_value={}),patch.object(p.artifact_rights,'held_refs',return_value=[]),
              patch.object(p.artifact_compat,'build',return_value=[])):
            with self.assertRaisesRegex(ValueError,'stale or modified'):p.build(self.root)

    def test_recorded_version_controls_and_scope(self):
        rows=[json.loads(x) for x in p.OUTPUT.read_text(encoding='utf-8').splitlines()];self.assertEqual(rows[0]['unknown_pairs'],len(rows)-1)
        self.assertGreater(rows[0]['maven_compared'],0)
        self.assertIn('not established',rows[0]['scope'])
        sodium=[r for r in rows[1:] if r['source_record_id']=='manifest:001237' and r['dependency_mod_id']=='sodium']
        controls={r['comparison_version']:r['maven_range_contains'] for r in sodium}
        for version,expected in {'0.8.12+mc1.21.1':False,'0.8.13+mc1.21.1':False,'0.8.15+mc1.21.1':True}.items():self.assertEqual(controls[version],expected)

if __name__=='__main__':unittest.main()
