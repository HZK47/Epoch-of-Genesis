import contextlib, gc, hashlib, importlib.util, json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
directory=Path(os.environ.get('EOG_TEST_NVIDIA_DIR',str(ROOT/'tools/agent')))
bridge_path=Path(os.environ.get('EOG_TEST_BRIDGE_DIR',str(ROOT/'tools/agent')))/'nvidia_mcp.py'
sys.path.insert(0,str(bridge_path.parent))
assert hashlib.sha256(bridge_path.read_bytes()).hexdigest()=='6519714ed83c13c49b6427ac57c434262824ae731b977cf2982eff728a6025f5'
spec=importlib.util.spec_from_file_location('nvidia_mcp',bridge_path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge);sys.modules['nvidia_mcp']=bridge
REAL_FILE_LOCK=bridge.file_lock
spec=importlib.util.spec_from_file_location('nvidia_source_bound_child',directory/'nvidia_source_bound_child.py');child=importlib.util.module_from_spec(spec);spec.loader.exec_module(child);sys.modules['nvidia_source_bound_child']=child
spec=importlib.util.spec_from_file_location('source_scheduler',directory/'nvidia_source_bound_scheduler.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
REAL_SOURCE_PHASE=m.source_phase

class SchedulerTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.work=self.root/'work';self.runid='e'*32
  self.tasks=[{'record_id':'manifest:%06d'%i,'receipt_sha256':'a'*64} for i in range(1,6)]
  self.worker=self.root/'fake_worker.py';self.worker.write_text('import sys,json\nsys.stdin.buffer.read(65)\nprint(json.dumps({"status":"candidate_unverified","request_id":"'+('b'*64)+'","candidate_sha256":"'+('c'*64)+'","candidate":"fixture"}))\n')
  patches=[mock.patch.object(m,'ROOT',self.root),mock.patch.object(m,'STATE',self.work/'jobs'),mock.patch.object(child,'WORK',self.work),mock.patch.object(m,'CHILD',self.worker),mock.patch.object(m.coordinator,'COORD',self.root/'jar'),mock.patch.object(m.coordinator,'SCHEDULER_LOCK',self.root/'limits/research-scheduler.lock'),mock.patch.object(m,'source_phase',side_effect=lambda *a,**kw:contextlib.nullcontext()),
   mock.patch.object(m,'LIVE_ENABLED',True),mock.patch.object(child,'LIVE_ENABLED',True),mock.patch.object(bridge,'file_lock',side_effect=lambda path,wait:contextlib.nullcontext()),
   mock.patch.object(m,'prepare_job',return_value=(self.tasks,'d'*64)),
   mock.patch.object(m,'validate_cached',return_value={'request_id':'b'*64,'candidate_sha256':'c'*64,'candidate':'fixture'})]
  for p in patches:p.start();self.addCleanup(p.stop)
 def test_running_plan_reports_progress_without_publishing_ready(self):
  def prepare(runid,stop,report):
   report({'phase':'discovery','checked':4,'total':9,'eligible':3,'deferred':1})
   data=json.loads((self.work/'jobs'/runid/'progress.json').read_bytes())
   self.assertEqual((data['state'],data['checked'],data['eligible']),('planning',4,3))
   self.assertFalse((self.work/'runs'/(runid+'.ready.json')).exists())
   raise m.PlanStopped()
  with mock.patch.object(m,'prepare_job',side_effect=prepare):self.assertEqual(m.work(self.runid),'stopped')
 def test_scheduler_completes_bounded_batches_and_resumes_without_calls(self):
  self.assertEqual(m.work(self.runid),'queue_processed')
  progress=json.loads((self.work/'jobs'/self.runid/'progress.json').read_bytes());self.assertEqual(progress['counts']['candidate_unverified'],5)
  with mock.patch.object(m.subprocess,'Popen',side_effect=AssertionError('duplicate process')):
   self.assertEqual(m.work(self.runid),'queue_processed')
 def test_three_worker_failures_trip_persistent_circuit(self):
  self.worker.write_text('import sys\nsys.stdin.buffer.read(65)\nsys.exit(1)\n')
  self.assertEqual(m.work(self.runid),'circuit_breaker')
  with mock.patch.object(m.subprocess,'Popen',side_effect=AssertionError('circuit restarted')):
   self.assertEqual(m.work(self.runid,resume=True),'circuit_breaker')
 def test_stop_before_claim_and_explicit_resume(self):
  job=self.work/'jobs'/self.runid;job.mkdir(parents=True);(job/'stop.requested').write_text('{}')
  with mock.patch.object(m.subprocess,'Popen',side_effect=AssertionError('started after stop')):
   self.assertEqual(m.work(self.runid),'stopped')
  self.assertEqual(m.work(self.runid,resume=True),'queue_processed')
 def test_unidentified_started_claim_fails_closed(self):
  job=self.work/'jobs'/self.runid;job.mkdir(parents=True)
  records={t['record_id']:{'status':'started' if i==0 else 'deferred','launches':1} for i,t in enumerate(self.tasks)}
  (job/'checkpoint.json').write_text(json.dumps({'schema':'eog-nvidia-job-checkpoint/v1','run_id':self.runid,'plan_sha256':'d'*64,'records':records,'consecutive_errors':0}))
  with mock.patch.object(m.subprocess,'Popen',side_effect=AssertionError('unknown orphan relaunched')):
   self.assertEqual(m.work(self.runid),'awaiting_global_orphan')
 def test_live_orphan_must_exit_before_relaunch(self):
  job=self.work/'jobs'/self.runid;job.mkdir(parents=True)
  sleeper=self.root/'sleep.py';sleeper.write_text('import time\ntime.sleep(10)\n')
  proc=subprocess.Popen([sys.executable,str(sleeper)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  try:
   pid,created=m.process_identity(proc);self.assertFalse(m.original_process_dead(pid,created));self.assertTrue(m.original_process_dead(pid,created+1));self.assertFalse(m.original_process_dead(None,None))
   records={t['record_id']:{'status':'started' if i==0 else 'deferred','launches':1} for i,t in enumerate(self.tasks)}
   records[self.tasks[0]['record_id']].update(pid=pid,process_created=created)
   (job/'checkpoint.json').write_text(json.dumps({'schema':'eog-nvidia-job-checkpoint/v1','run_id':self.runid,'plan_sha256':'d'*64,'records':records,'consecutive_errors':0}))
   with mock.patch.object(m.subprocess,'Popen',side_effect=AssertionError('live orphan relaunched')):
    self.assertEqual(m.work(self.runid),'awaiting_global_orphan')
   proc.terminate();proc.wait(timeout=5);self.assertTrue(m.original_process_dead(pid,created))
   self.assertEqual(m.work(self.runid),'queue_processed')
   ledger=json.loads((job/'checkpoint.json').read_bytes());self.assertEqual(ledger['records'][self.tasks[0]['record_id']]['launches'],2)
  finally:
   if proc.poll() is None:proc.kill();proc.wait(timeout=5)
 def test_real_scheduler_crash_does_not_duplicate_live_orphan(self):
  self.worker.write_text('import time,json\ntime.sleep(3)\nprint(json.dumps({"status":"candidate_unverified"}))\n')
  job=self.work/'jobs'/self.runid;job.mkdir(parents=True)
  only=[self.tasks[0]];harness=self.root/'scheduler_harness.py'
  harness.write_text("""import contextlib,importlib.util,json,os,sys
from pathlib import Path
from unittest import mock
base=Path(sys.argv[1]);worker=Path(sys.argv[2]);root=Path(sys.argv[3]);runid=sys.argv[4];tasks=json.loads(sys.argv[5])
bp=Path(os.environ.get('EOG_TEST_BRIDGE_DIR',str(base)))/'nvidia_mcp.py';sys.path.insert(0,str(bp.parent));spec=importlib.util.spec_from_file_location('nvidia_mcp',bp);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge);sys.modules['nvidia_mcp']=bridge
REAL_FILE_LOCK=bridge.file_lock
spec=importlib.util.spec_from_file_location('nvidia_source_bound_child',base/'nvidia_source_bound_child.py');child=importlib.util.module_from_spec(spec);spec.loader.exec_module(child);sys.modules['nvidia_source_bound_child']=child
spec=importlib.util.spec_from_file_location('scheduler',base/'nvidia_source_bound_scheduler.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.ROOT=root;m.STATE=root/'work/jobs';m.CHILD=worker;m.LIVE_ENABLED=True;child.LIVE_ENABLED=True;child.WORK=root/'work'
bridge.file_lock=lambda *a,**kw:contextlib.nullcontext();m.source_phase=lambda *a,**kw:contextlib.nullcontext();m.prepare_job=lambda *a,**kw:(tasks,'d'*64)
m.work(runid)
""")
  with mock.patch.object(m,'CHILD',harness):command=m.worker_command(self.tasks[0],self.runid)[:6]+[str(directory),str(self.worker),str(self.root),self.runid,json.dumps(only)]
  proc=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  try:
   deadline=time.monotonic()+8;checkpoint=job/'checkpoint.json';row=None
   while time.monotonic()<deadline:
    try:
     row=json.loads(checkpoint.read_bytes())['records'][only[0]['record_id']]
     if row.get('pid') and row.get('process_created'):break
    except (OSError,ValueError,KeyError):pass
    if proc.poll() is not None:self.fail('fixture scheduler exited early')
    time.sleep(.05)
   self.assertTrue(row and row.get('pid'));pid=row['pid'];created=row['process_created']
   proc.kill();proc.wait(timeout=5);self.assertFalse(m.original_process_dead(pid,created))
   with mock.patch.object(m,'prepare_job',return_value=(only,'d'*64)),mock.patch.object(m.subprocess,'Popen',side_effect=AssertionError('orphan duplicated')):
    self.assertEqual(m.work(self.runid),'awaiting_global_orphan')
   deadline=time.monotonic()+8
   while not m.original_process_dead(pid,created) and time.monotonic()<deadline:time.sleep(.05)
   self.assertTrue(m.original_process_dead(pid,created))
   self.worker.write_text('import sys,json\nsys.stdin.buffer.read(65)\nprint(json.dumps({"status":"candidate_unverified","request_id":"'+('b'*64)+'","candidate_sha256":"'+('c'*64)+'","candidate":"fixture"}))\n')
   with mock.patch.object(m,'prepare_job',return_value=(only,'d'*64)):
    self.assertEqual(m.work(self.runid),'queue_processed')
  finally:
   if proc.poll() is None:proc.kill();proc.wait(timeout=5)
 def test_real_global_lock_blocks_second_scheduler_process(self):
  self.work.joinpath('jobs').mkdir(parents=True);ready=self.root/'lock-ready';script=self.root/'lock_worker.py'
  script.write_text("""import importlib.util,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).parent))
spec=importlib.util.spec_from_file_location('bridge',sys.argv[1]);b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b);b.STATE=Path(sys.argv[2])
with b.file_lock(Path(sys.argv[3]),wait=0):
 Path(sys.argv[4]).write_text('ready');time.sleep(5)
""")
  lock=self.work/'jobs'/'global-scheduler.lock';limiter=self.root/'limiter'
  proc=subprocess.Popen([sys.executable,str(script),str(bridge_path),str(limiter),str(lock),str(ready)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  try:
   deadline=time.monotonic()+5
   while not ready.exists() and time.monotonic()<deadline:time.sleep(.05)
   self.assertTrue(ready.exists())
   stop=self.root/'late-stop';status=self.root/'late-status'
   def stopped_sleep(seconds):
    # Global lock was busy: all earlier producer locks must be released.
    with REAL_FILE_LOCK(self.root/'.cache/agent/modrinth-source-queue/worker.lock',wait=0):pass
    stop.write_text('{}')
   with mock.patch.object(bridge,'STATE',limiter),mock.patch.object(bridge,'file_lock',side_effect=REAL_FILE_LOCK),mock.patch.object(m,'source_complete',return_value=True),mock.patch.object(m,'jar_safe',return_value=True):
    with self.assertRaises(m.PhaseStopped):
     with REAL_SOURCE_PHASE(stop,status,sleep=stopped_sleep):self.fail('global phase entered')
   self.assertEqual(json.loads(status.read_bytes())['state'],'waiting_for_phase_locks')
  finally:
   if proc.poll() is None:proc.terminate();proc.wait(timeout=5)
   gc.collect();time.sleep(.2)
 def test_same_run_concurrent_work_and_resume_do_not_touch_active_status(self):
  job=self.work/'jobs'/self.runid;job.mkdir(parents=True);entry=job/'entry.lock';status=job/'progress.json';stop=job/'stop.requested';checkpoint=job/'checkpoint.json'
  status.write_bytes(b'{"state":"working"}');stop.write_bytes(b'{"requested":true}');checkpoint.write_bytes(b'active-claims')
  ready=self.root/'entry-ready';limiter=self.root/'limiter';script=self.root/'entry_holder.py'
  script.write_text("""import importlib.util,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).parent))
spec=importlib.util.spec_from_file_location('bridge',sys.argv[1]);b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b);b.STATE=Path(sys.argv[2])
with b.file_lock(Path(sys.argv[3]),wait=0):Path(sys.argv[4]).write_text('ready');time.sleep(5)
""")
  proc=subprocess.Popen([sys.executable,str(script),str(bridge_path),str(limiter),str(entry),str(ready)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  try:
   deadline=time.monotonic()+5
   while not ready.exists() and time.monotonic()<deadline:time.sleep(.05)
   self.assertTrue(ready.exists())
   with mock.patch.object(bridge,'STATE',limiter),mock.patch.object(bridge,'file_lock',side_effect=REAL_FILE_LOCK),mock.patch.object(m.subprocess,'Popen',side_effect=AssertionError('duplicate child')):
    self.assertEqual(m.work(self.runid),'already_running');self.assertEqual(m.work(self.runid,resume=True),'already_running')
   self.assertEqual(status.read_bytes(),b'{"state":"working"}');self.assertEqual(stop.read_bytes(),b'{"requested":true}');self.assertEqual(checkpoint.read_bytes(),b'active-claims')
  finally:
   if proc.poll() is None:proc.terminate();proc.wait(timeout=5)
   gc.collect();time.sleep(.2)
 def test_orphan_from_other_job_blocks_all_new_workers(self):
  other=self.work/'jobs'/('f'*32);other.mkdir(parents=True);sleeper=self.root/'other_sleep.py';sleeper.write_text('import time\ntime.sleep(10)\n')
  proc=subprocess.Popen([sys.executable,str(sleeper)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  try:
   pid,created=m.process_identity(proc);record={'status':'started','launches':1,'pid':pid,'process_created':created}
   (other/'checkpoint.json').write_text(json.dumps({'schema':'eog-nvidia-job-checkpoint/v1','run_id':'f'*32,'records':{'manifest:000001':record}}))
   with mock.patch.object(m.subprocess,'Popen',side_effect=AssertionError('cross-job orphan duplicated')):
    self.assertEqual(m.work(self.runid),'awaiting_global_orphan')
   proc.terminate();proc.wait(timeout=5)
   self.assertEqual(m.work(self.runid),'queue_processed')
  finally:
   if proc.poll() is None:proc.kill();proc.wait(timeout=5)
 def test_phase_lock_order_and_fresh_parent_directories(self):
  order=[]
  @contextlib.contextmanager
  def lock(path,wait):
   self.assertEqual(wait,0);self.assertTrue(Path(path).parent.is_dir());order.append(Path(path));yield
  status=self.root/'status.json';stop=self.root/'stop'
  with mock.patch.object(bridge,'file_lock',side_effect=lock),mock.patch.object(m,'source_complete',return_value=True),mock.patch.object(m,'jar_safe',return_value=True):
   with REAL_SOURCE_PHASE(stop,status):pass
  source=self.root/'.cache/agent/modrinth-source-queue';candidate=self.root/'.cache/agent/modrinth-candidate-queue'
  self.assertEqual(order,[source/'supervisor.lock',candidate/'worker.lock',source/'worker.lock',self.root/'jar/coordinator.lock',self.root/'limits/research-scheduler.lock',self.work/'jobs/global-scheduler.lock'])
 def test_busy_phase_releases_partial_locks_before_wait_and_honors_stop(self):
  source=self.root/'.cache/agent/modrinth-source-queue';source.mkdir(parents=True);lockpath=source/'supervisor.lock';ready=self.root/'phase-ready';limiter=self.root/'limiter'
  script=self.root/'phase_holder.py';script.write_text("""import importlib.util,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).parent))
spec=importlib.util.spec_from_file_location('bridge',sys.argv[1]);b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b);b.STATE=Path(sys.argv[2])
with b.file_lock(Path(sys.argv[3]),wait=0):Path(sys.argv[4]).write_text('ready');time.sleep(5)
""")
  proc=subprocess.Popen([sys.executable,str(script),str(bridge_path),str(limiter),str(lockpath),str(ready)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  try:
   deadline=time.monotonic()+5
   while not ready.exists() and time.monotonic()<deadline:time.sleep(.05)
   self.assertTrue(ready.exists());stop=self.root/'phase-stop';status=self.root/'phase-status'
   def stopped_sleep(seconds):stop.write_text('{}')
   with mock.patch.object(bridge,'STATE',limiter),mock.patch.object(bridge,'file_lock',side_effect=REAL_FILE_LOCK),mock.patch.object(m,'source_complete',return_value=True),mock.patch.object(m,'jar_safe',return_value=True):
    with self.assertRaises(m.PhaseStopped):
     with REAL_SOURCE_PHASE(stop,status,sleep=stopped_sleep):self.fail('busy phase entered')
   self.assertEqual(json.loads(status.read_bytes())['state'],'waiting_for_phase_locks')
  finally:
   if proc.poll() is None:proc.terminate();proc.wait(timeout=5)
   gc.collect();time.sleep(.2)
 def test_source_phase_requires_exhausted_exact_queue_and_newer_final_scan(self):
  source=self.root/'.cache/agent/modrinth-source-queue';watch=self.root/'.cache/agent/modrinth-candidate-queue';source.mkdir(parents=True);watch.mkdir(parents=True)
  item={'record_id':'manifest:000001','name':'Sample','research_list':'manifest','source_link':'https://modrinth.com/mod/sample-mod','project_id':'AbCd1234','version_id':'Vrsn1234','scope':'candidate','deferred_reason':None}
  queue={'schema':'eog-modrinth-source-queue/v1','items':[item]};(source/'queue.json').write_text(json.dumps(queue));os.utime(source/'queue.json',ns=(5000000000,5000000000))
  sp=source/'progress.json';wp=watch/'progress.json';sp.write_text(json.dumps({'status':'queue_exhausted'}));wp.write_text(json.dumps({'status':'capture_exited_final_scan_complete'}))
  with mock.patch.object(m.watcher,'CAPTURE_STATE',source):
   binding=m.watcher.queue_binding(queue);(watch/'binding.json').write_text(json.dumps(binding));os.utime(sp,ns=(10000000000,10000000000));os.utime(wp,ns=(20000000000,20000000000))
   self.assertTrue(m.source_complete())
   sp.write_text(json.dumps({'status':'stopped'}));self.assertFalse(m.source_complete())
   sp.write_text(json.dumps({'status':'queue_exhausted'}));os.utime(sp,ns=(10000000000,10000000000));(watch/'binding.json').write_text(json.dumps({'queue_sha256':'wrong'}))
   with self.assertRaisesRegex(ValueError,'source_queue_binding_changed'):m.source_complete()
   os.utime(source/'queue.json',ns=(15000000000,15000000000));(watch/'binding.json').write_text(json.dumps(m.watcher.queue_binding(queue)));os.utime(wp,ns=(20000000000,20000000000))
   with self.assertRaisesRegex(ValueError,'source_checkpoint_stale'):m.source_complete()
 def test_phase_and_planning_failures_update_only_sanitized_status(self):
  job=self.work/'jobs'/self.runid;job.mkdir(parents=True);checkpoint=job/'checkpoint.json';journal=json.dumps({'schema':'eog-nvidia-job-checkpoint/v1','run_id':self.runid,'plan_sha256':'d'*64,'records':{t['record_id']:{'status':'pending','launches':0} for t in self.tasks},'consecutive_errors':0}).encode();checkpoint.write_bytes(journal)
  for reason in ('invalid_queue','jar_pending_reconciliation','no_useful_source_evidence','secret-prompt-sentinel'):
   @contextlib.contextmanager
   def phase(*args,**kwargs):
    if reason!='no_useful_source_evidence':raise ValueError(reason)
    yield
   with mock.patch.object(m,'source_phase',side_effect=phase),mock.patch.object(m,'prepare_job',side_effect=ValueError(reason)):
    with self.assertRaises(ValueError):m.work(self.runid)
   state=json.loads((job/'progress.json').read_bytes());self.assertEqual(state['state'],'blocked')
   self.assertEqual(state['reason'],reason if reason!='secret-prompt-sentinel' else 'phase_or_planning_error')
   self.assertNotIn('secret-prompt-sentinel',json.dumps(state));self.assertEqual(checkpoint.read_bytes(),journal)
 def test_pending_jar_transaction_fails_closed(self):
  path=self.root/'jar-progress.json';path.write_text(json.dumps({'pending_transaction':True}))
  with mock.patch.object(m.coordinator,'PROGRESS',path):
   with self.assertRaisesRegex(ValueError,'jar_pending_reconciliation'):m.jar_safe()
   path.write_text(json.dumps({'pending_transaction':False}));self.assertTrue(m.jar_safe())
 def test_actual_venv_shim_can_die_before_its_interpreter(self):
  script=self.root/'venv_shim_fixture.py';pidfile=self.root/'shim-child.json';survived=self.root/'shim-survived'
  script.write_text('import json,os,sys,time\nfrom pathlib import Path\nPath(sys.argv[1]).write_text(json.dumps({"pid":os.getpid(),"ppid":os.getppid()}))\ntime.sleep(2)\nPath(sys.argv[2]).write_text("survived")\n')
  proc=subprocess.Popen([sys.executable,str(script),str(pidfile),str(survived)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  try:
   deadline=time.monotonic()+6
   while not pidfile.exists() and time.monotonic()<deadline:time.sleep(.03)
   self.assertTrue(pidfile.exists());identity=json.loads(pidfile.read_bytes());self.assertNotEqual(identity['pid'],proc.pid);self.assertEqual(identity['ppid'],proc.pid)
   proc.kill();proc.wait(timeout=5)
   deadline=time.monotonic()+5
   while not survived.exists() and time.monotonic()<deadline:time.sleep(.03)
   print('actual_venv_child_survived_killed_shim='+str(survived.exists()).lower())
  finally:
   if proc.poll() is None:proc.kill();proc.wait(timeout=5)
 def test_direct_worker_pid_parent_and_project_venv_dependencies(self):
  output=self.root/'direct.json';script=self.root/'direct.py'
  script.write_text('import json,os,sys,numpy\nfrom pathlib import Path\nPath('+repr(str(output))+').write_text(json.dumps({"pid":os.getpid(),"ppid":os.getppid(),"prefix":sys.prefix,"numpy":numpy.__file__,"site_paths":[x for x in sys.path if "site-packages" in x.lower()]}))\n')
  with mock.patch.object(m,'CHILD',script):args=m.worker_command(self.tasks[0],self.runid)
  self.assertEqual(Path(args[0]).resolve(),Path(sys._base_executable).resolve());self.assertNotEqual(Path(args[0]).resolve(),Path(sys.executable).resolve())
  proc=subprocess.Popen(args,env=m.worker_environment(),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  try:self.assertEqual(proc.wait(timeout=15),0)
  finally:
   if proc.poll() is None:proc.kill();proc.wait(timeout=5)
  data=json.loads(output.read_bytes());self.assertEqual(data['pid'],proc.pid);self.assertEqual(data['ppid'],os.getpid());self.assertEqual(Path(data['prefix']).resolve(),Path(sys.prefix).resolve());self.assertTrue(Path(data['numpy']).resolve().is_relative_to(Path(sys.prefix).resolve()));self.assertTrue(all(Path(path).resolve().is_relative_to(Path(sys.prefix).resolve()) for path in data['site_paths']))
 def test_job_path_validation_and_live_mode_fail_closed(self):
  with self.assertRaises(ValueError):m.work('../invalid')
  with mock.patch.object(m,'LIVE_ENABLED',False):
   with self.assertRaisesRegex(RuntimeError,'disabled_pending_independent_review'):m.work(self.runid)
 def test_eight_nvidia_and_two_source_processes_share_gate_without_flooding(self):
  script=self.root/'admission_worker.py'
  script.write_text("""import contextlib,importlib.util,json,sys,time
from pathlib import Path
root=Path(sys.argv[1]);name=sys.argv[2];mode=sys.argv[3];bridge_path=Path(sys.argv[4]);child_path=Path(sys.argv[5]);sys.path.insert(0,str(bridge_path.parent))
spec=importlib.util.spec_from_file_location('nvidia_mcp',bridge_path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge);sys.modules['nvidia_mcp']=bridge;bridge.STATE=root/'limiter'
spec=importlib.util.spec_from_file_location('child',child_path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.ROOT=root;m.WORK=root/'work'
gate=m.builder.state_gate;gate.PATH=root/'shared-state.lock';requested=time.monotonic();admission_start=None;admission_end=None
with (m.source_admission() if mode=='nvidia' else contextlib.nullcontext()):
 if mode=='nvidia':admission_start=time.monotonic()
 with gate.hold(wait=20):
  entered=time.monotonic();time.sleep(.15);exited=time.monotonic()
 if mode=='nvidia':admission_end=time.monotonic()
(root/(name+'.json')).write_text(json.dumps({'mode':mode,'requested':requested,'entered':entered,'exited':exited,'admission_start':admission_start,'admission_end':admission_end}))
""")
  procs=[];deadline=time.monotonic()+25
  try:
   for i in range(10):
    mode='source' if i<2 else 'nvidia'
    procs.append(subprocess.Popen([sys.executable,str(script),str(self.root),str(i),mode,str(bridge_path),str(directory/'nvidia_source_bound_child.py')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW))
   for proc in procs:self.assertEqual(proc.wait(timeout=max(.1,deadline-time.monotonic())),0)
  finally:
   for proc in procs:
    if proc.poll() is None:proc.kill();proc.wait(timeout=5)
  rows=[json.loads((self.root/(str(i)+'.json')).read_bytes()) for i in range(10)]
  self.assertTrue(all(x['entered']-x['requested']<8 for x in rows if x['mode']=='source'))
  admissions=sorted((x['admission_start'],x['admission_end']) for x in rows if x['mode']=='nvidia')
  self.assertEqual(len(admissions),8)
  self.assertTrue(all(previous[1]<=following[0] for previous,following in zip(admissions,admissions[1:])))
 def test_checkpoint_retry_is_bounded_to_windows_sharing_errors(self):
  denied=PermissionError('synthetic');denied.winerror=32
  with mock.patch.object(m.coordinator,'atomic',side_effect=[denied,None]) as atomic,mock.patch.object(m.time,'sleep'):
   m.atomic(self.root/'progress.json',{});self.assertEqual(atomic.call_count,2)
  with mock.patch.object(m.coordinator,'atomic',side_effect=denied) as atomic,mock.patch.object(m.time,'sleep'):
   with self.assertRaises(PermissionError):m.atomic(self.root/'progress.json',{})
   self.assertEqual(atomic.call_count,7)
 def test_plan_uses_bounded_four_record_gates(self):
  cache=self.root/'cache';state=cache/'state';state.mkdir(parents=True)
  snapshot={'statuses':{},'project_candidates':{},'held_keys':[]}
  for i in range(1,10):
   rid='manifest:%06d'%i;snapshot['statuses'][rid]='allowed';snapshot['project_candidates'][rid]=['modrinth:abcd1234']
   (state/('manifest-%06d--AbCd1234--Vrsn1234.json'%i)).write_text(json.dumps({'stages':{'project':{'receipt_sha256':'a'*64}}}))
  gates=[]
  @contextlib.contextmanager
  def hold(**kwargs):gates.append(1);yield
  reports=[]
  with mock.patch.object(child.builder.capture,'CACHE',cache),mock.patch.object(m.state_gate,'hold',side_effect=hold),mock.patch.object(m.rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext(snapshot)),mock.patch.object(m.rights,'check_unchanged'),mock.patch.object(child,'_load_guarded',return_value={'has_useful_text':True}):
   tasks,_=m.build_plan(report=reports.append)
  self.assertEqual(len(tasks),9);self.assertEqual(len(gates),3);self.assertEqual([x['checked'] for x in reports],[0,4,8,9]);self.assertNotIn('record_id',json.dumps(reports))
 def test_plan_never_reads_held_state_and_omits_weak_sources(self):
  cache=self.root/'cache';state=cache/'state';state.mkdir(parents=True)
  allowed=state/'manifest-000001--AbCd1234--Vrsn1234.json';held=state/'manifest-000002--AbCd1234--Vrsn1234.json'
  weak=state/'manifest-000003--AbCd1234--Vrsn1234.json'
  for path in (allowed,held,weak):path.write_text(json.dumps({'stages':{'project':{'receipt_sha256':'a'*64}}}))
  snapshot={'statuses':{'manifest:000001':'allowed','manifest:000002':'held','manifest:000003':'allowed'},'project_candidates':{'manifest:%06d'%i:['modrinth:abcd1234'] for i in range(1,4)},'held_keys':[]}
  original=child.builder.read
  def read(path,*args):
   if Path(path)==held:self.fail('held state opened')
   return original(path,*args)
  with mock.patch.object(child.builder.capture,'CACHE',cache),mock.patch.object(m.state_gate,'hold',side_effect=lambda **kw:contextlib.nullcontext()),mock.patch.object(m.rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext(snapshot)),mock.patch.object(m.rights,'check_unchanged'),mock.patch.object(child.builder,'read',side_effect=read),mock.patch.object(child,'_load_guarded',side_effect=lambda rid,*a:{'has_useful_text':not rid.endswith('000003')}):
   tasks,counts=m.build_plan()
  self.assertEqual(tasks,[{'record_id':'manifest:000001','receipt_sha256':'a'*64}]);self.assertEqual(counts,{'eligible':1,'deferred':2})

if __name__=='__main__':unittest.main()




