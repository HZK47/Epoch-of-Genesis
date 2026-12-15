import importlib.util,json,os,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));STAGE=Path(os.environ.get('EOG_TEST_STATIC_STAGE',str(ROOT/'tools/agent')));os.environ['EOG_TEST_STATIC_QUEUE']=str(STAGE/'static_import_queue.py')
spec=importlib.util.spec_from_file_location('queue_fixture',ROOT/'tests/agent/test_static_import_queue.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base);q=base.m
class StableTimeoutTests(unittest.TestCase):
 setUp=base.Tests.setUp
 def test_already_imported_exact_timeout_retries_without_new_claim(self):
  calls=[]
  def launch(r,b):calls.append(r);return 0,{'status':'verified_merge','changed':True,'baseline_sha256':b,'records':1}
  self.assertEqual(q.run_once(resolve=lambda r:base.value(),launch=launch),'pass_finished')
  before=q.ledger_read()['records']
  with mock.patch.object(q,'imported_finding_hash',side_effect=TimeoutError('private')):
   self.assertEqual(q.run_once(resolve=lambda r:base.value(),launch=launch),'snapshot_retryable')
  after=q.ledger_read();self.assertEqual(after['records'],before);self.assertIsNone(after['pending']);self.assertEqual(calls,[base.rid]);self.assertEqual(json.loads(q.PROGRESS.read_text())['reason'],'imported_finding_busy')
 def test_changed_or_timeout_subclass_still_requires_review(self):
  self.assertEqual(q.run_once(resolve=lambda r:base.value(),launch=lambda r,b:(0,{'status':'verified_merge','changed':True,'baseline_sha256':b,'records':1})),'pass_finished')
  class Sub(TimeoutError):pass
  for exc in (ValueError('changed'),Sub('private')):
   with self.subTest(exc=type(exc).__name__),mock.patch.object(q,'imported_finding_hash',side_effect=exc):
    self.assertEqual(q.run_once(resolve=lambda r:base.value(),launch=lambda *a:self.fail('must not relaunch')),'reconciliation_required')
 def test_timeout_after_new_merge_keeps_pending_claim(self):
  with mock.patch.object(q,'imported_finding_hash',side_effect=TimeoutError('private')):
   self.assertEqual(q.run_once(resolve=lambda r:base.value(),launch=lambda r,b:(0,{'status':'verified_merge','changed':True,'baseline_sha256':b,'records':1})),'reconciliation_required')
  self.assertIsNotNone(q.ledger_read()['pending'])
if __name__=='__main__':unittest.main(verbosity=2)