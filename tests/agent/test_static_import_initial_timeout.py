import importlib.util,json,os,sys,unittest
from pathlib import Path
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));STAGE=Path(os.environ.get('EOG_TEST_STATIC_STAGE',str(ROOT/'tools/agent')));os.environ['EOG_TEST_ROOT']=str(ROOT);os.environ['EOG_TEST_STATIC_STAGE']=str(STAGE);os.environ['EOG_TEST_STATIC_QUEUE']=str(STAGE/'static_import_queue.py')
sys.path.insert(0,str(ROOT/'tests/agent'));sys.path.insert(0,str(ROOT/'tools/agent'))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
base=load('locked_test_base',ROOT/'tests/agent/test_locked_prepublication.py');qb=load('queue_test_base',ROOT/'tests/agent/test_static_import_queue.py')
class InitialAdapterTests(unittest.TestCase):
 run_case=base.Tests.run_case
 def test_initial_timeout_is_proven_before_publication(self):
  result,writes,calls=self.run_case([TimeoutError('PRIVATE')]);self.assertEqual(writes,[]);self.assertEqual(calls,0);self.assertEqual(result['reason'],'initial_prepare_timeout_before_publication');self.assertEqual(result['diagnostic']['stage'],'import_prepare_initial');self.assertTrue(result['retryable']);self.assertNotIn('PRIVATE',json.dumps(result))
 def test_initial_timeout_subclass_stays_ambiguous(self):
  class CustomTimeout(TimeoutError):pass
  result,writes,calls=self.run_case([CustomTimeout('PRIVATE')]);self.assertEqual(writes,[]);self.assertEqual(calls,0);self.assertFalse(result['retryable']);self.assertEqual(result['reason'],'merge_outcome_unverified')
class InitialQueueTests(unittest.TestCase):
 setUp=qb.Tests.setUp
 def test_only_exact_initial_sentinel_gets_bounded_retry(self):
  outcome={'state':'deferred','reason':'initial_prepare_timeout_before_publication','retryable':True,'diagnostic':{'stage':'import_prepare_initial','exception_class':'TimeoutError'}};calls=[]
  def launch(*a):calls.append(1);return 2,outcome
  for _ in range(3):qb.m.run_once(resolve=lambda r:qb.value(),launch=launch)
  self.assertEqual(len(calls),2);row=next(iter(qb.m.ledger_read()['records'].values()));self.assertEqual((row['attempts'],row['state']),(2,'deferred'))
 def test_forged_later_stage_stays_ambiguous(self):
  outcome={'state':'deferred','reason':'initial_prepare_timeout_before_publication','retryable':True,'diagnostic':{'stage':'merge_replace','exception_class':'TimeoutError'}}
  self.assertEqual(qb.m.run_once(resolve=lambda r:qb.value(),launch=lambda *a:(2,outcome)),'reconciliation_required');self.assertIsNotNone(qb.m.ledger_read()['pending'])
if __name__=='__main__':unittest.main(verbosity=1)