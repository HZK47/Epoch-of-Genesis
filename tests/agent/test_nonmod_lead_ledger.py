import contextlib,importlib.util,json,os,pathlib,sys,tempfile,types,unittest
from unittest import mock

ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'))
MODULE=pathlib.Path(os.environ.get('EOG_TEST_LEAD_LEDGER',str(ROOT/'tools/agent/nonmod_lead_ledger.py')))
spec=importlib.util.spec_from_file_location('lead_ledger_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name);self.state=self.root/'state';self.state.mkdir()
  self.queue=self.state/'queue.json';self.stop=self.state/'stop.requested';self.progress=self.state/'progress.json'
  self.rid='excluded:000001';self.ident={'record_id':self.rid,'name':'Example','research_list':'excluded','original_source_link':''}
  self.source={'owner':'Owner','repo':'Repo','origin':'unconfirmed_related_finding_link','identity_scope':'related_unconfirmed'}
  self.item=dict(self.ident,source=self.source,deferred_reason=None)
  self.job={'record_id':self.rid,'discovery_item':self.item,'discovery_result_sha256':'b'*64,'deferred_reason':None}
  self.lead={'lead_id':'github:owner/repo#readme','receipt_sha256':'c'*64,'response_sha256':'d'*64,'identity_scope':'related_unconfirmed','source_origin':'unconfirmed_related_finding_link'}
  for key,value in [('ROOT',self.root),('STATE',self.state),('QUEUE',self.queue),('STOP',self.stop),('PROGRESS',self.progress)]:
   p=mock.patch.object(m,key,value);p.start();self.addCleanup(p.stop)
  def atomic(path,obj):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj))
  for p in (mock.patch.object(m,'safe',side_effect=lambda p:p),mock.patch.object(m,'atomic',side_effect=atomic)):
   p.start();self.addCleanup(p.stop)
 def test_queue_has_stable_unique_ids_and_no_fabricated_leads(self):
  source={'items':[self.job]};q=m.prepare(source,'a'*64)
  self.assertEqual(q['items'][0]['identity'],self.ident);self.assertEqual(q['items'][0]['identity_sha256'],m.sha(m.canonical(self.ident)))
  with self.assertRaisesRegex(ValueError,'ambiguous_queue_identity'):m.prepare({'items':[self.job,self.job]},'a'*64)
 def test_retry_receipts_do_not_create_distinct_leads_or_failures(self):
  ledger={'leads':{}};m.merge_receipt(ledger,self.lead);m.merge_receipt(ledger,self.lead)
  m.merge_receipt(ledger,dict(self.lead,receipt_sha256='e'*64,response_sha256='f'*64))
  self.assertEqual(ledger['distinct_leads'],1);self.assertEqual(ledger['distinct_verified_source_reads'],0)
  self.assertEqual(len(ledger['leads'][self.lead['lead_id']]['receipts']),2);self.assertEqual(ledger['status'],'unresolved')
 def test_unknown_scope_or_conflicting_identity_is_deferred(self):
  with self.assertRaisesRegex(ValueError,'invalid_lead'):m.merge_receipt({},dict(self.lead,source_origin='model_claim'))
  ledger={};m.merge_receipt(ledger,self.lead)
  with self.assertRaisesRegex(ValueError,'ambiguous_lead_scope'):m.merge_receipt(ledger,dict(self.lead,identity_scope='other'))
 def test_receipt_metadata_is_linked_without_reading_response_body(self):
  discovery_raw=b'{"fixture":true}';q={'items':[self.job],'discovery_queue_sha256':m.sha(b'discovery')}
  job=dict(self.job,discovery_result_sha256=m.sha(discovery_raw));q['items']=[job]
  receipt={'schema':'eog-github-readme-capture/v1','record_id':self.rid,'name':'Example','original_source_link':'','source_origin':self.source['origin'],
   'identity_scope':self.source['identity_scope'],'repository':'Owner/Repo','source_url':'https://api.github.com/repos/Owner/Repo/readme',
   'response_sha256':'d'*64,'discovery_item_sha256':m.sha(m.canonical(self.item))}
  body=json.dumps(receipt).encode();receipt_sha=m.sha(body);rel='.cache/mod-research/source-captures/github-readme/receipts/'+receipt_sha[:2]+'/'+receipt_sha+'.json'
  capture_result={'job':job,'attempts':[{'status':'captured_unverified_source','record_id':self.rid,'identity_scope':self.source['identity_scope'],'response_sha256':'d'*64,'receipt_sha256':receipt_sha,'receipt':rel}]}
  def read(path,limit):
   if path==m.capture.QUEUE:return b'discovery'
   if path.parent==m.capture.RESULTS:return discovery_raw
   if path.parent.name=='results':return json.dumps(capture_result).encode()
   if path.name==receipt_sha+'.json':return body
   raise AssertionError('response body or unexpected path read')
  with mock.patch.object(m.triage,'index_source',return_value=(self.item,self.source,'github:owner/repo')),mock.patch.object(m.triage,'check_repo'),mock.patch.object(m.rights,'check_unchanged'),mock.patch.object(m.capture.discovery,'revalidate_item',return_value=True),mock.patch.object(m.triage,'queue_snapshot',return_value=(q,'a'*64)),mock.patch.object(m.capture,'entry',return_value=(self.item,self.source)),mock.patch.object(m,'raw',side_effect=read):
   result=m.linked_receipt(job,q,'a'*64,{});self.assertEqual(result['lead_id'],'github:owner/repo#readme');self.assertEqual(result['receipt_sha256'],receipt_sha)
   receipt['record_id']='excluded:000002';body=json.dumps(receipt).encode()
   with self.assertRaisesRegex(ValueError,'receipt_hash_mismatch'):m.linked_receipt(job,q,'a'*64,{})
 def test_held_record_does_not_read_any_per_record_evidence(self):
  q={'schema':'eog-nonmod-lead-queue/v1','source_queue_sha256':'a'*64,'items':[{'identity':self.ident,'identity_sha256':m.sha(m.canonical(self.ident))}]};self.queue.write_bytes(m.canonical(q))
  phase=types.SimpleNamespace(phase_locks=lambda:contextlib.nullcontext(),source_complete=lambda:True,nvidia_orphan_exists=lambda:False)
  gate={'statuses':{self.rid:'held'}};out=[]
  def read(path,limit):
   if path==self.queue:return self.queue.read_bytes()
   raise AssertionError('held evidence read')
  with mock.patch.dict(sys.modules,{'github_readme_phase':phase}),mock.patch.object(m.triage,'evidence_guard',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m.state,'hold',side_effect=lambda **k:contextlib.nullcontext()),mock.patch.object(m.rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext(gate)),mock.patch.object(m,'record_outcome',side_effect=lambda *a:out.append(a)),mock.patch.object(m,'raw',side_effect=read):
   self.assertEqual(m.work(q),'queue_exhausted')
  self.assertEqual(out[0][2],'deferred_rights')
 def test_stop_before_guards(self):
  q={'schema':'eog-nonmod-lead-queue/v1','source_queue_sha256':'a'*64,'items':[{'identity':self.ident,'identity_sha256':m.sha(m.canonical(self.ident))}]};self.queue.write_bytes(m.canonical(q));self.stop.write_text('{}')
  with mock.patch.object(m,'raw',side_effect=lambda p,n:p.read_bytes()):self.assertEqual(m.work(q),'stopped')
 def test_incomplete_producers_wait_and_stop_before_any_evidence(self):
  q={'schema':'eog-nonmod-lead-queue/v1','source_queue_sha256':'a'*64,'items':[{'identity':self.ident,'identity_sha256':m.sha(m.canonical(self.ident))}]};self.queue.write_bytes(m.canonical(q))
  phase=types.SimpleNamespace(phase_locks=lambda:contextlib.nullcontext(),source_complete=lambda:False,nvidia_orphan_exists=lambda:False)
  def pause(_):self.stop.write_text('{}')
  with mock.patch.dict(sys.modules,{'github_readme_phase':phase}),mock.patch.object(m,'raw',side_effect=lambda p,n:p.read_bytes()),mock.patch.object(m.time,'sleep',side_effect=pause),mock.patch.object(m.triage,'evidence_guard',side_effect=AssertionError('evidence guard acquired')):
   self.assertEqual(m.work(q),'stopped')
 def test_jar_coordinator_busy_waits_other_runtime_errors_surface(self):
  q={'schema':'eog-nonmod-lead-queue/v1','source_queue_sha256':'a'*64,'items':[{'identity':self.ident,'identity_sha256':m.sha(m.canonical(self.ident))}]};self.queue.write_bytes(m.canonical(q))
  @contextlib.contextmanager
  def busy():raise RuntimeError('coordinator_already_running');yield
  @contextlib.contextmanager
  def unsafe():raise RuntimeError('unsafe_reparse_path');yield
  phase=types.SimpleNamespace(phase_locks=busy,source_complete=lambda:True,nvidia_orphan_exists=lambda:False)
  def pause(_):self.stop.write_text('{}')
  with mock.patch.dict(sys.modules,{'github_readme_phase':phase}),mock.patch.object(m,'raw',side_effect=lambda p,n:p.read_bytes()),mock.patch.object(m.time,'sleep',side_effect=pause):self.assertEqual(m.work(q),'stopped')
  self.stop.unlink();phase.phase_locks=unsafe
  with mock.patch.dict(sys.modules,{'github_readme_phase':phase}),mock.patch.object(m,'raw',side_effect=lambda p,n:p.read_bytes()):
   with self.assertRaisesRegex(RuntimeError,'unsafe_reparse_path'):m.work(q)
 def test_readme_capture_requires_fresh_exhausted_matching_queue(self):
  source=self.root/'readme-source';source.mkdir();q={'items':[self.job]};queue_path=source/'queue.json';queue_path.write_bytes(m.canonical(q));qhash=m.sha(queue_path.read_bytes())
  progress=source/'progress.json';progress.write_text(json.dumps({'status':'running','counts':{'total':1}}))
  with mock.patch.object(m.triage,'SOURCE',source),mock.patch.object(m.triage,'queue_snapshot',return_value=(q,qhash)),mock.patch.object(m,'raw',side_effect=lambda p,n:p.read_bytes()):
   self.assertFalse(m.readme_capture_complete(q,qhash))
   progress.write_text(json.dumps({'status':'queue_exhausted','counts':{'total':1}}));stamp=queue_path.stat().st_mtime_ns
   os.utime(progress,ns=(stamp+1000000000,stamp+1000000000));self.assertTrue(m.readme_capture_complete(q,qhash))
   os.utime(progress,ns=(stamp-1000000000,stamp-1000000000))
   with self.assertRaisesRegex(ValueError,'readme_capture_checkpoint_stale'):m.readme_capture_complete(q,qhash)

if __name__=='__main__':unittest.main()
