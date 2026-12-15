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
  result=self.invoke(busy,AssertionError('merge forbidden'));self.assertEqual(result['state'],'deferred');self.assertEqual(result['reason'],'resource_busy_before_merge');self.assertTrue(result['retryable']);self.assertEqual(result['diagnostic']['exception_class'],'TimeoutError')
 def test_premerge_sharing_codes_are_narrowly_retryable(self):
  for code in (32,33,5,123):
   @contextlib.contextmanager
   def busy(ids):
    with m.preparation_stage('prep_candidate_lookup'):
     error=PermissionError('PRIVATE_PATH');error.winerror=code;raise error
    yield
   result=self.invoke(busy,AssertionError('merge forbidden'));self.assertEqual(result['retryable'],code in (5,32,33));self.assertEqual(result['diagnostic']['stage'],'prep_candidate_lookup');self.assertEqual(result['diagnostic']['winerror'],code);self.assertNotIn('PRIVATE',json.dumps(result))
 def test_changed_rights_snapshot_retries_but_open_failure_and_held_do_not(self):
  for error,detail,retryable in ((ValueError('rights_inputs_changed'),'rights_inputs_changed',True),(ValueError('rights_inputs_busy'),'rights_inputs_open_failed',True),(RuntimeError('result_not_rights_allowed'),'rights_unavailable',False)):
   @contextlib.contextmanager
   def fail(ids):
    with m.preparation_stage('prep_candidate_lookup'):raise error
    yield
   result=self.invoke(fail,AssertionError('merge forbidden'));self.assertEqual(result['retryable'],retryable);self.assertEqual(result['diagnostic']['detail'],detail)
 def test_rights_hold_subclass_is_never_retried_even_with_busy_message(self):
  @contextlib.contextmanager
  def held(ids):raise m.artifact_rights.RightsHoldError('rights_inputs_busy');yield
  result=self.invoke(held,AssertionError('merge forbidden'));self.assertFalse(result['retryable']);self.assertEqual(result['reason'],'rights_or_evidence_unavailable')
 def test_non_windows_permission_error_is_not_retryable(self):
  @contextlib.contextmanager
  def busy(ids):
   error=PermissionError('fixture');error.winerror=5;raise error
   yield
  with mock.patch.object(m.os,'name','posix'):result=self.invoke(busy,AssertionError('merge forbidden'))
  self.assertFalse(result['retryable']);self.assertEqual(result['reason'],'rights_or_evidence_unavailable')
 def test_late_sharing_denial_is_ambiguous_not_retryable(self):
  @contextlib.contextmanager
  def ready(ids):yield
  error=PermissionError('secret');error.winerror=32;result=self.invoke(ready,error)
  self.assertFalse(result['retryable']);self.assertEqual(result['reason'],'merge_outcome_unverified')
 def test_actual_adapter_selection_reports_safe_failure_stage(self):
  with mock.patch.object(sys,'argv',['adapter','manifest:000001','--merge','--expected-sha256','a'*64]),mock.patch.object(m.mod_index,'research_subjects',return_value={}),mock.patch.object(m.mod_index,'read_research',return_value={'manifest:000001':{'status':'in_progress'}}),mock.patch.object(m.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(m.lookup,'lookup',side_effect=ValueError('rights_inputs_busy')),mock.patch.object(m.importer,'merge_verified') as merge,mock.patch('sys.stdout',new_callable=io.StringIO) as out:
   self.assertEqual(m.main(),2);result=json.loads(out.getvalue())
  merge.assert_not_called();self.assertEqual(result['diagnostic']['stage'],'prep_candidate_lookup');self.assertEqual(result['diagnostic']['detail'],'rights_inputs_open_failed');self.assertTrue(result['retryable']);self.assertEqual(result['reason'],'resource_open_unavailable_before_merge')
 def test_exact_baseline_mismatch_is_retryable(self):
  @contextlib.contextmanager
  def ready(ids):yield
  for message in ('Research overlay does not match expected baseline','Research overlay does not match expected baseline inside lock'):
   result=self.invoke(ready,ValueError(message));self.assertEqual(result['reason'],'overlay_baseline_changed');self.assertTrue(result['retryable'])
 def test_merge_errors_are_ambiguous_not_retried(self):
  @contextlib.contextmanager
  def ready(ids):yield
  for exc in (TimeoutError('hidden'),ValueError('rights_inputs_changed'),OSError('hidden'),RuntimeError('hidden')):
   result=self.invoke(ready,exc);self.assertEqual(result['state'],'deferred');self.assertEqual(result['reason'],'merge_outcome_unverified');self.assertFalse(result['retryable']);self.assertEqual(result['diagnostic']['stage'],'unknown');self.assertNotIn('hidden',json.dumps(result))
 def test_nested_real_stage_labels_and_numeric_errors_are_sanitized(self):
  @contextlib.contextmanager
  def ready(ids):yield
  before=m.mod_index.permission_stage
  def merge(*args,**kwargs):
   with m.mod_index.permission_stage('merge_unspecified'):
    with m.mod_index.permission_stage('merge_replace'):
     e=PermissionError('PRIVATE PATH AND KEY');e.winerror=32;raise e
  result=self.invoke(ready,merge)
  self.assertIs(m.mod_index.permission_stage,before)
  self.assertEqual(result['diagnostic'],{'stage':'merge_replace','exception_class':'PermissionError','winerror':32})
  self.assertEqual(result['reason'],'merge_outcome_unverified');self.assertFalse(result['retryable']);self.assertNotIn('PRIVATE',json.dumps(result))
 def test_unknown_labels_and_exception_classes_are_not_exposed(self):
  @contextlib.contextmanager
  def ready(ids):yield
  class PrivateClass(Exception):pass
  def merge(*args,**kwargs):
   with m.mod_index.permission_stage('PRIVATE_STAGE'):
    raise PrivateClass('PRIVATE_MESSAGE')
  result=self.invoke(ready,merge);self.assertEqual(result['diagnostic'],{'stage':'unknown','exception_class':'OtherException'});self.assertNotIn('PRIVATE',json.dumps(result))
 def test_existing_immutable_outputs_then_replace_failure_stays_ambiguous(self):
  @contextlib.contextmanager
  def ready(ids):yield
  writes=[];baseline='a'*64;data=b'synthetic batch';manifest={'batch_sha256':'b'*64,'canonical_research_sha256':baseline,'records':1}
  def replace_failure(*args):
   with m.mod_index.permission_stage('merge_replace'):
    error=PermissionError('sensitive fixture path');error.winerror=32;raise error
  with mock.patch.object(m.importer,'prepare',return_value=(data,manifest)),mock.patch.object(m.importer.mod_index,'research_write_lock',return_value=contextlib.nullcontext()),mock.patch.object(m.importer,'write_immutable',side_effect=lambda path,payload:writes.append((path.suffix,payload))),mock.patch.object(m.importer.mod_index,'_merge_research_locked',side_effect=replace_failure),mock.patch.object(m.importer,'digest',return_value=baseline),mock.patch.object(Path,'read_bytes',return_value=b'baseline'):
   # Call the real verified merge path, but every mutating operation is a fixture.
   real=m.importer.merge_verified
   result=self.invoke(ready,real)
  self.assertEqual(len(writes),2);self.assertEqual([x[0] for x in writes],['.jsonl','.json'])
  self.assertEqual(result['reason'],'merge_outcome_unverified');self.assertFalse(result['retryable']);self.assertEqual(result['diagnostic']['stage'],'merge_replace');self.assertNotIn('sensitive',json.dumps(result))
 def test_prepare_comparison_failure_is_distinguished_before_immutable_writes(self):
  @contextlib.contextmanager
  def ready(ids):yield
  path=MODULE.parent/'nemotron_import.py';spec=importlib.util.spec_from_file_location('staged_import_compare',path);staged=importlib.util.module_from_spec(spec);spec.loader.exec_module(staged)
  baseline='a'*64;manifest={'canonical_research_sha256':baseline,'batch_sha256':'b'*64,'records':1};changed={**manifest,'skipped':[{'reason':'fixture'}]}
  with mock.patch.object(m,'importer',staged),mock.patch.object(staged,'prepare',side_effect=[(b'fixture',manifest),(b'fixture',changed)]),mock.patch.object(staged.mod_index,'research_write_lock',return_value=contextlib.nullcontext()),mock.patch.object(staged,'write_immutable') as write,mock.patch.object(staged,'digest',return_value=baseline),mock.patch.object(Path,'read_bytes',return_value=b'baseline'):
   result=self.invoke(ready,staged.merge_verified)
  self.assertFalse(write.called);self.assertFalse(result['retryable']);self.assertEqual(result['diagnostic'],{'stage':'import_prepare_compare','exception_class':'ValueError','detail':'locked_other_skips'})
 def test_locked_audit_timeout_has_fixed_safe_comparison_detail(self):
  @contextlib.contextmanager
  def ready(ids):yield
  path=MODULE.parent/'nemotron_import.py';spec=importlib.util.spec_from_file_location('staged_import_timeout',path);staged=importlib.util.module_from_spec(spec);spec.loader.exec_module(staged)
  baseline='a'*64;manifest={'canonical_research_sha256':baseline,'batch_sha256':'b'*64,'records':1};changed={**manifest,'skipped':[{'reason':'fixture','categories':['audit_unavailable']}]}
  self.assertEqual(staged.rejection_category(ValueError('independent audit timed out or exceeded output limit')),'audit_unavailable')
  with mock.patch.object(m,'importer',staged),mock.patch.object(staged,'prepare',side_effect=[(b'fixture',manifest),(b'',changed)]),mock.patch.object(staged.mod_index,'research_write_lock',return_value=contextlib.nullcontext()),mock.patch.object(staged,'write_immutable') as write,mock.patch.object(staged,'digest',return_value=baseline),mock.patch.object(Path,'read_bytes',return_value=b'baseline'):
   result=self.invoke(ready,staged.merge_verified)
  self.assertFalse(write.called);self.assertEqual(result['diagnostic']['detail'],'locked_audit_unavailable');self.assertFalse(result['retryable'])
 def test_unannotated_error_is_unknown_not_invented(self):
  @contextlib.contextmanager
  def ready(ids):yield
  result=self.invoke(ready,ValueError('PRIVATE_MESSAGE'));self.assertEqual(result['diagnostic'],{'stage':'unknown','exception_class':'ValueError'})
 def test_preparation_rights_failure_never_retry(self):
  @contextlib.contextmanager
  def held(ids):raise ValueError('private');yield
  result=self.invoke(held,AssertionError('forbidden'));self.assertEqual(result['reason'],'rights_or_evidence_unavailable');self.assertFalse(result['retryable'])
if __name__=='__main__':unittest.main(verbosity=2)