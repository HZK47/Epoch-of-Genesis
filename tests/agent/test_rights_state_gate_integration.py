import contextlib,importlib.util,os,subprocess,sys,tempfile,time,types,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import nemotron_rights_state_gate as state
spec=importlib.util.spec_from_file_location('staged_gate_importer',ROOT/'tools/agent/nemotron_import.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class RealGateTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  self.stack=contextlib.ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(mock.patch.object(state,'PATH',self.root/'publication.lock'))
  self.stack.enter_context(mock.patch.object(m,'ROOT',self.root))
  self.stack.enter_context(mock.patch.object(m,'RESULTS',self.root/'results'));m.RESULTS.mkdir()
  self.stack.enter_context(mock.patch.object(m.mod_index,'ROOT',self.root))
  self.rid='manifest:000001';(m.RESULTS/'manifest-000001.json').write_bytes(b'fixture')
  self.rights=types.SimpleNamespace(guarded_metadata=lambda root:contextlib.nullcontext({'binding':{'policy_sha256':'a'*64,'statuses_sha256':'b'*64},'statuses':{self.rid:'allowed'}}),check_unchanged=lambda root,snapshot,rid:None)
  self.stack.enter_context(mock.patch.dict(sys.modules,{'nemotron_rights_prefilter':self.rights}))
 def publisher(self,mode):
  ready=self.root/'ready'
  code=("import os,sys,time,pathlib;sys.path.insert(0,sys.argv[1]);import nemotron_rights_state_gate as s;s.PATH=pathlib.Path(sys.argv[2]);"
        "exec(\"with s.hold(wait=5):\\n pathlib.Path(sys.argv[3]).write_text('ready')\\n \"+sys.argv[4])")
  action="time.sleep(1)" if mode=='release' else "os._exit(0)"
  proc=subprocess.Popen([sys.executable,'-c',code,str(ROOT/'tools/agent'),str(state.PATH),str(ready),action],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=os.name!='nt',creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0)
  deadline=time.monotonic()+8
  while not ready.exists() and proc.poll() is None and time.monotonic()<deadline:time.sleep(.05)
  self.assertTrue(ready.exists());return proc
 def test_research_then_state_lock_waits_for_publisher_without_deadlock(self):
  proc=self.publisher('release')
  try:
   start=time.monotonic()
   with m.mod_index.research_write_lock(self.root/'research.jsonl'):
    raw=m._read_result_batch_with_rights([self.rid],{self.rid:{'status':'in_progress'}})
   self.assertEqual(raw[self.rid],b'fixture');self.assertGreater(time.monotonic()-start,.3)
  finally:
   if proc.poll() is None:m.mod_index.time.sleep(0.1);proc.terminate()
   proc.wait(timeout=5)
 def test_crashed_publisher_releases_state_gate(self):
  proc=self.publisher('crash');proc.wait(timeout=5)
  with state.hold(wait=5):pass
if __name__=='__main__':unittest.main()
