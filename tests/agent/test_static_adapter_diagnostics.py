import contextlib,importlib.util,io,json,os,sys,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));MODULE=Path(os.environ.get('EOG_TEST_STATIC_ADAPTER',str(ROOT/'tools/agent/static_import_adapter.py')))
spec=importlib.util.spec_from_file_location('adapter_diagnostics',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
 def invoke(self,adapt,merge):
  with mock.patch.object(sys,'argv',['adapter','manifest:000001','--merge','--expected-sha256','a'*64]),mock.patch.object(m,'adapted',side_effect=adapt),mock.patch.object(m.importer,'merge_verified',side_effect=merge),mock.patch('sys.stdout',new_callable=io.StringIO) as out:
   self.assertEqual(m.main(),2);return json.loads(out.getvalue())
 def test_timeout_before_merge_is_retryable(self):
  @contextlib.contextmanager
  def busy(ids):raise TimeoutError('hidden');yield
  result=self.invoke(busy,AssertionError('merge forbidden'));self.assertEqual(result,{'state':'deferred','reason':'resource_busy_before_merge','retryable':True})
 def test_exact_baseline_mismatch_is_retryable(self):
  @contextlib.contextmanager
  def ready(ids):yield
  for message in ('Research overlay does not match expected baseline','Research overlay does not match expected baseline inside lock'):
   result=self.invoke(ready,ValueError(message));self.assertEqual(result['reason'],'overlay_baseline_changed');self.assertTrue(result['retryable'])
 def test_merge_errors_are_ambiguous_not_retried(self):
  @contextlib.contextmanager
  def ready(ids):yield
  for exc in (TimeoutError('hidden'),ValueError('rights_inputs_changed'),OSError('hidden'),RuntimeError('hidden')):
   result=self.invoke(ready,exc);self.assertEqual(result,{'state':'deferred','reason':'merge_outcome_unverified','retryable':False})
 def test_preparation_rights_failure_never_retry(self):
  @contextlib.contextmanager
  def held(ids):raise ValueError('private');yield
  result=self.invoke(held,AssertionError('forbidden'));self.assertEqual(result['reason'],'rights_or_evidence_unavailable');self.assertFalse(result['retryable'])
if __name__=='__main__':unittest.main(verbosity=2)