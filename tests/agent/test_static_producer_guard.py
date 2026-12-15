import contextlib, importlib.util, os, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_PROJECT_ROOT',str(Path(__file__).resolve().parents[2]))); STAGE=ROOT/os.environ.get('EOG_TEST_TOOLS','tools/agent'); TEMP_ROOT=ROOT/'.cache/agent'; TEMP_ROOT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'tools/agent'))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m);return m
capture=load('staged_capture',STAGE/'modrinth_capture_queue.py')
with mock.patch.dict(sys.modules,{'modrinth_capture_queue':capture}): candidate=load('staged_candidate',STAGE/'modrinth_candidate_queue.py')
class GuardTests(unittest.TestCase):
 def test_lease_guard_states(self):
  for outcome in (True,ValueError('bad lease')):
   fake=types.SimpleNamespace(STATIC_AUDIT_LEASE_CHECK='eog-static-audit-child/v1',static_audit_orphan_exists=mock.Mock(side_effect=outcome if isinstance(outcome,Exception) else None,return_value=outcome))
   with self.subTest(outcome=outcome),mock.patch.dict(sys.modules,{'nvidia_source_bound_scheduler':fake}),self.assertRaises(ValueError): capture.assert_static_audit_clear()
  fake=types.SimpleNamespace(STATIC_AUDIT_LEASE_CHECK='bad',static_audit_orphan_exists=lambda:False)
  with mock.patch.dict(sys.modules,{'nvidia_source_bound_scheduler':fake}),self.assertRaises(ValueError):capture.assert_static_audit_clear()
  fake=types.SimpleNamespace(STATIC_AUDIT_LEASE_CHECK='eog-static-audit-child/v1',static_audit_orphan_exists=lambda:False)
  with mock.patch.dict(sys.modules,{'nvidia_source_bound_scheduler':fake}):capture.assert_static_audit_clear()
 def test_producer_checks_inside_worker_lock_before_resume_or_work(self):
  for module in (capture,candidate):
   events=[]
   @contextlib.contextmanager
   def lock(*a,**k):
    events.append('lock');yield;events.append('unlock')
   def deny():
    events.append('guard');raise ValueError('static child live')
   with self.subTest(module=module.__name__), tempfile.TemporaryDirectory(prefix="static-guard-test-",dir=TEMP_ROOT) as t:
    state=Path(t);(state/'stop.requested').write_text('preserve')
    with mock.patch.object(module,'STATE',state),mock.patch.object(module.nvidia_mcp,'file_lock',lock),mock.patch.object(capture,'assert_static_audit_clear',deny),mock.patch.object(module,'work',side_effect=AssertionError('must not work')),mock.patch.object(sys,'argv',['worker','--resume']):
     self.assertEqual(module.main(),2)
    self.assertEqual(events,['lock','guard']);self.assertTrue((state/'stop.requested').exists())
if __name__=='__main__':unittest.main(verbosity=2)