import contextlib, importlib.util, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_PROJECT_ROOT',str(Path(__file__).resolve().parents[2])));sys.path.insert(0,str(ROOT/'tools/agent'))
import nemotron_rights_state_gate as state

def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
builder=load('staged_builder',ROOT/os.environ.get('EOG_TEST_TOOLS','tools/agent')/'modrinth_source_candidates.py')
watcher=load('staged_watcher',ROOT/os.environ.get('EOG_TEST_TOOLS','tools/agent')/os.environ.get('EOG_TEST_WATCHER','modrinth_candidate_queue.py'))

class GateTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name)
  self.stack=contextlib.ExitStack();self.addCleanup(self.stack.close)
  self.stack.enter_context(mock.patch.object(state,'PATH',self.base/'publication.lock'))
  self.rid='manifest:000001';self.pid='AbCd1234';self.key='modrinth:abcd1234'
  self.gate={'statuses':{self.rid:'allowed'},'held_keys':[],'project_candidates':{self.rid:[self.key]}}
  self.stack.enter_context(mock.patch.object(builder.rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext(self.gate)))
  self.stack.enter_context(mock.patch.object(builder.rights,'check_unchanged',side_effect=lambda *args:None))
 def publisher(self):
  ready=self.base/'ready';code=("import sys,time,pathlib;sys.path.insert(0,sys.argv[1]);import nemotron_rights_state_gate as g;g.PATH=pathlib.Path(sys.argv[2]);"
       "exec(\"with g.hold(wait=5):\\n pathlib.Path(sys.argv[3]).write_text('ready')\\n time.sleep(1)\")")
  proc=subprocess.Popen([sys.executable,'-c',code,str(ROOT/'tools/agent'),str(state.PATH),str(ready)],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  deadline=time.monotonic()+6
  while not ready.exists() and proc.poll() is None and time.monotonic()<deadline:time.sleep(.02)
  self.assertTrue(ready.exists());self.addCleanup(lambda:proc.poll() is None and proc.terminate());return proc
 def test_builder_waits_for_active_publisher(self):
  proc=self.publisher();start=time.monotonic()
  with builder.guarded_candidate(self.rid,self.pid):pass
  self.assertGreater(time.monotonic()-start,.3);proc.wait(timeout=5)
 def test_watcher_waits_then_skips_held_receipt_without_opening(self):
  proc=self.publisher();self.gate['statuses'][self.rid]='held';start=time.monotonic()
  item={'record_id':self.rid,'project_id':self.pid,'deferred_reason':None}
  with mock.patch.object(watcher,'read',side_effect=AssertionError('held receipt read')):
   counts,captured,_=watcher.snapshot_jobs({'items':[item]})
  self.assertGreater(time.monotonic()-start,.3);self.assertEqual(counts['rights_unverified'],1);self.assertFalse(captured);proc.wait(timeout=5)

if __name__=='__main__':unittest.main()
