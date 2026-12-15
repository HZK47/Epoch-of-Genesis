import contextlib,importlib.util,json,os,tempfile,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG')); path=Path(os.environ.get('EOG_TEST_LOOKUP',str(ROOT/'tools/agent/static_evidence_lookup.py')))
spec=importlib.util.spec_from_file_location('static_lookup',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.t.cleanup);self.state=Path(self.t.name);(self.state/'results').mkdir();(self.state/'reports').mkdir()
  self.rid='manifest:000001';self.sha='a'*64;self.item={'record_id':self.rid,'name':'Fixture','sha256':self.sha,'path':'.cache/mod-research/artifacts/manifest-000001--'+self.sha+'.jar','source_url':'https://example.org/a.jar','size_bytes':42}
  self.projection={'class_scan':{'scanned':3,'skipped_due_to_limits':1}};self.report={'schema':'eog-static-jar-audit/v1','errors':[],'artifact':{'record_id_supplied':self.rid,'sha256':self.sha,'source_url_supplied':self.item['source_url'],'size_bytes':42,'path':self.item['path']}}
  content=json.dumps(self.report).encode();self.report_sha=m.batch.digest(content);self.receipt='b'*64;self.report_path=self.state/'reports'/(m.batch.item_key(self.item)+'--'+self.report_sha+'.json');self.report_path.write_bytes(content)
  self.result_path=self.state/'results'/(m.batch.item_key(self.item)+'.json');self.outcome={'status':'audited_static_candidate','report':self.report_path.relative_to(ROOT).as_posix(),'report_sha256':self.report_sha,'receipt_sha256':self.receipt,'projection':self.projection};self.save()
  self.owners=self.state/'owners';self.owners.mkdir();self.owner_file=self.owners/'mod_manifest.csv';self.owner_file.write_text('Mod,Link\nFixture,https://example.org/project\n',encoding='utf-8')
  self.research=[{'record_id':self.rid,'research_list':'manifest','name':'Fixture','source_link':'https://example.org/project'}]
  for obj,name,value in [(m,'OWNER_BASE',self.owners),(m.batch,'read_rows',lambda path:self.research),(m.batch,'STATE',self.state),(m.importer,'_guard_evidence_read',lambda rid:contextlib.nullcontext()),(m.batch,'evidence_binding',lambda item:self.receipt),(m.importer,'literal_metadata',lambda data:self.projection)]:
   p=mock.patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
 def save(self):self.result_path.write_text(json.dumps({'item':self.item,'attempts':[self.outcome]}))
 def test_lookup_returns_source_and_partial_counts(self):
  row=m.lookup(self.rid)[0];self.assertEqual(row['artifact_source_url'],self.item['source_url']);self.assertEqual(row['static']['class_scan']['skipped_due_to_limits'],1);self.assertIn('not rechecked',row['scope'])
 def test_owner_reordering_fails_before_result_read(self):
  self.owner_file.write_text('Mod,Link\nOther,https://example.org/other\nFixture,https://example.org/project\n',encoding='utf-8')
  with mock.patch.object(m.batch,'raw',side_effect=AssertionError('result read forbidden')):
   with self.assertRaisesRegex(ValueError,'owner_identity_changed'):m.lookup(self.rid)
 def test_owner_link_change_fails_closed(self):
  self.owner_file.write_text('Mod,Link\nFixture,https://example.org/other\n',encoding='utf-8')
  with self.assertRaisesRegex(ValueError,'owner_identity_changed'):m.lookup(self.rid)
 def test_owner_replaced_during_lookup_fails_before_output(self):
  def mutate(item):
   temp=self.owners/'new.csv';temp.write_text('Mod,Link\nOther,https://example.org/other\n',encoding='utf-8');os.replace(temp,self.owner_file);return self.receipt
  with mock.patch.object(m.batch,'evidence_binding',side_effect=mutate):
   with self.assertRaisesRegex(ValueError,'owner_list_changed'):m.lookup(self.rid)
 def test_missing_and_ambiguous_research_identity_fail_closed(self):
  self.research=[]
  with self.assertRaisesRegex(ValueError,'owner_identity_changed'):m.lookup(self.rid)
  self.research=[{'record_id':self.rid,'research_list':'manifest','name':'Fixture','source_link':'https://example.org/project'}]*2
  with self.assertRaisesRegex(ValueError,'owner_identity_changed'):m.lookup(self.rid)
 def test_actual_artifact_url_may_differ_from_owner_project_url(self):
  self.assertNotEqual(self.item['source_url'],self.research[0]['source_link']);self.assertEqual(len(m.lookup(self.rid)),1)
 def test_changed_report_rejected(self):
  self.report_path.write_bytes(b'changed')
  with self.assertRaisesRegex(ValueError,'report_hash_mismatch'):m.lookup(self.rid)
 def test_changed_receipt_and_projection_rejected(self):
  with mock.patch.object(m.batch,'evidence_binding',return_value='c'*64):
   with self.assertRaisesRegex(ValueError,'receipt_binding_changed'):m.lookup(self.rid)
  with mock.patch.object(m.importer,'literal_metadata',return_value={}):
   with self.assertRaisesRegex(ValueError,'projection_mismatch'):m.lookup(self.rid)
 def test_held_record_stops_before_result_read(self):
  @contextlib.contextmanager
  def held(rid):raise ValueError('held');yield
  with mock.patch.object(m.importer,'_guard_evidence_read',held),mock.patch.object(m.batch,'raw',side_effect=AssertionError('read forbidden')):
   with self.assertRaisesRegex(ValueError,'held'):m.lookup(self.rid)
 def test_deferred_result_and_invalid_id(self):
  self.outcome={'status':'deferred'};self.save();self.assertEqual(m.lookup(self.rid),[])
  with self.assertRaisesRegex(ValueError,'invalid_record_id'):m.lookup('../x')
if __name__=='__main__':unittest.main(verbosity=2)