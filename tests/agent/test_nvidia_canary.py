import contextlib, importlib.util, json, os, pathlib, subprocess, sys, tempfile, unittest
from unittest import mock
ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
DIR=pathlib.Path(os.environ.get('EOG_TEST_NVIDIA_DIR',str(ROOT/'tools/agent')))
sys.path.insert(0,str(DIR))
sys.path.insert(1,str(ROOT/'tools/agent'))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);sys.modules[name]=mod;return mod
bridge=load('nvidia_mcp',DIR/'nvidia_mcp.py');child=load('nvidia_source_bound_child',DIR/'nvidia_source_bound_child.py');scheduler=load('nvidia_canary_scheduler',DIR/'nvidia_source_bound_scheduler.py')

class CanaryTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.root=pathlib.Path(self.temp.name)
  self.work=self.root/'work';self.runid='d'*32;self.rid='manifest:000001';self.receipt='a'*64
  self.item={'record_id':self.rid,'receipt_sha256':self.receipt}
  self.stack=contextlib.ExitStack();self.addCleanup(self.stack.close)
  for obj,name,value in ((bridge.meter,'ROOT',self.root),(bridge.meter,'STATE',self.root/'meter'),(scheduler,'ROOT',self.root),(scheduler,'STATE',self.work/'jobs'),(child,'WORK',self.work),(scheduler.coordinator,'COORD',self.root/'jar'),(scheduler.coordinator,'SCHEDULER_LOCK',self.root/'legacy.lock')):
   self.stack.enter_context(mock.patch.object(obj,name,value))
 def test_canary_phase_never_takes_source_or_candidate_locks(self):
  acquired=[]
  @contextlib.contextmanager
  def lock(path,wait=0):
   self.assertEqual(wait,0);acquired.append(path);yield
  with mock.patch.object(bridge,'file_lock',side_effect=lock),mock.patch.object(scheduler,'jar_safe'),mock.patch.object(scheduler,'source_complete',side_effect=AssertionError('source completion consulted')):
   with scheduler.canary_phase(self.root/'stop',self.root/'status'):
    self.assertEqual(acquired,[self.root/'jar/coordinator.lock',self.root/'legacy.lock',self.work/'jobs/global-scheduler.lock'])
 def test_mode_bound_lease_cannot_weaken_normal_phase(self):
  token='b'*64;tokenhash=child.sha(token.encode('ascii'));path=self.work/'jobs'/self.runid/'leases'/(tokenhash+'.json');path.parent.mkdir(parents=True)
  lease={'schema':'eog-nvidia-worker-lease/v1','run_id':self.runid,'record_id':self.rid,'receipt_sha256':self.receipt,'token_sha256':tokenhash,'parent_pid':1,'parent_created':2}
  seen=[]
  @contextlib.contextmanager
  def locked(path,wait=0):
   seen.append(path);raise TimeoutError();yield
  with mock.patch.object(child,'parent_process_live',return_value=True),mock.patch.object(bridge,'file_lock',side_effect=locked),mock.patch.object(child.coordinator,'require_project_path'):
   path.write_bytes(child.canonical(dict(lease,phase_mode='concurrent_canary_v1')))
   self.assertTrue(child.verify_worker_lease(token,self.runid,self.rid,self.receipt));self.assertEqual(seen,list(child.phase_lock_paths()[3:]));seen.clear()
   path.write_bytes(child.canonical(lease));self.assertTrue(child.verify_worker_lease(token,self.runid,self.rid,self.receipt));self.assertEqual(seen,list(child.phase_lock_paths()));seen.clear()
   path.write_bytes(child.canonical(dict(lease,phase_mode='unknown')))
   with self.assertRaises(child.SourceAbort):child.verify_worker_lease(token,self.runid,self.rid,self.receipt)
 def test_gate_busy_before_reservation_no_budget_and_post_reservation_not_misclassified(self):
  initial={'record_id':self.rid,'receipt_sha256':self.receipt,'prompt':'untrusted fixture'};calls=[]
  def fake_query(task,keys,*,attempt_guard,attempt_reserve):
   try:attempt_guard('before_reservation',0)
   except TimeoutError:raise bridge.GuardedAttemptAbort() from None
  with mock.patch.object(child,'verify_worker_lease'),mock.patch.object(child,'source_snapshot',side_effect=TimeoutError),mock.patch.object(child,'reserve_attempt',side_effect=lambda *a:calls.append(1)):
   with self.assertRaises(child.SourceBusyBeforeReservation):child._execute(initial,'c'*64,self.runid,'d'*64,fake_query,['synthetic'])
  self.assertEqual(calls,[])
  def after_reserve(task,keys,*,attempt_guard,attempt_reserve):
   attempt_reserve('reserve',0)
   try:attempt_guard('before_request',0)
   except TimeoutError:raise bridge.GuardedAttemptAbort() from None
  with mock.patch.object(child,'verify_worker_lease'),mock.patch.object(child,'source_snapshot',side_effect=TimeoutError),mock.patch.object(child,'reserve_attempt',side_effect=lambda *a:calls.append(1)):
   with self.assertRaises(bridge.GuardedAttemptAbort):child._execute(initial,'c'*64,self.runid,'d'*64,after_reserve,['synthetic'])
  self.assertEqual(calls,[1])
 def test_cached_candidate_gate_timeout_is_before_reservation(self):
  initial={'record_id':self.rid,'receipt_sha256':self.receipt,'prompt':'fixture'}
  with mock.patch.object(child,'verify_worker_lease'),mock.patch.object(child,'_job_member_locked'),mock.patch.object(child,'bridge_contract'),mock.patch.object(child,'source_snapshot',return_value=initial),mock.patch.object(child,'request_id',return_value='c'*64),mock.patch.object(child,'cached_candidate',side_effect=TimeoutError),mock.patch.object(child,'reserve_attempt',side_effect=AssertionError('reservation consumed')),mock.patch.object(bridge,'file_lock',side_effect=lambda *a,**kw:contextlib.nullcontext()):
   with self.assertRaises(child.SourceBusyBeforeReservation):child.run(self.rid,self.receipt,run_id=self.runid,lease_token='d'*64,keys=['synthetic'])
 def test_contention_retries_are_bounded_and_do_not_spend_launch_claims(self):
  worker=self.root/'worker.py';worker.write_text('import sys,json\nsys.stdin.buffer.read(65)\nprint(json.dumps({"status":"deferred","reason":"source_busy_before_reservation"}))\n')
  patches=[mock.patch.object(scheduler,'CHILD',worker),mock.patch.object(scheduler,'canary_phase',side_effect=lambda *a:contextlib.nullcontext()),mock.patch.object(scheduler,'global_orphan_exists',return_value=False),mock.patch.object(scheduler,'prepare_job',return_value=([self.item],'d'*64)),mock.patch.object(scheduler,'worker_command',return_value=[sys.executable,str(worker)]),mock.patch.object(scheduler,'worker_environment',return_value=os.environ.copy()),mock.patch.object(scheduler.time,'sleep',return_value=None)]
  for p in patches:self.stack.enter_context(p)
  self.assertEqual(scheduler.work(self.runid,canary=True),'source_busy_deferred')
  row=json.loads((self.work/'jobs'/self.runid/'checkpoint.json').read_bytes())['records'][self.rid]
  self.assertEqual((row['status'],row['reason'],row['source_busy_count'],row['launches']),('deferred','source_busy_before_reservation',3,0))
  self.assertFalse((self.work/'attempts').exists())
 def test_discovery_stops_after_one_allowed_source(self):
  cache=self.root/'cache';state=cache/'state';state.mkdir(parents=True);snapshot={'statuses':{},'project_candidates':{},'held_keys':[]}
  for i in range(1,10):
   rid='manifest:%06d'%i;snapshot['statuses'][rid]='allowed';snapshot['project_candidates'][rid]=['modrinth:abcd1234']
   (state/('manifest-%06d--AbCd1234--Vrsn1234.json'%i)).write_text(json.dumps({'stages':{'project':{'receipt_sha256':'a'*64}}}))
  reports=[]
  with mock.patch.object(child.builder.capture,'CACHE',cache),mock.patch.object(child,'source_admission',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(scheduler.state_gate,'hold',side_effect=lambda **kw:contextlib.nullcontext()),mock.patch.object(scheduler.rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext(snapshot)),mock.patch.object(scheduler.rights,'check_unchanged'),mock.patch.object(child,'_load_guarded',return_value={'has_useful_text':True}) as loaded:
   tasks,_=scheduler.build_plan(report=reports.append,limit=1)
  self.assertEqual(tasks,[self.item]);self.assertEqual(loaded.call_count,1);self.assertEqual(reports[-1]['checked'],1)
 def test_planning_timeout_defers_without_any_claim(self):
  with mock.patch.object(scheduler,'canary_phase',side_effect=lambda *a:contextlib.nullcontext()),mock.patch.object(scheduler,'global_orphan_exists',return_value=False),mock.patch.object(scheduler,'prepare_job',side_effect=TimeoutError):
   self.assertEqual(scheduler.work(self.runid,canary=True),'source_busy_deferred')
  self.assertFalse((self.work/'jobs'/self.runid/'checkpoint.json').exists());self.assertFalse((self.work/'attempts').exists())

 @unittest.skipUnless(os.name=='nt','Windows file-lock contention')
 def test_one_canary_two_producers_contention_is_bounded(self):
  script=self.root/'contention.py';lock=self.root/'rights.lock'
  script.write_text("""import importlib.util,json,pathlib,sys,time
sys.path.insert(0,str(pathlib.Path(sys.argv[1]).parent));spec=importlib.util.spec_from_file_location('nvidia_mcp',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
lock=pathlib.Path(sys.argv[2]);output=pathlib.Path(sys.argv[3]);mode=sys.argv[4];acquired=0;busy=0
if mode=='source':
 for _ in range(6):
  with m.file_lock(lock,wait=4):acquired+=1;time.sleep(.15)
else:
 for _ in range(3):
  try:
   with m.file_lock(lock,wait=.35):acquired+=1;break
  except TimeoutError:busy+=1;time.sleep(.05)
output.write_text(json.dumps({'acquired':acquired,'busy':busy}))
""")
  processes=[]
  try:
   for name in ('source1','source2','canary'):
    out=self.root/(name+'.json');mode='canary' if name=='canary' else 'source'
    proc=subprocess.Popen([sys.executable,str(script),str(ROOT/'tools/agent/nvidia_mcp.py'),str(lock),str(out),mode],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    processes.append((name,proc,out))
   for name,proc,out in processes:
    self.assertEqual(proc.wait(timeout=12),0,name);result=json.loads(out.read_text())
    if name.startswith('source'):self.assertEqual(result['acquired'],6)
    else:self.assertLessEqual(result['busy'],3);self.assertLessEqual(result['acquired'],1);self.assertGreaterEqual(result['busy']+result['acquired'],1)
  finally:
   for _,proc,_ in processes:
    if proc.poll() is None:proc.kill();proc.wait(timeout=5)
if __name__=='__main__':unittest.main(verbosity=2)




