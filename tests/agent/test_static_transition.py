import ctypes,importlib.util,json,os,pathlib,subprocess,sys,tempfile,time,unittest
from unittest import mock

ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
SCHED=pathlib.Path(os.environ.get('EOG_TEST_SCHEDULER',str(ROOT/'tools/agent/nvidia_source_bound_scheduler.py')))
PHASE=pathlib.Path(os.environ.get('EOG_TEST_PHASE',str(ROOT/'tools/agent/github_readme_phase.py')))
STATIC=pathlib.Path(os.environ.get('EOG_TEST_STATIC_PASS',str(ROOT/'tools/agent/static_jar_batch.py')))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
s=load('transition_scheduler',SCHED);p=load('transition_phase',PHASE)

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name)
  self.jobs=self.root/'jobs';self.jobs.mkdir();self.lease=self.root/'.cache/agent/static-jar-evidence-pass/active-child.json';self.lease.parent.mkdir(parents=True)
  patches=[mock.patch.object(s,'ROOT',self.root),mock.patch.object(s,'STATE',self.jobs),mock.patch.object(p,'ROOT',self.root),
   mock.patch.object(p,'NVIDIA_GLOBAL_LOCK',self.jobs/'global-scheduler.lock'),mock.patch.object(p,'NVIDIA_SCHEDULER',SCHED)]
  for patch in patches:patch.start();self.addCleanup(patch.stop)
 def write(self,value):self.lease.write_text(json.dumps(value))
 def test_missing_dead_live_reused_and_unknown_leases(self):
  self.assertFalse(s.global_orphan_exists())
  value={'schema':'eog-static-audit-child/v1','pid':123,'process_created':456};self.write(value)
  with mock.patch.object(s,'original_process_dead',return_value=False):self.assertTrue(s.global_orphan_exists())
  with mock.patch.object(s,'original_process_dead',return_value=True):self.assertFalse(s.global_orphan_exists())
  for change in ({'pid':0},{'pid':True},{'process_created':0},{'schema':'unknown'},{'extra':'unexpected'}):
   self.write(dict(value,**change))
   with self.assertRaises(ValueError):s.global_orphan_exists()
  self.write(value)
  with mock.patch.object(s.child.builder,'read',side_effect=OSError('fixture')):
   with self.assertRaises(OSError):s.global_orphan_exists()
 def test_phase_checks_static_lease_even_with_zero_nvidia_jobs(self):
  self.assertFalse(p.nvidia_orphan_exists())
  self.write({'schema':'eog-static-audit-child/v1','pid':123,'process_created':456})
  with mock.patch.object(p.importlib,'import_module',return_value=s),mock.patch.object(s,'original_process_dead',return_value=False):self.assertTrue(p.nvidia_orphan_exists())
  with mock.patch.object(p.importlib,'import_module',return_value=s),mock.patch.object(s,'original_process_dead',return_value=True):self.assertFalse(p.nvidia_orphan_exists())
  with mock.patch.object(p.importlib,'import_module',return_value=s),mock.patch.object(s,'STATIC_AUDIT_LEASE_CHECK',None):
   with self.assertRaisesRegex(ValueError,'nvidia_orphan_proof_unavailable'):p.nvidia_orphan_exists()
 @unittest.skipUnless(os.name=='nt','Windows process identity')
 def test_access_denied_process_identity_remains_blocked(self):
  import types
  self.write({'schema':'eog-static-audit-child/v1','pid':123,'process_created':456})
  kernel=types.SimpleNamespace(OpenProcess=mock.Mock(return_value=0),CloseHandle=mock.Mock(),WaitForSingleObject=mock.Mock())
  with mock.patch.object(ctypes,'WinDLL',return_value=kernel),mock.patch.object(ctypes,'get_last_error',return_value=5):
   self.assertTrue(s.global_orphan_exists())
 @unittest.skipUnless(os.name=='nt','Windows process identity')
 def test_real_live_exited_and_reused_pid_identity(self):
  proc=subprocess.Popen([sys._base_executable,'-I','-S','-c','import time;time.sleep(20)'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  try:
   pid,created=s.process_identity(proc);self.write({'schema':'eog-static-audit-child/v1','pid':pid,'process_created':created})
   self.assertTrue(s.global_orphan_exists());self.write({'schema':'eog-static-audit-child/v1','pid':pid,'process_created':created+1});self.assertFalse(s.global_orphan_exists())
   self.write({'schema':'eog-static-audit-child/v1','pid':pid,'process_created':created});proc.terminate();proc.wait(timeout=5);self.assertFalse(s.global_orphan_exists())
  finally:
   if proc.poll() is None:proc.kill();proc.wait(timeout=5)
 @unittest.skipUnless(os.name=='nt','Windows kill-on-close Job')
 def test_static_job_denies_grandchild_and_parent_crash_clears_only_after_child_exit(self):
  target=self.root/'child.py';ready=self.root/'ready';parent=self.root/'parent.py';descendant=self.root/'descendant-ran';(self.root/'.tmp').mkdir()
  target.write_text("import json,os,pathlib,subprocess,sys,time\nmarker=pathlib.Path(sys.argv[1]).with_name('descendant-ran')\ntry:\n p=subprocess.Popen([sys.executable,'-I','-S','-c','import pathlib,sys;pathlib.Path(sys.argv[1]).write_text(\"ran\")',str(marker)])\n p.wait(timeout=3); outcome='blocked' if p.returncode and not marker.exists() else 'unexpected_spawn'\nexcept OSError: outcome='blocked'\npathlib.Path(sys.argv[1]).write_text(json.dumps([os.getpid(),outcome]))\ntime.sleep(60)\n")
  parent.write_text("import importlib.util,pathlib,sys,time\ns=importlib.util.spec_from_file_location('fixture_static',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\nm.ROOT=pathlib.Path(sys.argv[2]);m.STATE=m.ROOT/'.cache/agent/static-jar-evidence-pass';m.STATE.mkdir(parents=True,exist_ok=True)\np,j=m.start_audit_process([sys.argv[3],sys.argv[4]])\ntime.sleep(60)\n")
  import nvidia_bridge_process
  outer=nvidia_bridge_process.Job();helper="import runpy,sys; token=sys.stdin.buffer.read(1); token==b'X' or sys.exit(125); sys.argv=sys.argv[1:];runpy.run_path(sys.argv[0],run_name='__main__')"
  proc=subprocess.Popen([sys._base_executable,'-I','-S','-c',helper,str(parent),str(STATIC),str(self.root),str(target),str(ready)],stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  handles=[]
  try:
   outer.assign(proc);proc.stdin.write(b'X');proc.stdin.close()
   end=time.monotonic()+10
   while not ready.exists() and proc.poll() is None and time.monotonic()<end:time.sleep(.05)
   self.assertTrue(ready.exists());self.assertTrue(s.global_orphan_exists())
   kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];kernel.OpenProcess.restype=ctypes.c_void_p
   kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32];kernel.WaitForSingleObject.restype=ctypes.c_uint32;kernel.CloseHandle.argtypes=[ctypes.c_void_p]
   child_pid,outcome=json.loads(ready.read_text());self.assertEqual(outcome,'blocked');self.assertFalse(descendant.exists())
   handle=kernel.OpenProcess(0x00100000,False,child_pid);self.assertTrue(handle);handles.append(handle)
   proc.kill();proc.wait(timeout=5)
   for handle in handles:self.assertEqual(kernel.WaitForSingleObject(handle,5000),0)
   end=time.monotonic()+5
   while s.global_orphan_exists() and time.monotonic()<end:time.sleep(.05)
   self.assertFalse(s.global_orphan_exists());self.assertFalse(descendant.exists())
  finally:
   if proc.poll() is None:proc.kill();proc.wait(timeout=5)
   for handle in handles:kernel.CloseHandle(handle)
   outer.close()

if __name__=='__main__':unittest.main()
