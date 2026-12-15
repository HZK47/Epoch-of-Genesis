import contextlib, importlib.util, json, os, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT=Path('C:/EoG')
spec=importlib.util.spec_from_file_location('modrinth_source_merge_coordinator',ROOT/'tools/agent/modrinth_source_merge_coordinator.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
REAL_CAPTURE_COMPLETED=m.capture_completed
REAL_JAR_COMPLETED=m.jar_completed

class SourceMergeTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name)
  self.state=self.base/'state';self.progress=self.state/'progress.json';self.ledger=self.state/'processed.json';self.stop=self.state/'stop.requested'
  self.inspections=self.base/'inspections';self.research=self.base/'research.jsonl';self.research.write_bytes(b'overlay')
  self.jar_progress=self.base/'jar-progress.json';self.watch=self.base/'watcher';self.capture=self.base/'capture';self.watch.mkdir();self.capture.mkdir()
  self.rid='manifest:000001';self.pid='AbCd1234';self.vid='Vrsn1234';self.baseline=m.digest(b'overlay');self.qsha='c'*64
  self.item={'record_id':self.rid,'name':'Sample','research_list':'manifest','source_link':'https://modrinth.com/mod/sample-mod','project_id':self.pid,'version_id':self.vid,'scope':'candidate','deferred_reason':None}
  self.identity={'record_id':self.rid,'name':'Sample','research_list':'manifest','source_link':self.item['source_link'],'policy':'d'*64}
  self.candidate={'record_id':self.rid,'status':'in_progress','attempts':[{'outcome':'success'}],'findings':[{'field':'literal'}]}
  self.payload=(json.dumps(self.candidate,sort_keys=True,separators=(',',':'))+'\n').encode();self.csha=m.digest(self.payload)
  self.relative='.cache/agent/modrinth-source-findings/candidates/manifest-000001--'+self.csha
  cand=self.base/(self.relative+'.jsonl');cand.parent.mkdir(parents=True);cand.write_bytes(self.payload)
  self.manifest={'schema':'eog-modrinth-source-candidate/v1','record_id':self.rid,'project_id':self.pid,'version_id':self.vid,
    'candidate_sha256':self.csha,'research_baseline_sha256':'e'*64,'rights_policy_sha256':self.identity['policy'],'source_list_sha256':{'manifest':'f'*64}}
  raw=json.dumps(self.manifest,sort_keys=True).encode();self.msha=m.digest(raw);(self.base/(self.relative+'--'+self.msha+'.json')).write_bytes(raw)
  self.result={'status':'candidate_only','candidate':self.relative+'.jsonl','candidate_sha256':self.csha,'manifest':self.relative+'--'+self.msha+'.json','manifest_sha256':self.msha,'research_baseline_sha256':'e'*64}
  self.entry={'item':self.item,'result':self.result,'result_sha256':'9'*64}
  self.frozen={'binding':{'queue_sha256':'a'*64},'candidates':[self.entry],'deferred_count':0}
  self.patches=[mock.patch.object(m,'ROOT',self.base),mock.patch.object(m,'STATE',self.state),mock.patch.object(m,'PROGRESS',self.progress),mock.patch.object(m,'LEDGER',self.ledger),mock.patch.object(m,'STOP',self.stop),mock.patch.object(m,'INSPECTIONS',self.inspections),
   mock.patch.object(m.jar_coord,'PROGRESS',self.jar_progress),mock.patch.object(m.jar_coord,'COORD',self.base/'jar-coord'),mock.patch.object(m.jar_coord,'RUN',self.base/'jar-run'),mock.patch.object(m.jar_coord,'SCHEDULER_LOCK',self.base/'scheduler.lock'),mock.patch.object(m.jar_coord,'scheduler_active',return_value=False),
   mock.patch.object(m.watcher,'STATE',self.watch),mock.patch.object(m.watcher,'CAPTURE_STATE',self.capture),mock.patch.object(m.builder,'RESEARCH',self.research),
   mock.patch.object(m.builder.capture,'identity',return_value=self.identity),mock.patch.object(m.builder,'source_list_hashes',return_value={'manifest':'f'*64}),
   mock.patch.object(m.builder,'build',return_value=(self.payload,self.baseline)),mock.patch.object(m.builder,'current_row',return_value=({'status':'pending'},self.baseline,{})),
   mock.patch.object(m.jar_coord,'check_index'),mock.patch.object(m.jar_coord,'overlay_sha',return_value=self.baseline),mock.patch.object(m.jar_coord,'refresh_index'),mock.patch.object(m.jar_coord,'scan_bounded',return_value=([],{})),
   mock.patch.object(m,'producers_completed',return_value=True),mock.patch.object(m,'capture_completed',return_value=True),mock.patch.object(m,'jar_completed',return_value=True),
   mock.patch.object(m,'check_result_binding')]
  for p in self.patches:p.start();self.addCleanup(p.stop)
 def pending(self):
  m.atomic(self.progress,{'state':'merging','pending_transaction':True,'queue_sha256':self.qsha,'record_ids':[self.rid],'baseline_sha256':self.baseline,'candidate_hashes':{self.rid:self.csha}})
 def request(self,mode='merge'):
  return {'mode':mode,'entries':[self.entry],'baseline':self.baseline,'queue_sha256':self.qsha}
 def test_rebuild_requires_exact_payload_and_current_identity(self):
  payload,base,_=m.validate_candidate(self.item,self.result);self.assertEqual(payload,self.payload);self.assertEqual(base,self.baseline)
  m.builder.build.return_value=(b'changed',self.baseline)
  with self.assertRaisesRegex(ValueError,'candidate_payload_stale'):m.validate_candidate(self.item,self.result)
 def test_tampered_payload_or_manifest_hash_stops(self):
  path=self.base/self.result['candidate'];path.write_bytes(b'corrupt')
  with self.assertRaisesRegex(ValueError,'candidate_hash_mismatch'):m.validate_candidate(self.item,self.result)
  path.write_bytes(self.payload);(self.base/self.result['manifest']).write_bytes(b'{}')
  with self.assertRaisesRegex(ValueError,'candidate_hash_mismatch'):m.validate_candidate(self.item,self.result)
 def test_rights_hold_and_changed_status_stop(self):
  with mock.patch.object(m.builder.capture,'identity',side_effect=ValueError('rights_held')):
   with self.assertRaisesRegex(ValueError,'rights_held'):m.validate_candidate(self.item,self.result)
  m.builder.current_row.return_value=({'status':'failed'},self.baseline,{})
  with self.assertRaisesRegex(ValueError,'failed_requires_separate_review'):m.validate_candidate(self.item,self.result)
 def test_status_cannot_be_promoted_to_researched_without_existing_status(self):
  m.builder.current_row.return_value=({'status':'researched'},self.baseline,{})
  with self.assertRaisesRegex(ValueError,'candidate_status_invalid'):m.validate_candidate(self.item,self.result)
 def test_merge_worker_refuses_missing_or_mismatched_pending(self):
  request=self.request()
  with self.assertRaises((OSError,ValueError)):m.run_worker(request)
  self.pending();request['queue_sha256']='b'*64
  with self.assertRaisesRegex(ValueError,'pending_journal_mismatch'):m.run_worker(request)
  self.assertFalse(self.inspections.exists())
 def test_merge_revalidates_under_lock_and_captures_post_hash(self):
  self.pending();request=self.request();held=[]
  @contextlib.contextmanager
  def lock(*a,**kw):held.append('in');yield;held.pop()
  def do_merge(path,expected):
   self.assertTrue(held);self.assertEqual(expected,self.baseline);self.assertEqual(path.read_bytes(),self.payload)
   self.research.write_bytes(b'after');print(json.dumps({'changed':True}));return 0
  with mock.patch.object(m.mod_index,'research_write_lock',side_effect=lock),mock.patch.object(m.mod_index,'_merge_research_locked',side_effect=do_merge):
   result=m.run_worker(request)
  self.assertEqual(result['post_merge_sha256'],m.digest(b'after'));self.assertEqual(m.builder.build.call_count,2);self.assertTrue(list(self.inspections.glob('*.jsonl')));self.assertTrue(list(self.inspections.glob('*provenance*.json')))
 def test_stale_merge_baseline_never_writes_batch(self):
  self.pending();request=self.request()
  m.builder.build.return_value=(self.payload,'b'*64);m.builder.current_row.return_value=({'status':'pending'},'b'*64,{})
  with mock.patch.object(m.mod_index,'research_write_lock',return_value=contextlib.nullcontext()):
   with self.assertRaisesRegex(ValueError,'baseline_changed_before_merge'):m.run_worker(request)
  self.assertFalse(self.inspections.exists())
 def test_two_candidates_revalidate_twice_under_one_lock_and_merge_once(self):
  rid2='manifest:000002';item2=dict(self.item,record_id=rid2,name='Other');result2=dict(self.result,candidate_sha256='b'*64)
  entries=[self.entry,{'item':item2,'result':result2,'result_sha256':'8'*64}];hashes={self.rid:self.csha,rid2:'b'*64}
  m.atomic(self.progress,{'state':'merging','pending_transaction':True,'queue_sha256':self.qsha,'record_ids':[self.rid,rid2],'baseline_sha256':self.baseline,'candidate_hashes':hashes})
  calls=[];payload2=b'{"record_id":"manifest:000002"}\n'
  def validate(item,result):
   calls.append(item['record_id']);return (self.payload if item['record_id']==self.rid else payload2,self.baseline,self.manifest)
  def merge(path,expected):
   self.assertEqual(path.read_bytes(),self.payload+payload2);print(json.dumps({'changed':True}));return 0
  with mock.patch.object(m,'validate_candidate',side_effect=validate),mock.patch.object(m.mod_index,'research_write_lock',return_value=contextlib.nullcontext()),mock.patch.object(m.mod_index,'_merge_research_locked',side_effect=merge) as merged:
   result=m.run_worker({'mode':'merge','entries':entries,'baseline':self.baseline,'queue_sha256':self.qsha})
  self.assertEqual(calls,[self.rid,rid2,self.rid,rid2]);self.assertEqual(result['candidate_hashes'],hashes);merged.assert_called_once()
 def test_one_stale_candidate_stops_entire_locked_batch_before_writes(self):
  rid2='manifest:000002';item2=dict(self.item,record_id=rid2,name='Other');result2=dict(self.result,candidate_sha256='b'*64)
  entries=[self.entry,{'item':item2,'result':result2,'result_sha256':'8'*64}];hashes={self.rid:self.csha,rid2:'b'*64}
  m.atomic(self.progress,{'state':'merging','pending_transaction':True,'queue_sha256':self.qsha,'record_ids':[self.rid,rid2],'baseline_sha256':self.baseline,'candidate_hashes':hashes})
  def validate(item,result):
   if item['record_id']==rid2:raise ValueError('candidate_payload_stale')
   return self.payload,self.baseline,self.manifest
  with mock.patch.object(m,'validate_candidate',side_effect=validate),mock.patch.object(m.mod_index,'research_write_lock',return_value=contextlib.nullcontext()):
   with self.assertRaisesRegex(ValueError,'candidate_payload_stale'):m.run_worker({'mode':'merge','entries':entries,'baseline':self.baseline,'queue_sha256':self.qsha})
  self.assertFalse(self.inspections.exists());self.assertTrue(json.loads(self.progress.read_text())['pending_transaction'])
 def test_valid_and_quarantined_same_batch_only_merges_valid(self):
  rid2='manifest:000002';item2=dict(self.item,record_id=rid2,name='Other');result2=dict(self.result,candidate_sha256='b'*64)
  entry2={'item':item2,'result':result2,'result_sha256':'8'*64};frozen=dict(self.frozen,candidates=[self.entry,entry2])
  quarantine={'status':'quarantined','category':'rights_held','reason_code':'rights_held','result_sha256':'8'*64,'candidate_sha256':'b'*64}
  def worker(mode,entries,baseline=None,queue_sha=None):
   if mode=='verify':return {'status':'verified_batch','candidate_hashes':{self.rid:self.csha},'quarantined':{rid2:quarantine},'baseline_sha256':self.baseline}
   self.assertEqual([e['item']['record_id'] for e in entries],[self.rid]);self.assertEqual(json.loads(self.progress.read_text())['record_ids'],[self.rid])
   return {'status':'merged_batch','candidate_hashes':{self.rid:self.csha},'baseline_sha256':self.baseline,'post_merge_sha256':self.baseline}
  with mock.patch.object(m,'call_worker',side_effect=worker):self.assertEqual(m.process(frozen,self.qsha),'finished')
  ledger=json.loads(self.ledger.read_text());self.assertEqual(ledger['quarantined'][rid2],quarantine);self.assertEqual(ledger['completed'],{self.rid:self.csha})
 def test_verify_worker_classifies_per_record_stale_without_hiding_valid(self):
  rid2='manifest:000002';item2=dict(self.item,record_id=rid2,name='Other');result2=dict(self.result,candidate_sha256='b'*64)
  entries=[self.entry,{'item':item2,'result':result2,'result_sha256':'8'*64}]
  def validate(item,result):
   if item['record_id']==rid2:raise ValueError('candidate_payload_stale')
   return self.payload,self.baseline,self.manifest
  with mock.patch.object(m,'validate_candidate',side_effect=validate):verified=m.run_worker({'mode':'verify','entries':entries})
  self.assertEqual(verified['candidate_hashes'],{self.rid:self.csha});self.assertEqual(verified['quarantined'][rid2]['reason_code'],'candidate_payload_stale');self.assertEqual(verified['quarantined'][rid2]['result_sha256'],'8'*64)
 def test_exact_watcher_result_hash_detects_modification(self):
  self.patches[-1].stop();path=m.watcher.result_path(self.item);path.parent.mkdir();path.write_text(json.dumps({'item':self.item,'attempts':[self.result]}))
  entry=dict(self.entry,result_sha256=m.digest(path.read_bytes()));m.check_result_binding(entry)
  path.write_text(json.dumps({'item':self.item,'attempts':[dict(self.result,candidate_sha256='0'*64)]}))
  with self.assertRaisesRegex(ValueError,'watcher_result_changed'):m.check_result_binding(entry)
 def test_bounded_worker_uses_hashed_project_local_request_file_and_cleans_it(self):
  observed=[]
  def bounded(args,seconds,expect_json):
   self.assertEqual(args[2],'--worker-file');path=Path(args[3]);raw=path.read_bytes()
   self.assertEqual(m.digest(raw),args[4]);self.assertTrue(path.is_relative_to(self.state));observed.append(path)
   self.assertEqual(json.loads(raw)['entries'],[self.entry]);return {'status':'fixture'}
  with mock.patch.object(m.jar_coord,'bounded',side_effect=bounded):self.assertEqual(m.call_worker('verify',[self.entry]),{'status':'fixture'})
  self.assertEqual(len(observed),1);self.assertFalse(observed[0].exists())
 def test_frozen_queue_quarantines_bad_result_and_retains_good_candidate(self):
  rid2='manifest:000002';item2=dict(self.item,record_id=rid2,name='Other');queue={'schema':'eog-modrinth-source-queue/v1','items':[self.item,item2]}
  (self.capture/'queue.json').write_text(json.dumps(queue));binding={'queue_sha256':'a'*64};(self.watch/'binding.json').write_text(json.dumps(binding));(self.watch/'progress.json').write_text(json.dumps({'status':'capture_exited_final_scan_complete'}))
  good=m.watcher.result_path(self.item);good.parent.mkdir();good.write_text(json.dumps({'item':self.item,'attempts':[self.result]}))
  bad=m.watcher.result_path(item2);bad.write_text('{broken json')
  with mock.patch.object(m.watcher,'queue_binding',return_value=binding):frozen,_=m.frozen_candidates()
  self.assertEqual(len(frozen['candidates']),1);self.assertEqual(frozen['prequarantined'][rid2]['reason_code'],'watcher_result_changed');self.assertEqual(frozen['prequarantined'][rid2]['result_sha256'],m.digest(bad.read_bytes()))
 def test_systemic_verification_failure_stops_after_three_attempts(self):
  error=m.jar_coord.OperationError('source_verify','operation_failed')
  with mock.patch.object(m,'call_worker',side_effect=error) as worker,mock.patch.object(m.time,'sleep'):
   with self.assertRaises(m.jar_coord.OperationError):m.process(self.frozen,self.qsha)
  self.assertEqual(worker.call_count,3);self.assertFalse(json.loads(self.progress.read_text())['pending_transaction']);m.jar_coord.refresh_index.assert_not_called()
 def test_process_journals_before_merge_and_refreshes_checks(self):
  def worker(mode,entries,baseline=None,queue_sha=None):
   hashes={self.rid:self.csha}
   if mode=='verify':return {'status':'verified_batch','candidate_hashes':hashes,'baseline_sha256':self.baseline,'quarantined':{}}
   state=json.loads(self.progress.read_text());self.assertTrue(state['pending_transaction']);self.assertEqual(state['baseline_sha256'],baseline);self.assertEqual(queue_sha,self.qsha)
   return {'status':'merged_batch','baseline_sha256':baseline,'candidate_hashes':hashes,'post_merge_sha256':self.baseline}
  with mock.patch.object(m,'call_worker',side_effect=worker):self.assertEqual(m.process(self.frozen,self.qsha),'finished')
  self.assertEqual(json.loads(self.ledger.read_text())['completed'][self.rid],self.csha);self.assertFalse(json.loads(self.progress.read_text())['pending_transaction']);m.jar_coord.refresh_index.assert_called_once_with(self.baseline)
 def test_post_merge_race_or_worker_error_preserves_pending(self):
  def worker(mode,*args):
   if mode=='verify':return {'status':'verified_batch','candidate_hashes':{self.rid:self.csha},'baseline_sha256':self.baseline,'quarantined':{}}
   return {'status':'merged_batch','baseline_sha256':self.baseline,'candidate_hashes':{self.rid:self.csha},'post_merge_sha256':'b'*64}
  with mock.patch.object(m,'call_worker',side_effect=worker):
   with self.assertRaisesRegex(ValueError,'overlay_changed_after_merge'):m.process(self.frozen,self.qsha)
  self.assertTrue(json.loads(self.progress.read_text())['pending_transaction']);m.jar_coord.refresh_index.assert_not_called()
 def test_existing_jar_or_source_pending_prevents_work(self):
  m.atomic(self.jar_progress,{'pending_transaction':True})
  with self.assertRaisesRegex(ValueError,'jar_transaction_requires_review'):m.process(self.frozen,self.qsha)
  m.jar_coord.check_index.assert_not_called()
 def test_waits_without_holding_watcher_lock_until_producer_finishes(self):
  held=[];sleeps=[]
  @contextlib.contextmanager
  def lock(path,wait=0):
   label=str(path);held.append(label)
   try:yield
   finally:held.remove(label)
  @contextlib.contextmanager
  def jarlock():
   held.append('jar')
   try:yield
   finally:held.remove('jar')
  def process(frozen,qsha):
   self.assertEqual(len(held),5);self.assertIn('jar',held);return 'finished'
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m.jar_coord,'coordinator_lock',side_effect=jarlock),mock.patch.object(m,'watcher_finished',side_effect=[False,True]),mock.patch.object(m,'frozen_candidates',return_value=(self.frozen,self.qsha)),mock.patch.object(m,'process',side_effect=process),mock.patch.object(m.time,'sleep',side_effect=lambda n:sleeps.append((n,list(held)))):
   self.assertEqual(m.run(),'finished')
  self.assertEqual(len(sleeps),1);self.assertEqual(len(sleeps[0][1]),1);self.assertEqual(held,[])
 def test_user_stop_is_honored_while_waiting(self):
  @contextlib.contextmanager
  def lock(path,wait=0):yield
  def stop_on_sleep(_):m.atomic(self.stop,{'stop':True})
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m,'watcher_finished',return_value=False),mock.patch.object(m.time,'sleep',side_effect=stop_on_sleep):
   self.assertEqual(m.run(),'stopped')
  self.assertEqual(json.loads(self.progress.read_text())['state'],'stopped')
 def test_stopped_or_circuit_capture_and_stale_watcher_are_not_complete(self):
  cap=self.capture/'progress.json';watch=self.watch/'progress.json'
  watch.write_text(json.dumps({'status':'capture_exited_final_scan_complete'}))
  for state in ('stopped','circuit_breaker','running'):
   cap.write_text(json.dumps({'status':state}));os.utime(cap,ns=(100,100));os.utime(watch,ns=(200,200))
   self.assertFalse(REAL_CAPTURE_COMPLETED())
  cap.write_text(json.dumps({'status':'queue_exhausted'}));os.utime(cap,ns=(300,300));os.utime(watch,ns=(200,200))
  self.assertFalse(REAL_CAPTURE_COMPLETED());os.utime(watch,ns=(400,400));self.assertTrue(REAL_CAPTURE_COMPLETED())
 def test_paused_error_pending_or_stale_jar_is_not_complete(self):
  for state,pending in [('error',False),('waiting',False),('finished',True)]:
   self.jar_progress.write_text(json.dumps({'state':state,'pending_transaction':pending}));self.assertFalse(REAL_JAR_COMPLETED())
  self.jar_progress.write_text(json.dumps({'state':'finished','pending_transaction':False}));self.assertTrue(REAL_JAR_COMPLETED())
  run=self.base/'jar-run';run.mkdir();checkpoint=run/'progress-enriched.json';checkpoint.write_text('{}');os.utime(self.jar_progress,ns=(100,100));os.utime(checkpoint,ns=(200,200));self.assertFalse(REAL_JAR_COMPLETED())
 def test_active_scheduler_or_paused_jar_releases_locks_and_waits(self):
  held=[];sleeps=[]
  @contextlib.contextmanager
  def lock(path,wait=0):
   held.append(str(path))
   try:yield
   finally:held.remove(str(path))
  @contextlib.contextmanager
  def jarlock():
   held.append('jar')
   try:yield
   finally:held.remove('jar')
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m.jar_coord,'coordinator_lock',side_effect=jarlock),mock.patch.object(m,'watcher_finished',return_value=True),mock.patch.object(m.jar_coord,'scheduler_active',side_effect=[True,False,False]),mock.patch.object(m,'jar_completed',side_effect=[False,True]),mock.patch.object(m,'frozen_candidates',return_value=(self.frozen,self.qsha)),mock.patch.object(m,'process',return_value='finished') as work,mock.patch.object(m.time,'sleep',side_effect=lambda n:sleeps.append(list(held))):
   self.assertEqual(m.run(),'finished')
  self.assertEqual(len(sleeps),2);self.assertTrue(all(len(x)==1 for x in sleeps));work.assert_called_once();self.assertEqual(held,[])
 def test_unprocessed_jar_result_after_stale_finished_checkpoint_waits(self):
  held=[];sleeps=[]
  @contextlib.contextmanager
  def lock(path,wait=0):
   held.append(str(path))
   try:yield
   finally:held.remove(str(path))
  @contextlib.contextmanager
  def jarlock():
   held.append('jar')
   try:yield
   finally:held.remove('jar')
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m.jar_coord,'coordinator_lock',side_effect=jarlock),mock.patch.object(m,'watcher_finished',return_value=True),mock.patch.object(m.jar_coord,'scan_bounded',side_effect=[([('manifest:000002','a'*64)],{}),([], {})]),mock.patch.object(m,'frozen_candidates',return_value=(self.frozen,self.qsha)),mock.patch.object(m,'process',return_value='finished') as work,mock.patch.object(m.time,'sleep',side_effect=lambda n:sleeps.append(list(held))):
   self.assertEqual(m.run(),'finished')
  self.assertEqual(len(sleeps),1);self.assertEqual(len(sleeps[0]),1);work.assert_called_once();self.assertEqual(held,[])

if __name__=='__main__':unittest.main()
