import importlib.util,os,sys,tempfile,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
MODULE=Path(os.environ.get('EOG_TEST_BUG_REVIEW',str(ROOT/'tools/agent/nvidia_bug_review.py')))
sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('review_partial_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class RetryTests(unittest.TestCase):
 def setUp(self):self.t=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.t.cleanup);self.path=Path(self.t.name)/'partial-status.json';self.path.write_bytes(b'original')
 def err(self,code):e=PermissionError('synthetic');e.winerror=code;return e
 def test_transient_windows_errors_retry_and_commit(self):
  for code in (5,32,33):
   with self.subTest(code=code):
    self.path.write_bytes(b'original');actual=m.atomic;calls=[]
    def action(path,data):
     calls.append(1)
     if len(calls)==1:raise self.err(code)
     return actual(path,data)
    with mock.patch.object(m,'atomic',side_effect=action),mock.patch.object(m.time,'sleep'):
     m.atomic_partial_checkpoint(self.path,b'updated')
    self.assertEqual(len(calls),2);self.assertEqual(self.path.read_bytes(),b'updated')
 def test_target_change_during_backoff_aborts_before_retry(self):
  calls=[]
  def fail(path,data):calls.append(1);raise self.err(5)
  def mutate(seconds):self.path.write_bytes(b'new owner data')
  with mock.patch.object(m,'atomic',side_effect=fail),mock.patch.object(m.time,'sleep',side_effect=mutate):
   with self.assertRaisesRegex(ValueError,'partial_checkpoint_changed_during_retry'):m.atomic_partial_checkpoint(self.path,b'updated')
  self.assertEqual(len(calls),1);self.assertEqual(self.path.read_bytes(),b'new owner data')
 def test_unsupported_and_persistent_failures_propagate(self):
  for code,expected in ((87,1),(5,3)):
   with self.subTest(code=code),mock.patch.object(m,'atomic',side_effect=self.err(code)) as action,mock.patch.object(m.time,'sleep'):
    with self.assertRaises(PermissionError):m.atomic_partial_checkpoint(self.path,b'updated')
    self.assertEqual(action.call_count,expected);self.assertEqual(self.path.read_bytes(),b'original')
 def test_absence_changed_during_backoff_aborts(self):
  self.path.unlink();calls=[]
  def fail(path,data):calls.append(1);raise self.err(32)
  with mock.patch.object(m,'atomic',side_effect=fail),mock.patch.object(m.time,'sleep',side_effect=lambda _:self.path.write_bytes(b'other')):
   with self.assertRaisesRegex(ValueError,'partial_checkpoint_changed_during_retry'):m.atomic_partial_checkpoint(self.path,b'updated')
  self.assertEqual(len(calls),1);self.assertEqual(self.path.read_bytes(),b'other')
if __name__=='__main__':unittest.main(verbosity=2)
