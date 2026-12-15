import importlib.util, io, json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_PROJECT_ROOT',str(Path(__file__).resolve().parents[2])))
MODULE=ROOT/os.environ.get('EOG_TEST_TOOLS','tools/agent')/os.environ.get('EOG_TEST_SUPERVISOR','modrinth_capture_supervisor.py')
spec=importlib.util.spec_from_file_location('modrinth_capture_supervisor',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Child:
 def __init__(self,code,status='circuit_breaker',errors=''):
  self.returncode=code;self.stdout=io.BytesIO(status.encode('ascii')+b'\n' if status else b'');self.stderr=io.BytesIO(errors.encode('ascii'))
 def poll(self):return self.returncode

class Tests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name)
  patches={'STATE':self.base,'JOURNAL':self.base/'supervisor-state.json','LOCK':self.base/'supervisor.lock',
           'STOP':self.base/'stop.requested','PROGRESS':self.base/'progress.json','QUEUE':self.base/'queue.json','WORKER_LOCK':self.base/'worker.lock'}
  for name,value in patches.items():p=mock.patch.object(m,name,value);p.start();self.addCleanup(p.stop)
  p=mock.patch.object(m.nvidia_mcp,'STATE',self.base/'lock-state');p.start();self.addCleanup(p.stop)
  m.queue.atomic(m.QUEUE,{'schema':'eog-modrinth-source-queue/v1','items':[]});self.clock=0;self.calls=[]
 def now(self):return self.clock
 def sleep(self,amount):self.clock+=amount
 def worker(self,statuses):
  def start():
   n=len(self.calls);self.calls.append(n);status,code=statuses[min(n,len(statuses)-1)]
   m.queue.atomic(m.PROGRESS,{'status':status,'fixture_sequence':n})
   return Child(code,status)
  return start
 def state(self):return json.loads(m.JOURNAL.read_text())
 def test_three_bounded_restarts_and_completion_without_reset(self):
  start=self.worker([('circuit_breaker',2)]*3+[('queue_exhausted',0)])
  self.assertEqual(m.supervise(start,self.now,self.sleep),'completed');self.assertEqual(len(self.calls),4)
  self.assertEqual(self.clock,210);self.assertEqual(self.state()['launches'],4)
  self.assertEqual(m.supervise(start,self.now,self.sleep),'completed');self.assertEqual(len(self.calls),4)
 def test_sustained_circuit_exhausts_persisted_budget(self):
  start=self.worker([('circuit_breaker',2)])
  self.assertEqual(m.supervise(start,self.now,self.sleep),'exhausted');self.assertEqual(len(self.calls),4)
  self.assertEqual(m.supervise(start,self.now,self.sleep),'exhausted');self.assertEqual(len(self.calls),4)
 def test_stop_during_cooldown_and_resume_preserve_budget_and_deadline(self):
  start=self.worker([('circuit_breaker',2),('queue_exhausted',0)])
  def stopping_sleep(amount):self.clock+=amount;m.queue.atomic(m.STOP,{'stop':True})
  self.assertEqual(m.supervise(start,self.now,stopping_sleep),'stopped');self.assertEqual(len(self.calls),1)
  state=self.state();self.assertEqual(state['launches'],1);self.assertEqual(state['not_before_epoch'],30)
  m.STOP.unlink();self.assertEqual(m.supervise(start,self.now,self.sleep),'completed')
  self.assertEqual(len(self.calls),2);self.assertGreaterEqual(self.clock,30)
 def test_stop_racing_circuit_checkpoint_does_not_bypass_cooldown(self):
  def first():
   self.calls.append(1);m.queue.atomic(m.PROGRESS,{'status':'circuit_breaker','fixture_sequence':0});m.queue.atomic(m.STOP,{'stop':True})
   return Child(2,'circuit_breaker')
  self.assertEqual(m.supervise(first,self.now,self.sleep),'stopped');self.assertEqual(self.state()['not_before_epoch'],30)
  m.STOP.unlink()
  def second():self.calls.append(1);m.queue.atomic(m.PROGRESS,{'status':'queue_exhausted','fixture_sequence':1});return Child(0,'queue_exhausted')
  self.assertEqual(m.supervise(second,self.now,self.sleep),'completed');self.assertGreaterEqual(self.clock,30)
 def test_stale_progress_and_exit_mismatch_never_restart(self):
  m.queue.atomic(m.PROGRESS,{'status':'circuit_breaker','fixture_sequence':0})
  def stale():self.calls.append(1);return Child(2)
  self.assertEqual(m.supervise(stale,self.now,self.sleep),'child_exit_without_fresh_checkpoint')
  self.assertEqual(m.supervise(stale,self.now,self.sleep),'error');self.assertEqual(len(self.calls),1)
 def test_crash_after_durable_claim_never_launches_another_child(self):
  def crash():self.calls.append(1);raise RuntimeError('simulated crash')
  with self.assertRaises(RuntimeError):m.supervise(crash,self.now,self.sleep)
  self.assertEqual(self.state()['pending']['sequence'],1)
  self.assertEqual(m.supervise(lambda:self.fail('duplicate child'),self.now,self.sleep),'interrupted_unverified_child')
  self.assertEqual(self.state()['launches'],1)
 def test_stop_racing_launch_claim_prevents_child(self):
  original=m.write
  def write(state):
   original(state)
   if state['status']=='running':m.queue.atomic(m.STOP,{'stop':True})
  with mock.patch.object(m,'write',side_effect=write):self.assertEqual(m.supervise(lambda:self.fail('stop lost'),self.now,self.sleep),'stopped')
  self.assertEqual(self.state()['launches'],1);self.assertIsNone(self.state()['pending'])
 def test_queue_change_never_resets_budget(self):
  state=m.load_or_init(m.queue_digest());state['launches']=3;m.write(state)
  m.queue.atomic(m.QUEUE,{'schema':'eog-modrinth-source-queue/v1','items':[],'changed':True})
  with self.assertRaisesRegex(ValueError,'supervisor_queue_changed'):m.supervise(lambda:self.fail('queue changed'),self.now,self.sleep)
  self.assertEqual(self.state()['launches'],3)
 def test_completion_checkpoint_and_exit_code_must_agree(self):
  start=self.worker([('queue_exhausted',2)])
  self.assertEqual(m.supervise(start,self.now,self.sleep),'child_exit_mismatch');self.assertEqual(len(self.calls),1)
 def test_unrelated_worker_checkpoint_cannot_authenticate_this_child(self):
  def start():
   self.calls.append(1);m.queue.atomic(m.PROGRESS,{'status':'circuit_breaker','fixture_sequence':1})
   return Child(2,'queue_exhausted')
  self.assertEqual(m.supervise(start,self.now,self.sleep),'child_exit_without_fresh_checkpoint')
  self.assertEqual(len(self.calls),1)
 def test_launch_uses_work_and_never_clears_stop(self):
  with mock.patch.object(m.subprocess,'Popen') as popen:
   m.launch();args=popen.call_args.args[0]
  self.assertEqual(args[-1],'--work');self.assertNotIn('--resume',args)
 def test_supervisor_singleton_uses_distinct_lock(self):
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=TimeoutError),mock.patch.object(m,'supervise',side_effect=AssertionError('duplicate')):
   with mock.patch.object(m.sys,'argv',['supervisor','--work']):self.assertEqual(m.main(),2)
 def test_worker_lock_race_refunds_only_proven_unstarted_launch(self):
  def start():
   self.calls.append(1)
   if len(self.calls)==1:return Child(2,'','Queue deferred: Timed out waiting for a NVIDIA request slot.\n')
   m.queue.atomic(m.PROGRESS,{'status':'queue_exhausted','fixture_sequence':2});return Child(0,'queue_exhausted')
  def adopted(state,now,sleep):state['status']='cooldown';state['not_before_epoch']=now();m.write(state);return 'cooldown'
  with mock.patch.object(m,'wait_external',side_effect=adopted):self.assertEqual(m.supervise(start,self.now,self.sleep),'completed')
  self.assertEqual(len(self.calls),2);self.assertEqual(self.state()['launches'],1)
 def test_ambiguous_child_error_is_never_refunded(self):
  def start():self.calls.append(1);return Child(2,'','unrelated failure')
  self.assertEqual(m.supervise(start,self.now,self.sleep),'child_exit_without_fresh_checkpoint')
  self.assertEqual(self.state()['launches'],1)
 def test_stopped_external_wait_is_adopted_after_resume_without_new_child(self):
  m.queue.atomic(m.PROGRESS,{'status':'running','fixture_sequence':0})
  state=m.load_or_init(m.queue_digest());state.update(status='stopped',external_pending=True,external_before_sha256=m.fingerprint(m.PROGRESS,65536));m.write(state)
  m.queue.atomic(m.PROGRESS,{'status':'queue_exhausted','fixture_sequence':1})
  self.assertEqual(m.supervise(lambda:self.fail('unneeded new child'),self.now,self.sleep),'completed')
  self.assertEqual(self.state()['launches'],0)
 def test_stale_external_terminal_is_not_adopted(self):
  m.queue.atomic(m.PROGRESS,{'status':'queue_exhausted','fixture_sequence':0})
  state=m.load_or_init(m.queue_digest());state.update(status='waiting_external',external_pending=True,external_before_sha256=m.fingerprint(m.PROGRESS,65536));m.write(state)
  self.assertEqual(m.supervise(lambda:self.fail('stale checkpoint launched'),self.now,self.sleep),'external_checkpoint_unverified')
  self.assertEqual(self.state()['launches'],0)
 def test_stop_while_external_lock_active_preserves_pending_adoption(self):
  def stopping_sleep(amount):self.clock+=amount;m.queue.atomic(m.STOP,{'stop':True})
  with mock.patch.object(m,'worker_busy',return_value=True),mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=TimeoutError):
   self.assertEqual(m.supervise(lambda:self.fail('external worker active'),self.now,stopping_sleep),'stopped')
  self.assertTrue(self.state()['external_pending']);self.assertEqual(self.state()['launches'],0)
 @unittest.skipUnless(os.name=='nt','Windows worker lock')
 def test_adopts_real_active_worker_only_after_terminal_checkpoint(self):
  ready=self.base/'ready';m.queue.atomic(m.PROGRESS,{'status':'running','fixture_sequence':0})
  code=("import pathlib,sys,time;sys.path.insert(0,sys.argv[1]);import nvidia_mcp,modrinth_capture_queue as q;"
        "exec(\"with nvidia_mcp.file_lock(pathlib.Path(sys.argv[2]),wait=5):\\n pathlib.Path(sys.argv[3]).write_text('ready')\\n time.sleep(1)\\n q.atomic(pathlib.Path(sys.argv[4]),{'status':'queue_exhausted','fixture_sequence':1})\")")
  proc=subprocess.Popen([sys.executable,'-c',code,str(ROOT/'tools/agent'),str(m.WORKER_LOCK),str(ready),str(m.PROGRESS)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  try:
   deadline=time.monotonic()+8
   while not ready.exists() and proc.poll() is None and time.monotonic()<deadline:time.sleep(.03)
   self.assertTrue(ready.exists())
   self.assertEqual(m.supervise(lambda:self.fail('launched duplicate')),'completed');self.assertEqual(self.state()['launches'],0)
   self.assertEqual(self.state()['last_checkpoint']['source'],'external_worker_lock')
  finally:
   if proc.poll() is None:proc.terminate()
   proc.wait(timeout=5)
 def test_noisy_child_is_killed_before_pipe_can_deadlock(self):
  script=self.base/'noisy.py';script.write_text('import sys,time\nsys.stdout.write("x"*200000)\nsys.stdout.flush()\ntime.sleep(30)\n',encoding='utf8')
  proc=subprocess.Popen([sys.executable,str(script)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,stdin=subprocess.DEVNULL)
  try:
   with self.assertRaisesRegex(ValueError,'child_output_limit'):m.collect_child(proc)
   self.assertIsNotNone(proc.poll())
  finally:
   if proc.poll() is None:proc.kill()
   proc.wait(timeout=5)

if __name__=='__main__':unittest.main()
