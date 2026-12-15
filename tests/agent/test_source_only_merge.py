import contextlib, importlib.util, json, os, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock
import nemotron_rights_prefilter as rights
import nemotron_rights_state_gate as state_gate

ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
MERGER=Path(os.environ.get('EOG_TEST_SOURCE_ONLY_MERGER',str(ROOT/'tools/agent/modrinth_source_only_merge.py')))
spec=importlib.util.spec_from_file_location('modrinth_source_merge_coordinator',MERGER)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
REAL_CAPTURE_COMPLETED=m.capture_completed
REAL_CHECK_RESULT_BINDING=m.check_result_binding
REAL_GUARDED_MERGE_INPUTS=m.guarded_merge_inputs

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
   mock.patch.object(m,'producers_completed',return_value=True),mock.patch.object(m,'capture_completed',return_value=True),mock.patch.object(m,'source_phase_binding',return_value='d'*64),
   mock.patch.object(m,'check_result_binding')]
  self.patches.append(mock.patch.object(m.builder,'guarded_candidate',side_effect=lambda *a: contextlib.nullcontext(),create=True))
  watcher_path=os.environ.get('EOG_TEST_WATCHER_FILE')
  if watcher_path:
   spec=importlib.util.spec_from_file_location('staged_candidate_watcher',watcher_path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
   self.patches.append(mock.patch.object(m.watcher,'work_state',side_effect=module.work_state,create=True))
  self.patches.append(mock.patch.object(m,'guarded_merge_inputs',side_effect=lambda *a: contextlib.nullcontext()))
  self.gate={'statuses':{'manifest:%06d'%i:'allowed' for i in range(1,30)},'held_keys':[],'project_candidates':{'manifest:%06d'%i:['modrinth:abcd1234'] for i in range(1,30)}}
  self.patches.extend([mock.patch.object(state_gate,'hold',side_effect=lambda **kw:contextlib.nullcontext()),mock.patch.object(rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext(self.gate)),mock.patch.object(rights,'check_unchanged')])
  for p in self.patches:p.start();self.addCleanup(p.stop)
 def pending(self):
  m.atomic(self.progress,{'state':'merging','pending_transaction':True,'queue_sha256':self.qsha,'record_ids':[self.rid],'baseline_sha256':self.baseline,'candidate_hashes':{self.rid:self.csha},'source_phase_sha256':'d'*64})
 def request(self,mode='merge'):
  return {'mode':mode,'entries':[self.entry],'baseline':self.baseline,'queue_sha256':self.qsha}
 def test_held_or_ambiguous_candidate_is_never_opened(self):
  for reason in ('rights_held','rights_identity_unverified','candidate_project_ambiguous'):
   @contextlib.contextmanager
   def deny(*args):
    raise ValueError(reason)
    yield
   with mock.patch.object(m.builder,'guarded_candidate',side_effect=deny),mock.patch.object(m,'read',side_effect=AssertionError('protected file opened')):
    with self.assertRaisesRegex(ValueError,reason):m.validate_candidate(self.item,self.result)
    with self.assertRaisesRegex(ValueError,reason):REAL_CHECK_RESULT_BINDING(self.entry)
 def test_freeze_rechecks_rights_after_wait_before_watcher_read(self):
  queue={'schema':'eog-modrinth-source-queue/v1','items':[self.item]}
  (self.capture/'queue.json').write_text(json.dumps(queue));binding={'queue_sha256':'a'*64};(self.watch/'binding.json').write_text(json.dumps(binding));(self.watch/'progress.json').write_text(json.dumps({'status':'capture_exited_final_scan_complete'}))
  path=m.watcher.result_path(self.item);path.parent.mkdir();path.write_bytes(b'sentinel')
  @contextlib.contextmanager
  def changed(*args):
   raise ValueError('rights_held')
   yield
  self.gate['statuses'][self.rid]='held'
  with mock.patch.object(m.watcher,'queue_binding',return_value=binding),mock.patch.object(m,'read',side_effect=AssertionError('protected file opened')):
   frozen,_=m.frozen_candidates()
  self.assertEqual(frozen['candidates'],[]);self.assertEqual(frozen['deferred_count'],1)
 def test_merge_guard_pins_batch_and_rechecks_transitive_rights(self):
  held=[];pins=[];batch=self.base/'batch.jsonl';batch.write_bytes(self.payload)
  binding={'policy_sha256':'a'*64,'statuses_sha256':'b'*64}
  self.jar_progress.write_text(json.dumps({'terminal_rights_binding':binding,'pending_transaction':False}))
  snap={'files':{'capture_state_directory':str(self.base/'capture-state')},'binding':binding,'content_sha256':{},'receipt_files':{},'capture_files':{},'artifact_names_sha256':'c'*64,'capture_state_versions':{},'statuses':{self.rid:'allowed'},'held_keys':[],'project_candidates':{self.rid:['modrinth:'+self.pid.lower()]}}
  class Guard:
   def __init__(self):self.active=True
   def add(self,path):pins.append(Path(path))
   def close(self):self.active=False
  @contextlib.contextmanager
  def hold(**kw):held.append(True);yield;held.pop()
  terminal=types.SimpleNamespace(safe=lambda root,path:path)
  rights=types.SimpleNamespace(_WindowsGuard=Guard,metadata=lambda root:dict(snap),check_unchanged=lambda root,snapshot:None)
  state=types.SimpleNamespace(hold=hold)
  modules={'nemotron_terminal_receipt':terminal,'nemotron_rights_prefilter':rights,'nemotron_rights_state_gate':state}
  with mock.patch.dict(sys.modules,modules):
   with REAL_GUARDED_MERGE_INPUTS([self.entry],batch,m.digest(self.payload)):
    self.assertTrue(held);self.assertIn(batch,pins);self.assertNotIn(m.builder.RESEARCH,pins)
   snap['statuses']={self.rid:'held'};pins.clear()
   with self.assertRaisesRegex(ValueError,'rights_held'):
    with REAL_GUARDED_MERGE_INPUTS([self.entry],batch,m.digest(self.payload)):self.fail('must not merge')
   self.assertNotIn(batch,pins)
 def test_merge_guard_rejects_changed_batch_before_merge(self):
  held=[];batch=self.base/'batch.jsonl';batch.write_bytes(b'tampered')
  binding={'policy_sha256':'a'*64,'statuses_sha256':'b'*64};self.jar_progress.write_text(json.dumps({'terminal_rights_binding':binding,'pending_transaction':False}))
  snap={'files':{'capture_state_directory':str(self.base/'capture-state')},'binding':binding,'content_sha256':{},'receipt_files':{},'capture_files':{},'artifact_names_sha256':'c'*64,'capture_state_versions':{},'statuses':{self.rid:'allowed'},'held_keys':[],'project_candidates':{self.rid:['modrinth:'+self.pid.lower()]}}
  class Guard:
   def __init__(self):self.active=True
   def add(self,path):pass
   def close(self):self.active=False
  terminal=types.SimpleNamespace(safe=lambda root,path:path)
  rights=types.SimpleNamespace(_WindowsGuard=Guard,metadata=lambda root:dict(snap),check_unchanged=lambda root,snapshot:None)
  state=types.SimpleNamespace(hold=lambda **kw:contextlib.nullcontext())
  with mock.patch.dict(sys.modules,{'nemotron_terminal_receipt':terminal,'nemotron_rights_prefilter':rights,'nemotron_rights_state_gate':state}):
   with self.assertRaisesRegex(ValueError,'batch_changed_before_merge'):
    with REAL_GUARDED_MERGE_INPUTS([self.entry],batch,m.digest(self.payload)):self.fail('must not merge')
 def test_legacy_or_incomplete_guarded_work_is_not_promotable(self):
  self.assertIsNone(m.guarded_work_outcome({'attempts':[self.result]}))
  for work in ({'schema':'eog-guarded-candidate-work/v1','builds':[]},{'schema':'eog-guarded-candidate-work/v1','builds':[{'phase':'initial','status':'started'}],'refresh':None}):
   self.assertIsNone(m.guarded_work_outcome({'guarded_work':work}))
  self.assertEqual(m.guarded_work_outcome({'guarded_work':{'schema':'eog-guarded-candidate-work/v1','builds':[{'phase':'initial','status':'done','outcome':self.result}],'refresh':None}}),self.result)
 def test_watcher_to_merger_fresh_legacy_and_restart(self):
  path=os.environ.get('EOG_TEST_WATCHER_FILE')
  if path:
   spec=importlib.util.spec_from_file_location('e2e_candidate_watcher',path);watch=importlib.util.module_from_spec(spec);spec.loader.exec_module(watch)
  else:watch=m.watcher
  queue={'schema':'eog-modrinth-source-queue/v1','items':[self.item]};binding={'queue_sha256':'a'*64}
  (self.capture/'queue.json').write_text(json.dumps(queue));(self.watch/'binding.json').write_text(json.dumps(binding));(self.watch/'progress.json').write_text(json.dumps({'status':'capture_exited_final_scan_complete'}))
  source=self.capture/'results'/'manifest-000001.json';source.parent.mkdir();source.write_text(json.dumps({'item':self.item,'attempts':[{'status':'captured'}]}))
  target=self.watch/'results'/'manifest-000001.json';target.parent.mkdir();legacy={'item':self.item,'attempts':[self.result]};target.write_text(json.dumps(legacy))
  gate={'statuses':{self.rid:'allowed'},'held_keys':[],'project_candidates':{self.rid:['modrinth:'+self.pid.lower()]}}
  patches=[mock.patch.object(m,'watcher',watch),mock.patch.object(watch,'STATE',self.watch),mock.patch.object(watch,'CAPTURE_STATE',self.capture),mock.patch.object(watch,'queue_binding',return_value=binding),mock.patch.object(watch.state_gate,'hold',side_effect=lambda **kw:contextlib.nullcontext()),mock.patch.object(watch.rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext(gate)),mock.patch.object(watch.rights,'check_unchanged')]
  with contextlib.ExitStack() as stack:
   for p in patches:stack.enter_context(p)
   before,_=m.frozen_candidates();self.assertEqual(before['candidates'],[]);self.assertEqual(before['deferred_count'],1)
   calls=[]
   def crash(_):calls.append('crash');raise RuntimeError('fixture crash')
   with self.assertRaisesRegex(RuntimeError,'fixture crash'):watch.scan(queue,call=crash,refresh=lambda _:self.fail('unexpected refresh'))
   unfinished,_=m.frozen_candidates();self.assertEqual(unfinished['candidates'],[])
   watch.scan(queue,call=lambda _:(calls.append('retry') or self.result),refresh=lambda _:self.fail('unexpected refresh'))
   completed=json.loads(target.read_bytes());self.assertEqual(completed['attempts'],legacy['attempts']);self.assertEqual(len(completed['guarded_work']['builds']),2)
   (self.watch/'progress.json').write_text(json.dumps({'status':'capture_exited_final_scan_complete'}))
   frozen,_=m.frozen_candidates();self.assertEqual(len(frozen['candidates']),1);REAL_CHECK_RESULT_BINDING(frozen['candidates'][0])
   watch.scan(queue,call=lambda _:self.fail('completed build repeated'),refresh=lambda _:self.fail('unexpected refresh'));self.assertEqual(calls,['crash','retry'])
 def test_batch_scans_four_at_a_time_and_honors_stop_between_groups(self):
  items=[dict(self.item,record_id='manifest:%06d'%i) for i in range(1,10)]
  for item in items:
   path=m.watcher.result_path(item);path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'fixture')
  calls=[]
  @contextlib.contextmanager
  def gate(**kw):
   calls.append(1);yield
  with mock.patch.object(state_gate,'hold',side_effect=gate):
   values=list(m.read_watcher_batches(items))
  self.assertEqual(len(values),9);self.assertEqual(len(calls),3)
  calls.clear();it=m.read_watcher_batches(items)
  with mock.patch.object(state_gate,'hold',side_effect=gate):
   for _ in range(4):next(it)
   self.stop.parent.mkdir(parents=True,exist_ok=True);self.stop.write_text('{}')
   with self.assertRaises(m.SourceScanStopped):next(it)
  self.assertEqual(len(calls),1)
 def test_stop_refresh_recovery_is_bound_before_merger_accepts(self):
  path=os.environ.get('EOG_TEST_WATCHER_FILE')
  if path:
   spec=importlib.util.spec_from_file_location('resume_candidate_watcher',path);watch=importlib.util.module_from_spec(spec);spec.loader.exec_module(watch)
  else:watch=m.watcher
  queue={'schema':'eog-modrinth-source-queue/v1','items':[self.item]};binding={'queue_sha256':'a'*64}
  (self.capture/'queue.json').write_text(json.dumps(queue));(self.watch/'binding.json').write_text(json.dumps(binding))
  source=self.capture/'results'/'manifest-000001.json';source.parent.mkdir();source.write_text(json.dumps({'item':self.item,'attempts':[{'status':'captured'}]}))
  gate={'statuses':{self.rid:'allowed'},'held_keys':[],'project_candidates':{self.rid:['modrinth:'+self.pid.lower()]}}
  patches=[mock.patch.object(m,'watcher',watch),mock.patch.object(watch,'STATE',self.watch),mock.patch.object(watch,'CAPTURE_STATE',self.capture),mock.patch.object(watch,'queue_binding',return_value=binding),mock.patch.object(watch.state_gate,'hold',side_effect=lambda **kw:contextlib.nullcontext()),mock.patch.object(watch.rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext(gate)),mock.patch.object(watch.rights,'check_unchanged')]
  with contextlib.ExitStack() as stack:
   for p in patches:stack.enter_context(p)
   builds=[];refreshes=[]
   def build(_):
    builds.append(1)
    return {'status':'deferred','reason':'candidate_version_unattested'} if len(builds)<=2 else self.result
   def refresh(_):
    refreshes.append(1)
    if len(refreshes)==1:
     (self.watch/'stop.requested').write_text('{}');return {'status':'deferred','reason':'stop_requested'}
    return {'status':'captured'}
   self.assertEqual(watch.scan(queue,call=build,refresh=refresh),'stopped')
   (self.watch/'progress.json').write_text(json.dumps({'status':'capture_exited_final_scan_complete'}))
   frozen,_=m.frozen_candidates();self.assertEqual(frozen['candidates'],[])
   (self.watch/'stop.requested').unlink()
   watch.scan(queue,call=build,refresh=refresh)
   (self.watch/'progress.json').write_text(json.dumps({'status':'capture_exited_final_scan_complete'}))
   frozen,_=m.frozen_candidates();self.assertEqual(len(frozen['candidates']),1);REAL_CHECK_RESULT_BINDING(frozen['candidates'][0])
   record=json.loads(watch.result_path(self.item).read_bytes());journal=record['guarded_work']
   self.assertEqual([x['phase'] for x in journal['builds']],['initial','refresh_check','post_refresh'])
   self.assertEqual((len(builds),len(refreshes)),(3,2))
 def test_version_index_fallback_is_explicit_and_pinned_in_rebuild(self):
  def replace_manifest(flag):
   manifest=dict(self.manifest,version_source=flag);raw=json.dumps(manifest,sort_keys=True).encode();digest=m.digest(raw)
   old=self.base/self.result['manifest'];new=old.with_name(self.relative.split('/')[-1]+'--'+digest+'.json');new.write_bytes(raw)
   return dict(self.result,manifest=self.relative+'--'+digest+'.json',manifest_sha256=digest)
  result=replace_manifest('version_index');m.validate_candidate(self.item,result)
  m.builder.build.assert_called_with(self.rid,self.pid,self.vid,version_source='version_index')
  with self.assertRaisesRegex(ValueError,'candidate_manifest_mismatch'):m.validate_candidate(self.item,replace_manifest('unknown'))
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
  m.atomic(self.progress,{'state':'merging','pending_transaction':True,'queue_sha256':self.qsha,'record_ids':[self.rid,rid2],'baseline_sha256':self.baseline,'candidate_hashes':hashes,'source_phase_sha256':'d'*64})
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
  m.atomic(self.progress,{'state':'merging','pending_transaction':True,'queue_sha256':self.qsha,'record_ids':[self.rid,rid2],'baseline_sha256':self.baseline,'candidate_hashes':hashes,'source_phase_sha256':'d'*64})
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
  with mock.patch.object(m,'call_worker',side_effect=worker):self.assertEqual(m.process(frozen,self.qsha,'d'*64),'finished')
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
  path=m.watcher.result_path(self.item);path.parent.mkdir();path.write_text(json.dumps({'item':self.item,'attempts':[self.result],'guarded_work':{'schema':'eog-guarded-candidate-work/v1','builds':[{'phase':'initial','status':'done','outcome':self.result}],'refresh':None}}))
  entry=dict(self.entry,result_sha256=m.digest(path.read_bytes()));REAL_CHECK_RESULT_BINDING(entry)
  path.write_text(json.dumps({'item':self.item,'attempts':[self.result],'guarded_work':{'schema':'eog-guarded-candidate-work/v1','builds':[{'phase':'initial','status':'done','outcome':dict(self.result,candidate_sha256='0'*64)}],'refresh':None}}))
  with self.assertRaisesRegex(ValueError,'watcher_result_changed'):REAL_CHECK_RESULT_BINDING(entry)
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
  good=m.watcher.result_path(self.item);good.parent.mkdir();good.write_text(json.dumps({'item':self.item,'attempts':[self.result],'guarded_work':{'schema':'eog-guarded-candidate-work/v1','builds':[{'phase':'initial','status':'done','outcome':self.result}],'refresh':None}}))
  bad=m.watcher.result_path(item2);bad.write_text('{broken json')
  with mock.patch.object(m.watcher,'queue_binding',return_value=binding):frozen,_=m.frozen_candidates()
  self.assertEqual(len(frozen['candidates']),1);self.assertEqual(frozen['prequarantined'][rid2]['reason_code'],'watcher_result_changed');self.assertEqual(frozen['prequarantined'][rid2]['result_sha256'],m.digest(bad.read_bytes()))
 def test_systemic_verification_failure_stops_after_three_attempts(self):
  error=m.jar_coord.OperationError('source_verify','operation_failed')
  with mock.patch.object(m,'call_worker',side_effect=error) as worker,mock.patch.object(m.time,'sleep'):
   with self.assertRaises(m.jar_coord.OperationError):m.process(self.frozen,self.qsha,'d'*64)
  self.assertEqual(worker.call_count,3);self.assertFalse(json.loads(self.progress.read_text())['pending_transaction']);m.jar_coord.refresh_index.assert_not_called()
 def test_process_journals_before_merge_and_refreshes_checks(self):
  def worker(mode,entries,baseline=None,queue_sha=None):
   hashes={self.rid:self.csha}
   if mode=='verify':return {'status':'verified_batch','candidate_hashes':hashes,'baseline_sha256':self.baseline,'quarantined':{}}
   state=json.loads(self.progress.read_text());self.assertTrue(state['pending_transaction']);self.assertEqual(state['baseline_sha256'],baseline);self.assertEqual(state['source_phase_sha256'],'d'*64);self.assertEqual(queue_sha,self.qsha)
   return {'status':'merged_batch','baseline_sha256':baseline,'candidate_hashes':hashes,'post_merge_sha256':self.baseline}
  with mock.patch.object(m,'call_worker',side_effect=worker):self.assertEqual(m.process(self.frozen,self.qsha,'d'*64),'finished')
  self.assertEqual(json.loads(self.ledger.read_text())['completed'][self.rid],self.csha);self.assertFalse(json.loads(self.progress.read_text())['pending_transaction']);m.jar_coord.refresh_index.assert_called_once_with(self.baseline)
 def test_post_merge_race_or_worker_error_preserves_pending(self):
  def worker(mode,*args):
   if mode=='verify':return {'status':'verified_batch','candidate_hashes':{self.rid:self.csha},'baseline_sha256':self.baseline,'quarantined':{}}
   return {'status':'merged_batch','baseline_sha256':self.baseline,'candidate_hashes':{self.rid:self.csha},'post_merge_sha256':'b'*64}
  with mock.patch.object(m,'call_worker',side_effect=worker):
   with self.assertRaisesRegex(ValueError,'overlay_changed_after_merge'):m.process(self.frozen,self.qsha,'d'*64)
  self.assertTrue(json.loads(self.progress.read_text())['pending_transaction']);m.jar_coord.refresh_index.assert_not_called()
 def test_existing_jar_or_source_pending_prevents_work(self):
  m.atomic(self.jar_progress,{'pending_transaction':True})
  with self.assertRaisesRegex(ValueError,'jar_transaction_requires_review'):m.process(self.frozen,self.qsha,'d'*64)
  m.jar_coord.check_index.assert_not_called()
 def test_user_stop_is_honored_while_waiting(self):
  @contextlib.contextmanager
  def lock(path,wait=0):yield
  def stop_on_sleep(_):m.atomic(self.stop,{'stop':True})
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m,'watcher_finished',return_value=False),mock.patch.object(m.time,'sleep',side_effect=stop_on_sleep):
   self.assertEqual(m.run(),'stopped')
  self.assertEqual(json.loads(self.progress.read_text())['state'],'stopped')
 def test_stopped_or_circuit_capture_and_stale_watcher_are_not_complete(self):
  cap=self.capture/'progress.json';watch=self.watch/'progress.json'
  queue=self.capture/'queue.json';queue.write_text('{}');os.utime(queue,ns=(50,50))
  watch.write_text(json.dumps({'status':'capture_exited_final_scan_complete'}))
  for state in ('stopped','circuit_breaker','running'):
   cap.write_text(json.dumps({'status':state}));os.utime(cap,ns=(100,100));os.utime(watch,ns=(200,200))
   self.assertFalse(REAL_CAPTURE_COMPLETED())
  cap.write_text(json.dumps({'status':'queue_exhausted'}));os.utime(cap,ns=(300,300));os.utime(watch,ns=(200,200))
  self.assertFalse(REAL_CAPTURE_COMPLETED());os.utime(watch,ns=(400,400));self.assertTrue(REAL_CAPTURE_COMPLETED())
if __name__=='__main__':unittest.main()
