import contextlib, hashlib, io, json, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights as rights
import artifact_nested_java_headers as headers
import nested_jar_audit as nested
import artifact_nested_compat as compat
import additional_variant_pairs_probe as variants
import bbe_sodium_mixin_probe as bbe

def archive(files):
 b=io.BytesIO()
 with zipfile.ZipFile(b,'w') as z:
  for name,data in files.items():z.writestr(name,data)
 return b.getvalue()

class NestedAliasRightsTests(unittest.TestCase):
 def setUp(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name)
  self.child=archive({'META-INF/neoforge.mods.toml':'[[mods]]\nmodId="nested"\nversion="1"\n','A.class':b'\xca\xfe\xba\xbe\x00\x00\x00\x41'})
  self.sha=hashlib.sha256(self.child).hexdigest()
  self.policy={'record_ids':frozenset(),'sha256':frozenset([self.sha]),'reason':'fixture'}
 def row(self,files):
  p=self.base/'fixture.jar';p.write_bytes(archive(files))
  return {'record_id':'manifest:000001','name':'Fixture','sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'path':p.relative_to(ROOT).as_posix(),'source_url':'https://example.org/fixture.jar'}
 def guard_inner(self):
  original=zipfile.ZipFile;held=self.sha
  def checked(value,*args,**kwargs):
   if isinstance(value,io.BytesIO) and hashlib.sha256(value.getvalue()).hexdigest()==held:
    raise AssertionError('held child archive opened')
   return original(value,*args,**kwargs)
  return patch.object(zipfile,'ZipFile',side_effect=checked)
 def test_nested_inventory_skips_held_child_without_opening(self):
  row=self.row({'embedded.jar':self.child})
  with self.guard_inner():result=nested.inspect_parent(row,self.policy)
  item=result['nested'][0];self.assertEqual(item['sha256'],self.sha);self.assertEqual(item['metadata'],{});self.assertIsNone(item['class_scan']);self.assertTrue(result['scan_incomplete']);self.assertIn('rights review hold',item['errors'][0])
 def test_nested_header_scanner_skips_held_child_without_opening(self):
  row=self.row({'embedded.jar':self.child})
  with patch.object(rights,'load_policy',return_value=self.policy),self.guard_inner():summary,parent=headers.scan([row],'fixture')
  item=parent['nested'][0];self.assertEqual(item['sha256'],self.sha);self.assertIn('rights review hold',item['error']);self.assertEqual(item['headers_attempted'],0);self.assertTrue(summary['scan_incomplete'])
 def test_lightload_probe_stops_before_held_child_zip(self):
  row=self.row({'META-INF/MANIFEST.MF':'Manifest-Version: 1.0\n','META-INF/services/net.neoforged.neoforgespi.locating.IModFileCandidateLocator':'example.Locator\n','META-INF/lightload/lightload-game.jar':self.child})
  with self.guard_inner(),self.assertRaises(rights.RightsHoldError):variants.scan_bootstrap(ROOT/row['path'],row['record_id'],row['sha256'],self.policy)
 def test_sodium_probe_stops_before_held_child_zip(self):
  name='META-INF/jarjar/net.caffeinemc.sodium-neoforge-0.8.13+mc1.21.1-mod.jar';outer=archive({name:self.child})
  with self.guard_inner(),self.assertRaises(rights.RightsHoldError):bbe.sodium_hashes(outer,'0.8.13',[],self.policy)
 def test_bbe_probe_checks_parent_hold_before_opening_bytes(self):
  held={'record_ids':frozenset(['manifest:001194']),'sha256':frozenset(),'reason':'fixture'}
  with patch.object(rights,'load_policy',return_value=held),patch.object(bbe,'verified_bytes',side_effect=AssertionError('held file opened')):
   with self.assertRaises(rights.RightsHoldError):bbe.build()
 def test_backlog_held_id_hash_blocks_child_for_all_three_scans(self):
  backlog=self.base/'backlog.jsonl';backlog.write_text(json.dumps({'record_id':'excluded:000161','sha256':self.sha})+'\n',encoding='utf-8')
  row=self.row({'embedded.jar':self.child})
  parent={'record_id':row['record_id'],'sha256':row['sha256'],'source_url':row['source_url'],'dependency_metadata_source':compat.META,'declared_mod_versions':{'outer':'1'},'declared_dependencies':{'outer':[{'modId':'inner','versionRange':'[1,)'}]}}
  inv={'record_id':row['record_id'],'parent_sha256':row['sha256'],'nested':[{'path':'embedded.jar','sha256':self.sha,'metadata':{compat.META:{'mods':[{'modId':'inner','version':'1'}]}}}]}
  with patch.object(rights,'BACKLOG_PATH',backlog),self.guard_inner():
   policy=rights.load_policy_with_backlog([row]);result=nested.inspect_parent(row,policy)
   summary,headers_parent=headers.scan([row],'fixture')
   pairs=compat.build([parent],[inv])
  self.assertIn('rights review hold',result['nested'][0]['errors'][0])
  self.assertIn('rights review hold',headers_parent['nested'][0]['error'])
  self.assertEqual(summary['totals']['candidates'],1)
  self.assertEqual(pairs,[])
 def test_shared_coverage_reports_held_child_without_held_parent(self):
  backlog=self.base/'backlog.jsonl';backlog.write_text(json.dumps({'record_id':'excluded:000161','sha256':self.sha})+'\n',encoding='utf-8')
  row=self.row({'embedded.jar':self.child});catalog=self.base/'catalog.jsonl';catalog.write_text(json.dumps(row)+'\n',encoding='utf-8');out=self.base/'nested.jsonl';overlaps=self.base/'overlaps.jsonl'
  with patch.object(rights,'BACKLOG_PATH',backlog),patch.object(nested,'CATALOG',catalog),patch.object(nested,'OUTPUT',out),patch.object(nested,'OVERLAPS',overlaps),patch.object(sys,'argv',['nested','--write']),self.guard_inner(),contextlib.redirect_stdout(io.StringIO()):
   self.assertEqual(0,nested.main())
  coverage=json.loads(overlaps.read_text(encoding='utf-8').splitlines()[0]);self.assertEqual([],coverage['rights_hold_skipped']);self.assertTrue(coverage['scan_incomplete']);self.assertEqual(self.sha,coverage['rights_hold_nested_skipped'][0]['nested_sha256'])
 def test_backlog_missing_malformed_or_held_digest_missing_fails_closed(self):
  backlog=self.base/'backlog.jsonl'
  with patch.object(rights,'BACKLOG_PATH',backlog):
   with self.assertRaisesRegex(ValueError,'backlog'):rights.load_policy_with_backlog([])
   backlog.write_text('{"record_id":"excluded:000161"}\n',encoding='utf-8')
   with self.assertRaisesRegex(ValueError,'held candidate lacks'):rights.load_policy_with_backlog([])
   backlog.write_text('{"record_id":"x","record_id":"y"}\n',encoding='utf-8')
   with self.assertRaisesRegex(ValueError,'duplicate'):rights.load_policy_with_backlog([])
 def test_shared_coordinate_report_omits_held_child_alias(self):
  declaration={'identifier':{'group':'example','artifact':'lib'},'version':{'artifactVersion':'1','range':'[1,)'}}
  child={'path':'embedded.jar','sha256':self.sha,'declaration':declaration}
  rows=[{'record_id':'manifest:000001','parent_sha256':'a'*64,'nested':[child]},{'record_id':'manifest:000002','parent_sha256':'b'*64,'nested':[child]}]
  self.assertEqual([],nested.find_shared(rows,self.policy))
  self.assertEqual(1,len(nested.find_shared(rows,{'record_ids':frozenset(),'sha256':frozenset(),'reason':'fixture'})))
 def test_downstream_comparison_drops_stale_held_child_metadata(self):
  parent={'record_id':'manifest:000001','sha256':'a'*64,'source_url':'https://example.org/a.jar','dependency_metadata_source':compat.META,'declared_mod_versions':{'outer':'1'},'declared_dependencies':{'outer':[{'modId':'inner','versionRange':'[1,)'}]}}
  inventory={'record_id':parent['record_id'],'parent_sha256':parent['sha256'],'nested':[{'path':'held.jar','sha256':self.sha,'metadata':{compat.META:{'mods':[{'modId':'inner','version':'1'}]}}}]}
  with patch.object(rights,'load_policy',return_value=self.policy):self.assertEqual([],compat.build([parent],[inventory]))
  with patch.object(rights,'load_policy',return_value={'record_ids':frozenset(),'sha256':frozenset(),'reason':'fixture'}):self.assertEqual(1,len(compat.build([parent],[inventory])))

if __name__=='__main__':unittest.main()
