import contextlib,importlib.util,io,json,os,sys,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'));sys.path.insert(0,str(ROOT/'tools/agent'))
STAGE=Path(os.environ.get('EOG_TEST_STATIC_STAGE',str(ROOT/'tools/agent')))
spec=importlib.util.spec_from_file_location('nemotron_import',STAGE/'nemotron_import.py');importer=importlib.util.module_from_spec(spec);sys.modules['nemotron_import']=importer;spec.loader.exec_module(importer)
spec=importlib.util.spec_from_file_location('locked_prepare_adapter',STAGE/'static_import_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter)
class Tests(unittest.TestCase):
 def run_case(self,prepares,merge_error=None):
  baseline='a'*64;manifest={'canonical_research_sha256':baseline,'batch_sha256':'b'*64,'records':1}
  rows=[(b'fixture',manifest) if item=='ok' else item for item in prepares]
  writes=[]
  with mock.patch.object(sys,'argv',['adapter','manifest:000005','--merge','--expected-sha256',baseline]),mock.patch.object(adapter,'adapted',side_effect=lambda ids:contextlib.nullcontext()),mock.patch.object(importer,'prepare',side_effect=rows),mock.patch.object(importer.mod_index,'research_write_lock',return_value=contextlib.nullcontext()),mock.patch.object(importer,'digest',return_value=baseline),mock.patch.object(Path,'read_bytes',return_value=b'baseline'),mock.patch.object(importer,'write_immutable',side_effect=lambda path,data:writes.append(path.suffix)),mock.patch.object(importer.mod_index,'_merge_research_locked',side_effect=merge_error or AssertionError('merge forbidden')) as merge,mock.patch('sys.stdout',new_callable=io.StringIO) as out:
   self.assertEqual(adapter.main(),2)
  return json.loads(out.getvalue()),writes,merge.call_count
 def test_timeout_in_locked_prepare_precedes_all_publication(self):
  result,writes,calls=self.run_case(['ok',TimeoutError('PRIVATE')]);self.assertEqual(writes,[]);self.assertEqual(calls,0)
  self.assertEqual(result['diagnostic']['stage'],'import_prepare_locked');self.assertEqual(result['diagnostic']['exception_class'],'TimeoutError');self.assertTrue(result['retryable']);self.assertEqual(result['reason'],'locked_prepare_timeout_before_publication');self.assertNotIn('PRIVATE',json.dumps(result))
 def test_timeout_subclass_in_locked_prepare_is_not_automatically_retried(self):
  class CustomTimeout(TimeoutError):pass
  result,writes,calls=self.run_case(['ok',CustomTimeout('PRIVATE')]);self.assertEqual(writes,[]);self.assertEqual(calls,0);self.assertFalse(result['retryable']);self.assertEqual(result['reason'],'merge_outcome_unverified')
 def test_pretagged_timeout_after_immutable_writes_stays_ambiguous(self):
  reused=TimeoutError('PRIVATE');reused.eog_diagnostic_stage='import_prepare_locked'
  result,writes,calls=self.run_case(['ok','ok'],reused);self.assertEqual(writes,['.jsonl','.json']);self.assertEqual(calls,1)
  self.assertFalse(result['retryable']);self.assertEqual(result['reason'],'merge_outcome_unverified');self.assertEqual(result['diagnostic']['stage'],'merge_unspecified')
 def test_timeout_after_immutable_writes_remains_ambiguous(self):
  result,writes,calls=self.run_case(['ok','ok'],TimeoutError('PRIVATE'));self.assertEqual(writes,['.jsonl','.json']);self.assertEqual(calls,1)
  self.assertEqual(result['diagnostic']['stage'],'merge_unspecified');self.assertFalse(result['retryable']);self.assertNotIn('PRIVATE',json.dumps(result))
if __name__=='__main__':unittest.main(verbosity=2)
