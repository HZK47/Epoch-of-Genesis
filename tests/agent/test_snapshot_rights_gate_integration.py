import hashlib,importlib.util,io,json,os,subprocess,sys,time,types,unittest,zipfile
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import nemotron_rights_state_gate as state
import test_nemotron_terminal_receipt as terminal_fixture
spec=importlib.util.spec_from_file_location('gated_snapshot',ROOT/'tools/agent/snapshot_jar_audit.py')
snap=importlib.util.module_from_spec(spec);spec.loader.exec_module(snap)
spec2=importlib.util.spec_from_file_location('gated_importer',ROOT/'tools/agent/nemotron_import.py')
m=importlib.util.module_from_spec(spec2);spec2.loader.exec_module(m)
class RealSnapshotGate(unittest.TestCase):
 def setUp(self):
  self.fixture=terminal_fixture.Tests('runTest');self.fixture.setUp();self.addCleanup(self.fixture.doCleanups);self.root=self.fixture.root
  self.patches=[mock.patch.object(state,'PATH',self.root/'state-publication.lock'),mock.patch.object(snap,'ROOT',self.root),mock.patch.object(snap,'CACHE',self.root/'.cache/mod-research/artifacts'),mock.patch.object(m,'ROOT',self.root),mock.patch.object(snap.artifact_rights,'load_current_policy',return_value={'record_ids':set(),'sha256':set(),'reason':'fixture'})]
  for patch in self.patches:patch.start()
  self.addCleanup(lambda:[p.stop() for p in reversed(self.patches)])
  snap.CACHE.mkdir(parents=True,exist_ok=True)
 def jar(self,rid):
  content=io.BytesIO()
  with zipfile.ZipFile(content,'w') as z:z.writestr('META-INF/neoforge.mods.toml','modLoader="javafml"\n[[mods]]\nmodId="fixture"\nversion="1"\n')
  data=content.getvalue();sha=hashlib.sha256(data).hexdigest();path=snap.CACHE/(rid.replace(':','-')+'--'+sha+'.jar');path.write_bytes(data)
  return path,sha
 def test_real_gate_refuses_held_and_unverified_before_open(self):
  for rid in ('manifest:000002','manifest:000004'):
   path,sha=self.jar(rid)
   with self.subTest(rid=rid),mock.patch.object(snap,'open_checked') as opened:
    with self.assertRaisesRegex(ValueError,'held or unverified'):snap.snapshot(path,rid,sha)
    opened.assert_not_called()
 def test_real_gate_allows_safe_fixture_and_preserves_immutable_bytes(self):
  path,sha=self.jar('manifest:000001')
  data,resolved=snap.snapshot(path,'manifest:000001',sha)
  self.assertEqual(hashlib.sha256(data).hexdigest(),sha);self.assertEqual(resolved,path)
 def test_publication_cannot_enter_during_snapshot_bytes(self):
  path,sha=self.jar('manifest:000001');ready=self.root/'publisher-ready';acquired=self.root/'publisher-acquired';process=[]
  code=("import sys,pathlib;sys.path.insert(0,sys.argv[1]);"
        "import nemotron_rights_state_gate as g;g.PATH=pathlib.Path(sys.argv[2]);pathlib.Path(sys.argv[3]).write_text('ready');"
        "exec(\"with g.hold(wait=5):\\n pathlib.Path(sys.argv[4]).write_text('acquired')\")")
  original=snap.open_checked
  def during_open(path,cache):
   proc=subprocess.Popen([sys.executable,'-c',code,str(ROOT/'tools/agent'),str(state.PATH),str(ready),str(acquired)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);process.append(proc)
   deadline=time.monotonic()+4
   while not ready.exists() and proc.poll() is None and time.monotonic()<deadline:time.sleep(.02)
   self.assertTrue(ready.exists());time.sleep(.2);self.assertFalse(acquired.exists())
   return original(path,cache)
  try:
   with mock.patch.object(snap,'open_checked',side_effect=during_open):data,_=snap.snapshot(path,'manifest:000001',sha)
   self.assertEqual(hashlib.sha256(data).hexdigest(),sha);process[0].wait(timeout=5);self.assertTrue(acquired.exists())
  finally:
   for proc in process:
    if proc.poll() is None:proc.terminate()
    proc.wait(timeout=5)
 def test_selfcheck_uses_real_gate_and_a_real_path_swap(self):
  m._snapshot_self_check_worker()
if __name__=='__main__':unittest.main()
