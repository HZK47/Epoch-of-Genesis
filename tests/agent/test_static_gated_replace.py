import ctypes,importlib.util,os,sys,tempfile,threading,types,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'));MODULE=Path(os.environ.get('EOG_TEST_STATIC_ADAPTER',str(ROOT/'tools/agent/static_import_adapter.py')))
spec=importlib.util.spec_from_file_location('gated_adapter_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
import nemotron_rights_state_gate as gate
import nvidia_mcp as bridge

@unittest.skipUnless(os.name=='nt','actual Windows sharing semantics')
class Tests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.dir=Path(self.temp.name);self.dest=self.dir/'overlay';self.dest.write_bytes(b'baseline');self.source=self.dir/'replacement';self.source.write_bytes(b'updated')
  for obj,name,value in ((gate,'PATH',self.dir/'rights-gate.lock'),(bridge,'STATE',self.dir),(m,'REPLACE_DELAYS',(.05,.1,.2,.3)),(m,'_REPLACE_RECORD_IDS',('manifest:000001',)),(m,'rights_snapshot_for_replace',lambda ids:'a'*64)):
   p=mock.patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
 def test_live_reader_waiting_on_gate_can_release_then_writer_succeeds(self):
  kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p];kernel.CreateFileW.restype=ctypes.c_void_p;kernel.CloseHandle.argtypes=[ctypes.c_void_p]
  held=threading.Event();attempted=threading.Event();done=threading.Event();errors=[]
  def reader():
   handle=kernel.CreateFileW(str(self.dest),0x80000000,1,None,3,0,None)
   if handle==ctypes.c_void_p(-1).value:errors.append('open');held.set();return
   held.set()
   try:
    if not attempted.wait(3):errors.append('no_attempt');return
    with gate.hold(wait=3):kernel.CloseHandle(handle);handle=None
   except Exception:errors.append('reader_failed')
   finally:
    if handle is not None:kernel.CloseHandle(handle)
    done.set()
  real=m.os.replace;denials=[]
  def observe(a,b):
   try:return real(a,b)
   except PermissionError:denials.append(1);attempted.set();raise
  thread=threading.Thread(target=reader);thread.start();self.assertTrue(held.wait(3))
  with mock.patch.object(m.os,'replace',side_effect=observe):m.gated_static_replace(self.source,self.dest,b'baseline')
  thread.join(5);self.assertFalse(thread.is_alive());self.assertTrue(done.is_set());self.assertEqual(errors,[]);self.assertTrue(denials);self.assertEqual(self.dest.read_bytes(),b'updated')
 def test_changed_baseline_never_overwrites_user_change(self):
  def changed(a,b):self.dest.write_bytes(b'user-change');error=PermissionError('fixture');error.winerror=5;raise error
  with mock.patch.object(m.os,'replace',side_effect=changed) as call:
   with self.assertRaisesRegex(ValueError,'changed during merge'):m.gated_static_replace(self.source,self.dest,b'baseline')
  self.assertEqual(call.call_count,1);self.assertEqual(self.dest.read_bytes(),b'user-change');self.assertEqual(self.source.read_bytes(),b'updated')
 def test_rights_snapshot_requires_current_allowed_identity_and_full_recheck(self):
  fixture={'binding':{},'content_sha256':{},'statuses':{'manifest:000001':'allowed'},'scopes':{},'project_candidates':{},'held_keys':[],'unresolved_held_project':False,'artifact_names_sha256':'a','capture_names_sha256':'b','capture_state_versions':{},'receipt_files':{},'capture_files':{}}
  calls=[];rights=types.SimpleNamespace(metadata=lambda root:fixture,check_unchanged=lambda root,snapshot:calls.append(1))
  # setUp stubs the snapshot helper; load a separate module to exercise it.
  spec2=importlib.util.spec_from_file_location('real_gate_snapshot',MODULE);real=importlib.util.module_from_spec(spec2);spec2.loader.exec_module(real)
  with mock.patch.dict(sys.modules,{'nemotron_rights_prefilter':rights}),mock.patch.object(real,'check_prepared_bindings'):
   self.assertEqual(len(real.rights_snapshot_for_replace(('manifest:000001',))),64);self.assertEqual(calls,[1,1]);fixture['statuses']['manifest:000001']='held'
   with self.assertRaisesRegex(ValueError,'rights_unavailable_before_replace'):real.rights_snapshot_for_replace(('manifest:000001',))
 def test_changed_rights_snapshot_never_replaces(self):
  error=PermissionError('fixture');error.winerror=5
  with mock.patch.object(m,'rights_snapshot_for_replace',side_effect=['a'*64,'b'*64]),mock.patch.object(m.os,'replace',side_effect=error) as call:
   with self.assertRaisesRegex(ValueError,'rights_inputs_changed_during_replace'):m.gated_static_replace(self.source,self.dest,b'baseline')
  self.assertEqual(call.call_count,1);self.assertEqual(self.dest.read_bytes(),b'baseline')
 def test_unrelated_error_is_not_retried(self):
  error=PermissionError('fixture');error.winerror=123
  with mock.patch.object(m.os,'replace',side_effect=error) as call:
   with self.assertRaises(PermissionError):m.gated_static_replace(self.source,self.dest,b'baseline')
  self.assertEqual(call.call_count,1);self.assertEqual(self.dest.read_bytes(),b'baseline')
 def test_denials_are_bounded_and_scope_is_restored(self):
  original=m.mod_index._replace_research_overlay;error=PermissionError('fixture');error.winerror=5
  with mock.patch.object(m,'_REPLACE_RECORD_IDS',None),mock.patch.object(m.os,'replace',side_effect=error) as call:
   with self.assertRaises(PermissionError):
    with m.static_replace_scope(['manifest:000001']):m.mod_index._replace_research_overlay(self.source,self.dest,b'baseline')
  self.assertIs(m.mod_index._replace_research_overlay,original);self.assertEqual(call.call_count,len(m.REPLACE_DELAYS)+1);self.assertEqual(self.dest.read_bytes(),b'baseline')
if __name__=='__main__':unittest.main(verbosity=2)
