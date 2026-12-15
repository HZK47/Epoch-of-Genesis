import contextlib,importlib.util,json,os,subprocess,sys,tempfile,time,types,unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_PROJECT_ROOT',str(Path(__file__).resolve().parents[2])))
MODULE=ROOT/os.environ.get('EOG_TEST_TOOLS','tools/agent')/'github_readme_phase.py'
spec=importlib.util.spec_from_file_location('github_readme_phase',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
REAL_FILE_LOCK=m.nvidia_mcp.file_lock
REAL_QUEUE_BINDING=m.watcher.queue_binding

class Tests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name)
  self.source=self.base/'source';self.candidate=self.base/'candidate';self.state=self.base/'triage';self.jar=self.base/'jar'
  for p in (self.source,self.candidate,self.state,self.jar):p.mkdir()
  paths={'ROOT':self.base,'STATE':self.state,'PHASE_LOCK':self.state/'phase.lock','TRIAGE_LOCK':self.state/'worker.lock',
   'STOP':self.state/'stop.requested','PROGRESS':self.state/'phase-progress.json','SOURCE':self.source,'WATCHER':self.candidate,
   'SOURCE_SUPERVISOR_LOCK':self.source/'supervisor.lock','SOURCE_LOCK':self.source/'worker.lock','WATCHER_LOCK':self.candidate/'worker.lock',
   'JAR_COORD_LOCK':self.jar/'coordinator.lock','SCHEDULER_LOCK':self.base/'scheduler.lock','NVIDIA_GLOBAL_LOCK':self.base/'jobs'/'global-scheduler.lock',
   'NVIDIA_SCHEDULER':self.base/'tools'/'nvidia_source_bound_scheduler.py'}
  for name,value in paths.items():p=mock.patch.object(m,name,value);p.start();self.addCleanup(p.stop)
  for obj,name,value in [(m.jar,'PROGRESS',self.jar/'progress.json'),(m.nvidia_mcp,'STATE',self.base/'private')]:
   p=mock.patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
  self.binding={'schema':'fixture','queue_sha256':'a'*64};self.queue={'schema':'eog-modrinth-source-queue/v1','items':[]}
  m.producer.atomic(self.source/'queue.json',self.queue);m.producer.atomic(self.source/'progress.json',{'status':'queue_exhausted'})
  m.producer.atomic(self.candidate/'binding.json',self.binding);m.producer.atomic(self.candidate/'progress.json',{'status':'capture_exited_final_scan_complete'})
  src=(self.source/'progress.json').stat().st_mtime_ns;os.utime(self.candidate/'progress.json',ns=(src+1000000000,src+1000000000))
  p=mock.patch.object(m.watcher,'queue_binding',return_value=self.binding);p.start();self.addCleanup(p.stop)
  self.held=[]
  @contextlib.contextmanager
  def lock(path,wait=0):
   self.held.append(path)
   try:yield
   finally:self.held.remove(path)
  p=mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock);p.start();self.addCleanup(p.stop)
 def test_completed_source_runs_triage_with_all_phase_locks_and_stopped_jar(self):
  m.producer.atomic(m.jar.PROGRESS,{'state':'stopped','pending_transaction':False})
  def work():
   self.assertEqual(self.held,[m.SOURCE_SUPERVISOR_LOCK,m.WATCHER_LOCK,m.SOURCE_LOCK,m.JAR_COORD_LOCK,m.SCHEDULER_LOCK,m.NVIDIA_GLOBAL_LOCK]);return 'queue_exhausted'
  with mock.patch.object(m.triage,'work',side_effect=work):self.assertEqual(m.run(),'finished')
  self.assertFalse(self.held);self.assertEqual(m.read(m.PROGRESS)['status'],'finished')
 def test_waits_for_source_and_stop_is_respected(self):
  m.producer.atomic(self.source/'progress.json',{'status':'running'})
  def sleep(_):m.producer.atomic(m.STOP,{'stop':True})
  with mock.patch.object(m.triage,'work',side_effect=AssertionError('started while source running')):self.assertEqual(m.run(sleep),'stopped')
  self.assertFalse(self.held)
 def test_malformed_or_unknown_existing_progress_fails_visibly(self):
  path=self.source/'progress.json'
  for payload in ('{bad json','[]','{"status":"invented"}'):
   path.write_text(payload)
   with self.assertRaisesRegex(ValueError,'invalid_phase_checkpoint'):m.preliminary_complete()
  path.unlink();self.assertFalse(m.preliminary_complete())
 def test_changed_binding_or_stale_candidate_checkpoint_rejected(self):
  m.producer.atomic(self.candidate/'binding.json',{'schema':'other'})
  with self.assertRaisesRegex(ValueError,'source_queue_binding_changed'):m.source_complete()
  m.producer.atomic(self.candidate/'binding.json',self.binding);src=(self.source/'progress.json').stat().st_mtime_ns
  os.utime(self.candidate/'progress.json',ns=(src,src))
  with self.assertRaisesRegex(ValueError,'candidate_checkpoint_stale'):m.source_complete()
 def test_real_queue_binding_detects_changed_queue_bytes(self):
  with mock.patch.object(m.watcher,'CAPTURE_STATE',self.source),mock.patch.object(m.watcher,'queue_binding',side_effect=REAL_QUEUE_BINDING):
   binding=REAL_QUEUE_BINDING(self.queue);m.producer.atomic(self.candidate/'binding.json',binding)
   self.assertTrue(m.source_complete())
   changed=dict(self.queue,created_at='different');m.producer.atomic(self.source/'queue.json',changed)
   with self.assertRaisesRegex(ValueError,'source_queue_binding_changed'):m.source_complete()
 def test_old_exhausted_checkpoint_cannot_bind_a_new_queue(self):
  queue=self.source/'queue.json';source=self.source/'progress.json';candidate=self.candidate/'progress.json'
  source_time=source.stat().st_mtime_ns
  os.utime(queue,ns=(source_time+1000000000,source_time+1000000000))
  os.utime(candidate,ns=(source_time+2000000000,source_time+2000000000))
  with mock.patch.object(m.watcher,'CAPTURE_STATE',self.source),mock.patch.object(m.watcher,'queue_binding',side_effect=REAL_QUEUE_BINDING):
   binding=REAL_QUEUE_BINDING(self.queue);m.producer.atomic(self.candidate/'binding.json',binding)
   with self.assertRaisesRegex(ValueError,'source_checkpoint_stale'):m.source_complete()
 @unittest.skipUnless(os.name=='nt','Windows lock implementation')
 def test_fresh_global_lock_parents_are_created_inside_project(self):
  missing=self.base/'fresh'/'nvidia-source-bound'/'jobs'/'global-scheduler.lock'
  with mock.patch.object(m,'NVIDIA_GLOBAL_LOCK',missing),mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=REAL_FILE_LOCK):
   with m.phase_locks():self.assertTrue(missing.is_file())
 def test_absent_nvidia_install_without_jobs_is_safe_but_jobs_fail_closed(self):
  with m.phase_locks():self.assertFalse(m.nvidia_orphan_exists())
  (m.NVIDIA_GLOBAL_LOCK.parent/('a'*32)).mkdir()
  with m.phase_locks():
   with self.assertRaisesRegex(ValueError,'nvidia_orphan_proof_unavailable'):m.nvidia_orphan_exists()
 def test_nvidia_orphan_proof_runs_under_global_lock_and_blocks_triage(self):
  (m.NVIDIA_GLOBAL_LOCK.parent/('a'*32)).mkdir(parents=True);m.NVIDIA_SCHEDULER.parent.mkdir();m.NVIDIA_SCHEDULER.write_text('# fixture')
  calls=[]
  def proof():calls.append(1);self.assertEqual(self.held[-1],m.NVIDIA_GLOBAL_LOCK);return True
  module=types.SimpleNamespace(__file__=str(m.NVIDIA_SCHEDULER),STATE=m.NVIDIA_GLOBAL_LOCK.parent,STATIC_AUDIT_LEASE_CHECK='eog-static-audit-child/v1',global_orphan_exists=proof)
  def sleep(_):self.assertFalse(self.held);m.producer.atomic(m.STOP,{'stop':True})
  with mock.patch.object(m.importlib,'import_module',return_value=module),mock.patch.object(m.triage,'work',side_effect=AssertionError('live orphan')):
   self.assertEqual(m.run(sleep),'stopped')
  self.assertEqual(calls,[1])
 def test_invalid_or_unknown_nvidia_orphan_proof_fails_closed(self):
  (m.NVIDIA_GLOBAL_LOCK.parent/('a'*32)).mkdir(parents=True);m.NVIDIA_SCHEDULER.parent.mkdir();m.NVIDIA_SCHEDULER.write_text('# fixture')
  module=types.SimpleNamespace(__file__=str(m.NVIDIA_SCHEDULER),STATE=m.NVIDIA_GLOBAL_LOCK.parent,STATIC_AUDIT_LEASE_CHECK='eog-static-audit-child/v1',global_orphan_exists=lambda:None)
  with mock.patch.object(m.importlib,'import_module',return_value=module),m.phase_locks():
   with self.assertRaisesRegex(ValueError,'nvidia_orphan_proof_unavailable'):m.nvidia_orphan_exists()
 @unittest.skipUnless(os.name=='nt','Windows process identity')
 def test_real_nvidia_proof_detects_live_then_exited_child(self):
  path=Path(os.environ.get('EOG_TEST_NVIDIA_SCHEDULER',str(ROOT/'tools/agent/nvidia_source_bound_scheduler.py')))
  if not path.is_file():self.skipTest('NVIDIA scheduler not installed or staged')
  sys.path.insert(0,str(path.parent));self.addCleanup(lambda:sys.path.remove(str(path.parent)))
  spec=importlib.util.spec_from_file_location('fixture_nvidia_scheduler',path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
  jobs=m.NVIDIA_GLOBAL_LOCK.parent;job=jobs/('a'*32);job.mkdir(parents=True)
  proc=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  try:
   pid,created=module.process_identity(proc)
   checkpoint={'schema':'eog-nvidia-job-checkpoint/v1','run_id':'a'*32,'records':{'manifest:000004':{'status':'started','pid':pid,'process_created':created}}}
   (job/'checkpoint.json').write_text(json.dumps(checkpoint))
   with mock.patch.object(m,'NVIDIA_SCHEDULER',path),mock.patch.object(module,'ROOT',self.base),mock.patch.object(module,'STATE',jobs),mock.patch.object(m.importlib,'import_module',return_value=module),m.phase_locks():
    self.assertTrue(m.nvidia_orphan_exists())
    proc.terminate();proc.wait(timeout=5)
    self.assertFalse(m.nvidia_orphan_exists())
  finally:
   if proc.poll() is None:proc.terminate()
   proc.wait(timeout=5)
 def test_pending_jar_transaction_is_explicit_blocker_not_wait(self):
  m.producer.atomic(m.jar.PROGRESS,{'state':'stopped','pending_transaction':True})
  with mock.patch.object(m.triage,'work',side_effect=AssertionError('pending transaction')):
   with self.assertRaisesRegex(ValueError,'jar_pending_reconciliation'):m.run()
  self.assertFalse(self.held)
 def test_lock_failure_releases_partial_locks_before_waiting(self):
  @contextlib.contextmanager
  def lock(path,wait=0):
   if path==m.SOURCE_LOCK:raise TimeoutError()
   self.held.append(path)
   try:yield
   finally:self.held.remove(path)
  def sleep(_):self.assertFalse(self.held);m.producer.atomic(m.STOP,{'stop':True})
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock):self.assertEqual(m.run(sleep),'stopped')
 def test_source_change_between_precheck_and_lock_is_rechecked(self):
  @contextlib.contextmanager
  def lock(path,wait=0):
   self.held.append(path)
   if path==m.SOURCE_SUPERVISOR_LOCK:m.producer.atomic(self.source/'progress.json',{'status':'running'})
   try:yield
   finally:self.held.remove(path)
  def sleep(_):self.assertFalse(self.held);m.producer.atomic(m.STOP,{'stop':True})
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m.triage,'work',side_effect=AssertionError('stale precheck')):
   self.assertEqual(m.run(sleep),'stopped')
 def test_resume_requires_both_singletons_and_preserves_results(self):
  saved=self.state/'old.json';saved.write_text('keep');m.producer.atomic(m.STOP,{'stop':True})
  def run():self.assertIn(m.PHASE_LOCK,self.held);self.assertIn(m.TRIAGE_LOCK,self.held);self.assertFalse(m.STOP.exists());return 'finished'
  with mock.patch.object(m,'run',side_effect=run),mock.patch.object(sys,'argv',['phase','--resume']):self.assertEqual(m.main(),0)
  self.assertEqual(saved.read_text(),'keep')
 def test_failed_second_singleton_never_clears_stop(self):
  m.producer.atomic(m.STOP,{'stop':True})
  @contextlib.contextmanager
  def lock(path,wait=0):
   if path==m.TRIAGE_LOCK:raise TimeoutError()
   yield
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(sys,'argv',['phase','--resume']):self.assertEqual(m.main(),2)
  self.assertTrue(m.STOP.exists())
 @unittest.skipUnless(os.name=='nt','Windows source lock')
 def test_real_active_source_lock_prevents_triage(self):
  ready=self.base/'ready';code=("import pathlib,sys,time;sys.path.insert(0,sys.argv[1]);import nvidia_mcp;"
    "exec(\"with nvidia_mcp.file_lock(pathlib.Path(sys.argv[2]),wait=3):\\n pathlib.Path(sys.argv[3]).write_text('ready')\\n time.sleep(2)\")")
  proc=subprocess.Popen([sys.executable,'-c',code,str(ROOT/'tools/agent'),str(m.SOURCE_LOCK),str(ready)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  try:
   end=time.monotonic()+5
   while not ready.exists() and proc.poll() is None and time.monotonic()<end:time.sleep(.03)
   self.assertTrue(ready.exists())
   def sleep(_):m.producer.atomic(m.STOP,{'stop':True})
   with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=REAL_FILE_LOCK),mock.patch.object(m.triage,'work',side_effect=AssertionError('overlap')):
    self.assertEqual(m.run(sleep),'stopped')
  finally:proc.wait(timeout=5)

if __name__=='__main__':unittest.main()
