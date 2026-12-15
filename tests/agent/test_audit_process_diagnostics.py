import hashlib,importlib.util,io,json,os,sys,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'));STAGE=Path(os.environ.get('EOG_TEST_AUDIT_STAGE',str(ROOT/'tools/agent')));sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('audit_diag_import',STAGE/'nemotron_import.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
with mock.patch.dict(sys.modules,{'nemotron_import':m}):
 spec=importlib.util.spec_from_file_location('audit_diag_adapter',STAGE/'static_import_adapter.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter)
 spec=importlib.util.spec_from_file_location('audit_diag_queue',STAGE/'static_import_queue.py');queue=importlib.util.module_from_spec(spec);spec.loader.exec_module(queue)
class Proc:
 pid=999999
 def __init__(self,code=1,out=b''):self.returncode=code;self.stdout=io.BytesIO(out)
 def poll(self):return self.returncode
 def wait(self,timeout=None):return self.returncode
 def kill(self):self.returncode=-1
class Broken(io.BytesIO):
 def read(self,n=-1):raise OSError('PRIVATE_SOURCE_PATH')
class Tests(unittest.TestCase):
 def run_audit(self,proc,cap=64,clock=None,thread=None):
  receipt={'record_id':'manifest:000001','sha256':'a'*64,'source_url':'https://example.invalid/jar','size_bytes':1};original={'class_scan':{'max_classes':1,'order':'lexicographic archive path'}}
  patches=[mock.patch.object(m.artifact_rights,'assert_allowed'),mock.patch.object(m.artifact_rights,'assert_named_path_allowed'),mock.patch.object(m.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(m.subprocess,'Popen',return_value=proc),mock.patch.object(m.subprocess,'run'),mock.patch.object(m,'MAX_REPORT',cap)]
  if clock is not None:patches.append(mock.patch.object(m.time,'monotonic',side_effect=clock))
  if thread is not None:patches.append(mock.patch.object(m.threading,'Thread',return_value=thread))
  with __import__('contextlib').ExitStack() as stack:
   for p in patches:stack.enter_context(p)
   with self.assertRaises(m.AuditProcessFailure) as caught:m.independent_reaudit(ROOT/'dummy.jar',receipt,original)
  return caught.exception
 def test_nonzero_exit_keeps_only_code_not_output(self):
  exc=self.run_audit(Proc(7,b'PRIVATE_SOURCE_BODY'));self.assertEqual((exc.audit_cause,exc.audit_returncode),('child_exit_nonzero',7));exc.eog_diagnostic_stage='prep_independent_audit'
  result=adapter.preparation_diagnostic(exc);self.assertEqual(result['audit_cause'],'child_exit_nonzero');self.assertEqual(result['audit_returncode'],7);self.assertNotIn('PRIVATE',json.dumps(result));self.assertEqual(queue.safe_child_diagnostic(result),result)
 def test_output_limit_and_pipe_error_are_distinct(self):
  exc=self.run_audit(Proc(0,b'x'*65));self.assertEqual(exc.audit_cause,'output_limit');proc=Proc(0);proc.stdout=Broken()
  exc=self.run_audit(proc);self.assertEqual(exc.audit_cause,'output_read_error')
 def test_deadline_and_stuck_reader_are_distinct(self):
  exc=self.run_audit(Proc(None),clock=[0,76]);self.assertEqual(exc.audit_cause,'deadline_expired')
  class Stuck:
   def start(self):pass
   def join(self,timeout=None):pass
   def is_alive(self):return True
  proc=Proc(0);exc=self.run_audit(proc,thread=Stuck());self.assertEqual(exc.audit_cause,'output_reader_timeout');proc.stdout.close()
 def test_queue_rejects_untrusted_detail_and_bad_returncode(self):
  value={'stage':'prep_independent_audit','exception_class':'ValueError','audit_cause':'child_exit_nonzero','audit_returncode':999999999999,'private':'SECRET'}
  result=queue.safe_child_diagnostic(value);self.assertEqual(result,{'stage':'prep_independent_audit','exception_class':'ValueError','audit_cause':'child_exit_nonzero'});self.assertNotIn('SECRET',json.dumps(result))
  value['stage']='merge_replace';self.assertNotIn('audit_cause',queue.safe_child_diagnostic(value))
if __name__=='__main__':unittest.main(verbosity=2)
