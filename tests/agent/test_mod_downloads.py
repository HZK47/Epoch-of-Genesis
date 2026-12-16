import importlib.util,json,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('mod_downloads',ROOT/'tools/agent/mod_downloads.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class DownloadLookupTests(unittest.TestCase):
 def setUp(self):
  (ROOT/'.tmp').mkdir(exist_ok=True);self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  csvdir=self.root/'docs/spec/csv';csvdir.mkdir(parents=True)
  (csvdir/'mod_manifest.csv').write_text('Mod,Link\nExample,https://example.org\nMissing,\n',encoding='utf8')
  for name in ('mods_reserve.csv','mods_excluded.csv'):(csvdir/name).write_text('Mod,Link\n',encoding='utf8')
  self.folder=self.root/'.cache/mod-research/artifacts';self.folder.mkdir(parents=True)
 def test_candidate_receipt_and_missing_count(self):
  digest='a'*64;p=self.folder/('manifest-000001--'+digest+'.jar');p.write_bytes(b'fixture');p.with_suffix('.json').write_text(json.dumps({'record_id':'manifest:000001','name':'Example','sha256':digest,'size_bytes':7,'version':'1','source_url':'https://example.org/a.jar'}))
  records,candidates,unknown=m.inventory(self.root);out=m.summary(records,candidates,unknown,'manifest')
  self.assertEqual((out['records'],out['with_named_candidate'],out['with_matching_receipt'],out['without_named_candidate']),(2,1,1,1))
  self.assertEqual(candidates['manifest:000001'][0]['version'],'1')
 def test_mismatched_receipt_and_secret_url_are_not_trusted(self):
  digest='b'*64;p=self.folder/('manifest-000001--'+digest+'.jar');p.write_bytes(b'fixture')
  receipt={'record_id':'manifest:000001','name':'Wrong','sha256':digest,'source_url':'https://example.org/a?token=private'};p.with_suffix('.json').write_text(json.dumps(receipt))
  _,c,_=m.inventory(self.root);self.assertFalse(c['manifest:000001'][0]['receipt_matches']);self.assertNotIn('source_url',c['manifest:000001'][0])
  receipt['name']='Example';p.with_suffix('.json').write_text(json.dumps(receipt));_,c,_=m.inventory(self.root);self.assertIsNone(c['manifest:000001'][0]['source_url'])
 def test_catalog_can_identify_legacy_names_without_escape(self):
  digest='c'*64;p=self.folder/'manifest-000001-legacy.jar';p.write_bytes(b'fixture')
  catalog=self.root/'docs/research/artifact-catalog.jsonl';catalog.parent.mkdir(parents=True)
  catalog.write_text(json.dumps({'record_id':'manifest:000001','path':p.relative_to(self.root).as_posix(),'sha256':digest,'size_bytes':7,'version':'1'})+'\n'+json.dumps({'record_id':'manifest:000002','path':'../outside.jar','sha256':digest})+'\n')
  records,candidates,_=m.inventory(self.root);out=m.summary(records,candidates,0,'manifest')
  self.assertEqual(out['with_receipt_or_catalog'],1);self.assertTrue(candidates['manifest:000001'][0]['catalog_matches']);self.assertNotIn('manifest:000002',candidates)
 def test_unknown_file_not_assigned_to_a_mod(self):
  (self.folder/'unrelated.jar').write_bytes(b'fixture');records,candidates,unknown=m.inventory(self.root)
  self.assertEqual(unknown,1);self.assertEqual(len(candidates),0)
if __name__=='__main__':unittest.main()
