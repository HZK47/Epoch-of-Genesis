"""Offline transition, stop-ownership and crash-recovery checks."""
import contextlib,importlib.util,json,os,sys,tempfile,time,unittest
from pathlib import Path
from unittest import mock
PROJECT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
MODULE=Path(os.environ.get('EOG_TEST_SLICE',str(PROJECT/'tools/agent/research_slice_coordinator.py')))
sys.path.insert(0,str(PROJECT/'tools/agent'))
spec=importlib.util.spec_from_file_location('slice_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);REAL_LAUNCH=m.launch;REAL_INVENTORY=m.inventory_roles

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=PROJECT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.source=self.root/'source';self.candidate=self.root/'candidate';self.static=self.root/'static';self.state=self.root/'state'
  for x in (self.source,self.candidate,self.static,self.state):x.mkdir()
  self.sourceq=self.source/'queue.json';self.staticq=self.static/'queue.json';self.sourceq.write_text('{"source":1}');self.staticq.write_text(json.dumps({'schema':'eog-static-evidence-queue/v1','items':list(range(10))}))
  attrs={'STATE':self.state,'JOURNAL':self.state/'journal.json','STOP':self.state/'stop.requested',
   'SOURCE':self.source,'CANDIDATE':self.candidate,'STATIC':self.static,'SOURCE_QUEUE':self.sourceq,'STATIC_QUEUE':self.staticq,
   'PAUSES':{'capture':self.source/'slice-stop.requested','candidate':self.candidate/'slice-stop.requested'},
   'OWNER':{'capture':self.source/'stop.requested','candidate':self.candidate/'stop.requested','static':self.static/'stop.requested'},
   'LOCKS':{'capture':self.source/'worker.lock','candidate':self.candidate/'worker.lock','supervisor':self.source/'supervisor.lock','static':self.static/'worker.lock'}}
  for name,value in attrs.items():
   patch=mock.patch.object(m,name,value);patch.start();self.addCleanup(patch.stop)
  self.launches=[]
  def launch(state,role):
   self.launches.append(role);state['processes'][role]={'pid':100+len(self.launches),'created':200+len(self.launches)};m.save(state)
  for name,side in [('inventory_roles',lambda:[]),('no_matching_processes',lambda:True),('free_locks',lambda:True),('static_child_clear',lambda:True),('process_dead',lambda _:True),('launch',launch)]:
   patch=mock.patch.object(m,name,side_effect=side);patch.start();self.addCleanup(patch.stop)
 def state0(self):return m.prepare(['capture','candidate','supervisor'])
 def stopped_checkpoints(self):
  (self.candidate/'binding.json').write_text(json.dumps({'schema':'eog-capture-binding/v1','queue_sha256':m.digest(self.sourceq),'queue_mtime_ns':self.sourceq.stat().st_mtime_ns}))
  (self.source/'progress.json').write_text('{"status":"stopped"}')
  (self.candidate/'progress.json').write_text('{"status":"stopped"}')
 def static_progress(self,state,status,index=None):
  if index is not None:
   (self.static/'batch-checkpoint.json').write_text(json.dumps({'schema':'eog-static-batch/v1','queue_sha256':state['static_sha256'],'next_index':index,'audited':index,'deferred':0,'interrupted':0}))
  (self.static/'progress.json').write_text(json.dumps({'state':status,'queue_sha256':state['static_sha256']}))
 def test_full_round_and_durable_recovery_without_duplicate_launch(self):
  s=self.state0();self.assertEqual(m.step(s,1000),'research_launching');self.assertEqual(m.load()['phase'],'research_launch')
  self.assertEqual(m.step(s,1000),'research_started');self.assertEqual(self.launches,['capture','candidate','supervisor'])
  self.assertEqual(m.step(s,1599),'research_running');self.assertEqual(m.step(s,1600),'draining')
  for marker in m.PAUSES.values():self.assertEqual(json.loads(marker.read_text()),m.owned_marker(s['token']))
  self.stopped_checkpoints();self.assertEqual(m.step(s,1601),'drained');self.assertEqual(m.step(s,1602),'static_launching')
  self.assertEqual(m.step(s,1603),'static_started');self.assertEqual(self.launches[-1],'static')
  self.static_progress(s,'batch_complete',1)
  self.assertEqual(m.step(s,1604),'static_finished');self.assertEqual(m.load()['phase'],'research_start')
  self.assertEqual(m.step(s,1605),'research_launching');self.assertTrue(all(not p.exists() for p in m.PAUSES.values()))
 def test_owner_stop_during_pause_is_never_removed_or_resumed(self):
  s=self.state0();m.step(s,1000);m.OWNER['capture'].write_text('{"owner":true}')
  self.assertEqual(m.step(s,1000),'research_started');self.assertEqual(self.launches,['candidate'])
  self.assertEqual(json.loads(m.OWNER['capture'].read_text()),{'owner':True})
 def test_foreign_pause_and_existing_owner_stop_fail_closed(self):
  m.OWNER['capture'].write_text('{"owner":true}')
  with self.assertRaisesRegex(ValueError,'owner_or_foreign_stop_present'):self.state0()
  self.assertTrue(m.OWNER['capture'].exists());m.OWNER['capture'].unlink()
  m.PAUSES['capture'].write_text('{"other":true}')
  with self.assertRaisesRegex(ValueError,'owner_or_foreign_stop_present'):self.state0()
  self.assertEqual(json.loads(m.PAUSES['capture'].read_text()),{'other':True})
 def test_crash_after_identity_saved_does_not_relaunch(self):
  s=self.state0();m.step(s,1000);s['processes']['capture']={'pid':11,'created':12};m.save(s)
  s=m.load();self.assertEqual(m.step(s,1001),'research_started');self.assertEqual(self.launches,['candidate','supervisor'])
 def test_inventory_returns_only_role_and_process_ids(self):
  exe=str(m.ROOT/'.tools/python/python.exe');target=str(m.ROOT/'tools/agent/modrinth_capture_queue.py')
  row={'command':'fixture command','exe':exe,'pid':11,'parent':1};good=mock.Mock(stdout=json.dumps([row]))
  with mock.patch.object(m,'inventory_roles',new=REAL_INVENTORY),mock.patch.object(m,'windows_argv',return_value=[exe,'-I','-B',target,'--work']),mock.patch.object(m.subprocess,'run',return_value=good):
   self.assertEqual(m.inventory_roles(),[{'role':'capture','pid':11,'parent':1}])
  bad=mock.Mock(stdout=json.dumps([dict(row,extra='secret')]))
  with mock.patch.object(m,'inventory_roles',new=REAL_INVENTORY),mock.patch.object(m.subprocess,'run',return_value=bad):
   with self.assertRaisesRegex(ValueError,'process_inventory_invalid'):m.inventory_roles()
 def test_process_classification_rejects_wrong_checkout_and_arbitrary_c(self):
  root=self.root/'project with spaces';exe=str(root/'.tools/python/python.exe');target=str(root/'tools/agent/modrinth_capture_queue.py');other=str(self.root/'other/tools/agent/modrinth_capture_queue.py')
  with mock.patch.object(m,'ROOT',root):
   self.assertEqual(m.classify_process(exe,[exe,'-I','-B',target,'--work']),'capture')
   self.assertEqual(m.classify_process(exe,[exe,'-I','-S','-u','-c',m.BOOTSTRAP,str(root/'.tools/venv'),target,'--work']),'capture')
   with self.assertRaisesRegex(ValueError,'untrusted_producer_path'):m.classify_process(exe,[exe,'-I',other,'--work'])
   with self.assertRaisesRegex(ValueError,'ambiguous_producer_command'):m.classify_process(exe,[exe,'-c','print('+repr(target)+')','--work'])
   with self.assertRaisesRegex(ValueError,'untrusted_python_process'):m.classify_process(str(self.root/'outside/python.exe'),[exe,'-I',target,'--work'])
 @unittest.skipUnless(os.name=='nt','Windows command line parser')
 def test_windows_argv_preserves_quoted_project_paths(self):
  root=self.root/'project with spaces';exe=str(root/'.tools/python/python.exe');target=str(root/'tools/agent/modrinth_candidate_queue.py')
  with mock.patch.object(m,'ROOT',root):
   argv=m.windows_argv('"'+exe+'" -I -B "'+target+'" --resume')
   self.assertEqual(m.classify_process(exe,argv),'candidate')
 def test_active_producers_are_rejected_before_any_phase_lock_check(self):
  inventory=[{'role':'capture','pid':11,'parent':1},{'role':'capture','pid':12,'parent':11},{'role':'candidate','pid':21,'parent':1}]
  with mock.patch.object(m,'inventory_roles',return_value=inventory),mock.patch.object(m,'live_identity',side_effect=lambda pid:{'pid':pid,'created':pid+100}),mock.patch.object(m,'free_locks',side_effect=AssertionError('must not check locks')),mock.patch.object(m,'static_child_clear',side_effect=AssertionError('must not check locks')):
   with self.assertRaisesRegex(ValueError,'active_worker_adoption_not_supported'):self.state0()
  self.assertEqual(self.launches,[])
 def test_related_worker_blocks_before_any_phase_lock_check(self):
  with mock.patch.object(m,'no_matching_processes',return_value=False),mock.patch.object(m,'free_locks',side_effect=AssertionError('must not check locks')),mock.patch.object(m,'static_child_clear',side_effect=AssertionError('must not check locks')):
   with self.assertRaisesRegex(ValueError,'initial_workers_or_orphans_present'):self.state0()
 def test_related_worker_blocks_phase_admission_before_lock_checks(self):
  for phase in ('research_start','static_start','static_launch','static'):
   with self.subTest(phase=phase):
    s=self.state0();s['phase']=phase
    if phase=='static':s['processes']={'static':{'pid':123,'created':456}}
    with mock.patch.object(m,'no_matching_processes',return_value=False),mock.patch.object(m,'free_locks',side_effect=AssertionError('must not check locks')),mock.patch.object(m,'static_child_clear',side_effect=AssertionError('must not check locks')):
     self.assertEqual(m.step(s,1000),'static_draining' if phase=='static' else 'waiting_for_quiescence')
    m.JOURNAL.unlink()
 def test_related_worker_blocks_drain_admission_before_lock_checks(self):
  s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600);self.stopped_checkpoints()
  with mock.patch.object(m,'no_matching_processes',return_value=False),mock.patch.object(m,'free_locks',side_effect=AssertionError('must not check locks')),mock.patch.object(m,'static_child_clear',side_effect=AssertionError('must not check locks')):
   self.assertEqual(m.step(s,1601),'waiting_for_phase_admission')
 def test_adoption_refuses_multiple_or_unmanaged_trees(self):
  dup=[{'role':'capture','pid':11,'parent':1},{'role':'capture','pid':12,'parent':1}]
  with self.assertRaisesRegex(ValueError,'ambiguous_producer_tree'):m.adopt_roles(['capture'],dup)
  with self.assertRaisesRegex(ValueError,'unmanaged_producer_running'):m.adopt_roles(['candidate'],[dup[0]])
  with self.assertRaisesRegex(ValueError,'static_already_running'):m.adopt_roles(['capture'],[{'role':'static','pid':99,'parent':1}])
 def test_ambiguous_launch_never_retried(self):
  s=self.state0();s['launching']='capture';m.save(s)
  with self.assertRaisesRegex(ValueError,'ambiguous_launch'):m.step(m.load(),1000)
  self.assertEqual(self.launches,[])
 def test_stale_stopped_checkpoint_blocks_static(self):
  s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600);self.stopped_checkpoints()
  os.utime(self.source/'progress.json',(1,1))
  with self.assertRaisesRegex(ValueError,'capture_checkpoint_unverified'):m.step(s,1601)
  self.assertNotIn('static',self.launches)
 def test_prepare_and_load_reject_incomplete_role_sets(self):
  for roles in (['capture'],['candidate'],['supervisor'],[]):
   with self.subTest(roles=roles),self.assertRaisesRegex(ValueError,'invalid_roles'):m.prepare(roles)
  state=self.state0();state['roles']=['capture'];m.save(state)
  with self.assertRaisesRegex(ValueError,'invalid_roles'):m.load()
 def test_corrupt_or_nonfinite_journal_never_runs(self):
  self.state0();m.JOURNAL.write_text('{"schema":"x","schema":"y"}')
  with self.assertRaisesRegex(ValueError,'duplicate_json_key'):m.load()
  m.JOURNAL.write_text('{"deadline":NaN}')
  with self.assertRaisesRegex(ValueError,'nonfinite_json_number'):m.load()
  self.assertEqual(self.launches,[])
 def test_clock_regression_blocks_before_pause(self):
  s=self.state0();m.step(s,1000);m.step(s,1000)
  with self.assertRaisesRegex(ValueError,'clock_regressed'):m.step(s,1)
  self.assertTrue(all(not p.exists() for p in m.PAUSES.values()))
 def test_queue_change_stops_all_further_work(self):
  s=self.state0();self.sourceq.write_text('{"source":2}')
  with self.assertRaisesRegex(ValueError,'queue_changed'):m.step(s,1000)
  self.assertEqual(self.launches,[])
 def test_live_or_unknown_process_blocks_drain(self):
  s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600)
  with mock.patch.object(m,'process_dead',return_value=False):self.assertEqual(m.step(s,1601),'draining')
  self.assertNotIn('static',self.launches)
 def test_terminal_queues_avoid_restarting_completed_research(self):
  s=self.state0();m.step(s,1000)
  (self.source/'progress.json').write_text('{"status":"queue_exhausted"}')
  (self.candidate/'binding.json').write_text(json.dumps({'schema':'eog-capture-binding/v1','queue_sha256':s['source_sha256'],'queue_mtime_ns':self.sourceq.stat().st_mtime_ns}))
  (self.candidate/'progress.json').write_text('{"status":"capture_exited_final_scan_complete"}')
  stamp=(self.source/'progress.json').stat().st_mtime_ns+1000000000;os.utime(self.candidate/'progress.json',ns=(stamp,stamp))
  self.assertEqual(m.step(s,1000),'research_complete');self.assertEqual(self.launches,[]);self.assertTrue(s['research_done'])
 def test_windows_sharing_retry_aborts_if_checkpoint_changes(self):
  p=self.state/'retry.json';p.write_text('old');err=PermissionError('synthetic');err.winerror=5;calls=[]
  def fail(path,value):calls.append(1);raise err
  with mock.patch.object(m.capture,'atomic',side_effect=fail),mock.patch.object(m.time,'sleep',side_effect=lambda _:p.write_text('new')):
   with self.assertRaisesRegex(ValueError,'checkpoint_changed_during_retry'):m.atomic_checked(p,{'next':1})
  self.assertEqual(calls,[1]);self.assertEqual(p.read_text(),'new')
 def test_windows_sharing_retry_is_bounded(self):
  p=self.state/'retry.json';p.write_text('old');err=PermissionError('synthetic');err.winerror=32
  with mock.patch.object(m.capture,'atomic',side_effect=err) as action,mock.patch.object(m.time,'sleep'):
   with self.assertRaises(PermissionError):m.atomic_checked(p,{'next':1})
  self.assertEqual(action.call_count,3);self.assertEqual(p.read_text(),'old')
 @unittest.skipUnless(os.name=='nt','Windows gated process fixture')
 def test_actual_gated_process_records_identity_before_work(self):
  s=self.state0();child=self.root/'fake-worker.py';marker=self.root/'worker-ran'
  child.write_text('import pathlib,time\npathlib.Path('+repr(str(marker))+').write_text("ok")\ntime.sleep(1)\n',encoding='utf8')
  relative=os.path.relpath(child,PROJECT/'tools/agent');scripts=dict(m.SCRIPTS);scripts['capture']=relative
  with mock.patch.object(m,'ROOT',PROJECT),mock.patch.object(m,'SCRIPTS',scripts),mock.patch.object(m,'launch',REAL_LAUNCH):m.launch(s,'capture')
  self.assertIsNone(s['launching']);identity=s['processes']['capture'];self.assertEqual(m.load()['processes']['capture'],identity)
  deadline=time.monotonic()+8
  while not marker.exists() and time.monotonic()<deadline:time.sleep(.05)
  self.assertTrue(marker.exists());self.assertEqual(m.process_state(identity),'live')
  deadline=time.monotonic()+8
  while not m.scheduler.original_process_dead(identity['pid'],identity['created']) and time.monotonic()<deadline:time.sleep(.05)
  self.assertTrue(m.scheduler.original_process_dead(identity['pid'],identity['created']));self.assertEqual(m.process_state(identity),'dead')
 @unittest.skipUnless(os.name=='nt','Windows gated process fixture')
 def test_failed_identity_persistence_never_authorizes_worker(self):
  s=self.state0();child=self.root/'fake-worker.py';marker=self.root/'must-not-run'
  child.write_text('import pathlib\npathlib.Path('+repr(str(marker))+').write_text("bad")\n',encoding='utf8')
  relative=os.path.relpath(child,PROJECT/'tools/agent');scripts=dict(m.SCRIPTS);scripts['capture']=relative;original=m.save;calls=[]
  def fail_second(state):
   calls.append(1)
   if len(calls)==2:raise OSError('fixture persistence failure')
   return original(state)
  with mock.patch.object(m,'ROOT',PROJECT),mock.patch.object(m,'SCRIPTS',scripts),mock.patch.object(m,'launch',REAL_LAUNCH),mock.patch.object(m,'save',side_effect=fail_second):
   with self.assertRaises(OSError):m.launch(s,'capture')
  self.assertFalse(marker.exists());self.assertEqual(m.load()['launching'],'capture')
 def test_static_lock_timeout_retries_are_bounded_without_resetting_checkpoint(self):
  s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600);self.stopped_checkpoints();m.step(s,1601)
  checkpoint=self.static/'batch-checkpoint.json';self.static_progress(s,'waiting_for_phase_locks',7)
  m.step(s,1602)
  for attempt in range(3):
   self.assertEqual(m.step(s,1603+attempt*3),'static_started')
   self.static_progress(s,'waiting_for_phase_locks')
   if attempt<2:
    self.assertEqual(m.step(s,1604+attempt*3),'static_retry_pending');self.assertEqual(s['static_retry'],attempt+1)
   else:
    with self.assertRaisesRegex(ValueError,'static_phase_retry_exhausted'):m.step(s,1604+attempt*3)
  self.assertEqual(json.loads(checkpoint.read_text())['next_index'],7)
 def test_static_lock_timeout_rejects_changed_checkpoint(self):
  s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600);self.stopped_checkpoints();m.step(s,1601)
  checkpoint=self.static/'batch-checkpoint.json';self.static_progress(s,'waiting_for_phase_locks',7);m.step(s,1602);m.step(s,1603)
  self.static_progress(s,'waiting_for_phase_locks',8)
  with self.assertRaisesRegex(ValueError,'static_checkpoint_unverified'):m.step(s,1604)
 def test_static_finishes_first_but_research_continues_until_terminal(self):
  s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600);self.stopped_checkpoints();m.step(s,1601);m.step(s,1602);m.step(s,1603)
  self.static_progress(s,'queue_exhausted',10);self.assertEqual(m.step(s,1604),'static_finished');self.assertEqual(s['phase'],'research_start')
  m.step(s,1605);self.assertEqual(m.step(s,1606),'research_started');self.assertEqual(s['phase'],'research');self.assertFalse(s['research_done'])
  (self.source/'progress.json').write_text('{"status":"queue_exhausted"}')
  (self.candidate/'binding.json').write_text(json.dumps({'schema':'eog-capture-binding/v1','queue_sha256':s['source_sha256'],'queue_mtime_ns':self.sourceq.stat().st_mtime_ns}))
  (self.candidate/'progress.json').write_text('{"status":"capture_exited_final_scan_complete"}')
  stamp=(self.source/'progress.json').stat().st_mtime_ns+1000000000;os.utime(self.candidate/'progress.json',ns=(stamp,stamp))
  self.assertEqual(m.step(s,1607),'done');self.assertTrue(s['research_done'])
 def make_static_done_research(self):
  s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600);self.stopped_checkpoints();m.step(s,1601);m.step(s,1602);m.step(s,1603)
  self.static_progress(s,'queue_exhausted',10);m.step(s,1604);m.step(s,1605);m.step(s,1606);return s
 def test_static_done_dead_or_unknown_producer_is_visibly_blocked(self):
  for observed,reason in (('dead','producer_exited_capture'),('unknown','producer_liveness_unknown_capture')):
   with self.subTest(observed=observed):
    s=self.make_static_done_research()
    with mock.patch.object(m,'process_state',return_value=observed):self.assertEqual(m.step(s,1607),'blocked')
    self.assertEqual(m.load()['blocked_reason'],reason)
    m.JOURNAL.unlink();(self.static/'progress.json').unlink();(self.static/'batch-checkpoint.json').unlink()
    for marker in m.PAUSES.values():marker.unlink(missing_ok=True)
 def test_static_done_owner_stop_is_visible_and_preserved(self):
  s=self.make_static_done_research();m.OWNER['capture'].write_text('{"owner":true}')
  self.assertEqual(m.step(s,1607),'blocked');self.assertEqual(m.load()['blocked_reason'],'owner_stop_capture')
  self.assertEqual(json.loads(m.OWNER['capture'].read_text()),{'owner':True})
 def test_static_done_stale_producer_checkpoints_are_visible(self):
  s=self.make_static_done_research();os.utime(self.source/'progress.json',(1,1));os.utime(self.candidate/'progress.json',(1,1))
  with mock.patch.object(m,'process_state',return_value='live'):self.assertEqual(m.step(s,10000),'blocked')
  self.assertEqual(m.load()['blocked_reason'],'producer_checkpoints_stale')
 def test_stale_success_and_unchanged_checkpoint_cannot_finish_static(self):
  for status,index in (('batch_complete',1),('queue_exhausted',10)):
   with self.subTest(status=status):
    s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600);self.stopped_checkpoints();m.step(s,1601)
    self.static_progress(s,status,index);m.step(s,1602);m.step(s,1603)
    os.utime(self.static/'progress.json',(1,1))
    with self.assertRaisesRegex(ValueError,'static_checkpoint_unverified'):m.step(s,1604)
    m.JOURNAL.unlink();(self.static/'progress.json').unlink();(self.static/'batch-checkpoint.json').unlink()
    for marker in m.PAUSES.values():marker.unlink(missing_ok=True)
 def test_fresh_batch_success_requires_checkpoint_advancement(self):
  s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600);self.stopped_checkpoints();m.step(s,1601)
  self.static_progress(s,'batch_complete',1);m.step(s,1602);m.step(s,1603);self.static_progress(s,'batch_complete')
  with self.assertRaisesRegex(ValueError,'static_checkpoint_unverified'):m.step(s,1604)
 def test_static_owner_stop_is_preserved(self):
  s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600);self.stopped_checkpoints();m.step(s,1601)
  m.OWNER['static'].write_text('{"owner":true}')
  with self.assertRaisesRegex(ValueError,'static_owner_stop_present'):m.step(s,1602)
  self.assertTrue(m.OWNER['static'].exists());self.assertNotIn('static',self.launches)
 def paused_drain(self):
  s=self.state0();m.step(s,1000);m.step(s,1000);m.step(s,1600);self.stopped_checkpoints();m.STOP.write_text('{"requested":true}')
  for path in (self.source/'progress.json',self.candidate/'progress.json'):os.utime(path,(1601,1601))
  return s
 def test_extend_preserves_original_stopped_checkpoint_freshness(self):
  s=self.paused_drain();old_deadline=s['deadline'];journal_sha=m.digest(m.JOURNAL);stop_sha=m.digest(m.STOP);old_stop=m.STOP.read_bytes();old_pauses={k:v.read_bytes() for k,v in m.PAUSES.items()}
  result=m.extend_paused_drain(journal_sha,stop_sha,now=2600);self.assertEqual(result['original_drain_started'],1600);self.assertEqual(result['deadline'],3500);self.assertEqual(m.STOP.read_bytes(),old_stop)
  self.assertEqual({k:v.read_bytes() for k,v in m.PAUSES.items()},old_pauses);restored=m.load();self.assertEqual(restored['drain_started'],1600);self.assertGreater(restored['deadline'],old_deadline)
  self.assertEqual(m.step(restored,2601),'drained');self.assertNotIn('drain_started',m.load())
 def test_extend_rejects_stale_original_checkpoint(self):
  self.paused_drain();os.utime(self.source/'progress.json',(1599,1599));m.extend_paused_drain(m.digest(m.JOURNAL),m.digest(m.STOP),now=2600)
  with self.assertRaisesRegex(ValueError,'capture_checkpoint_unverified'):m.step(m.load(),2601)
 def test_extend_rejects_wrong_journal_or_stop_or_foreign_markers(self):
  self.paused_drain();before=m.JOURNAL.read_bytes();stop=m.digest(m.STOP)
  with self.assertRaisesRegex(ValueError,'journal_changed'):m.extend_paused_drain('a'*64,stop,now=2600)
  with self.assertRaisesRegex(ValueError,'coordinator_stop_mismatch'):m.extend_paused_drain(m.digest(m.JOURNAL),'a'*64,now=2600)
  m.PAUSES['candidate'].write_text('{"foreign":true}')
  with self.assertRaisesRegex(ValueError,'pause_ownership_unverified'):m.extend_paused_drain(m.digest(m.JOURNAL),stop,now=2600)
  self.assertEqual(m.JOURNAL.read_bytes(),before);self.assertTrue(m.STOP.exists())
 def test_extend_rejects_owner_stop_and_preserves_all_markers(self):
  self.paused_drain();before=m.JOURNAL.read_bytes();m.OWNER['capture'].write_text('{"requested":true}')
  with self.assertRaisesRegex(ValueError,'owner_stop_present'):m.extend_paused_drain(m.digest(m.JOURNAL),m.digest(m.STOP),now=2600)
  self.assertEqual(m.JOURNAL.read_bytes(),before);self.assertTrue(m.STOP.exists());self.assertTrue(m.OWNER['capture'].exists())
 def test_repeated_extension_keeps_original_start_and_obeys_new_deadline(self):
  self.paused_drain();m.extend_paused_drain(m.digest(m.JOURNAL),m.digest(m.STOP),now=2600);m.extend_paused_drain(m.digest(m.JOURNAL),m.digest(m.STOP),now=4000)
  state=m.load();self.assertEqual(state['drain_started'],1600);self.assertEqual(state['deadline'],4900)
  with self.assertRaisesRegex(ValueError,'producer_drain_timeout'):m.step(state,4901)
 def test_extension_is_fenced_by_queue_identity(self):
  self.paused_drain();before=m.JOURNAL.read_bytes();self.sourceq.write_text('{"different":true}')
  with self.assertRaisesRegex(ValueError,'queue_changed'):m.extend_paused_drain(m.digest(m.JOURNAL),m.digest(m.STOP),now=2600)
  self.assertEqual(m.JOURNAL.read_bytes(),before)
 def test_extension_rejects_out_of_range_clock_before_journal_write(self):
  self.paused_drain();before=m.JOURNAL.read_bytes();stop=m.STOP.read_bytes()
  for now in (float('nan'),-1,4102444800-m.DRAIN_SECONDS,float('inf')):
   with self.subTest(now=now):
    with self.assertRaisesRegex(ValueError,'invalid_time'):m.extend_paused_drain(m.digest(m.JOURNAL),m.digest(m.STOP),now=now)
    self.assertEqual(m.JOURNAL.read_bytes(),before);self.assertEqual(m.STOP.read_bytes(),stop)
if __name__=='__main__':unittest.main(verbosity=2)