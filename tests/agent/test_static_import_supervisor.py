import importlib.util,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'))
QUEUE=Path(os.environ.get('EOG_TEST_STATIC_QUEUE',str(ROOT/'tools/agent/static_import_queue.py')))
SUPERVISOR=Path(os.environ.get('EOG_TEST_STATIC_SUPERVISOR',str(ROOT/'tools/agent/static_import_supervisor.py')))
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
q=module('test_supervisor_queue',QUEUE)
with mock.patch.dict(sys.modules,{'static_import_queue':q}):m=module('test_supervisor',SUPERVISOR)

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  for obj,name,value in [(m,'STATE',self.root),(m,'JOURNAL',self.root/'supervisor.json'),(q,'STATE',self.root),(q,'PROGRESS',self.root/'progress.json'),(q,'STOP',self.root/'stop.requested')]:
   patch=mock.patch.object(obj,name,value);patch.start();self.addCleanup(patch.stop)
 def write_progress(self,token,status):q.atomic(q.PROGRESS,{'run_token':token,'state':status})
 def test_multiple_finite_passes_prove_own_checkpoint(self):
  tokens=[]
  def child(token,state):
   self.assertEqual(m.load()['pending']['token'],token);tokens.append(token);self.write_progress(token,'batch_limit_reached');return 0
  self.assertEqual(m.supervise(3,launch=child),'cycle_limit');state=m.load();self.assertIsNone(state['pending']);self.assertEqual(state['sequence'],3);self.assertEqual(len(set(tokens)),3);self.assertEqual(state['last']['token'],tokens[-1])
 def test_stale_or_failed_child_requires_reconciliation(self):
  def child(token,state):self.write_progress('f'*32,'pass_finished');return 0
  self.assertEqual(m.supervise(3,launch=child),'reconciliation_required');self.assertIsNotNone(m.load()['pending'])
  self.assertEqual(m.supervise(3,launch=lambda *a:self.fail('must not relaunch')),'reconciliation_required')
 def test_nonzero_child_requires_reconciliation(self):
  self.assertEqual(m.supervise(3,launch=lambda *a:2),'reconciliation_required');self.assertIsNotNone(m.load()['pending'])
 def test_owner_stop_is_never_cleared(self):
  q.STOP.write_text('{}');self.assertEqual(m.supervise(3,launch=lambda *a:self.fail('must not launch')),'stopped');self.assertTrue(q.STOP.exists())
 def test_child_stop_checkpoint_does_not_restart(self):
  def child(token,state):self.write_progress(token,'stopped');return 0
  self.assertEqual(m.supervise(3,launch=child),'stopped');self.assertIsNone(m.load()['pending'])
 def test_bad_journal_fails_closed(self):
  m.JOURNAL.write_text('{"schema":"invalid"}')
  with self.assertRaises(ValueError):m.supervise(3,launch=lambda *a:self.fail('must not launch'))
 @unittest.skipUnless(os.name=='nt','Windows Job and child identity')
 def test_actual_job_gate_records_identity_before_fake_child_runs(self):
  target=self.root/'fake.py';marker=self.root/'ran.txt';target.write_text('from pathlib import Path\nPath('+repr(str(marker))+').write_text("ok")\n')
  token='d'*32;state={'schema':m.SCHEMA,'sequence':1,'pending':{'sequence':1,'token':token,'pid':None,'created':None},'last':None,'state':'running'};m.write(state)
  with mock.patch.object(m,'WORKER',target):self.assertEqual(m.run_child(token,state),0)
  saved=m.load()['pending'];self.assertGreater(saved['pid'],0);self.assertGreater(saved['created'],0);self.assertTrue(marker.exists())
 @unittest.skipUnless(os.name=='nt','Windows Job and child identity')
 def test_actual_finite_child_is_accepted_only_with_its_own_token(self):
  target=self.root/'fake_progress.py'
  target.write_text('import json,sys\nfrom pathlib import Path\nPath('+repr(str(q.PROGRESS))+').write_text(json.dumps({"state":"batch_limit_reached","run_token":sys.argv[-1]}))\n')
  with mock.patch.object(m,'WORKER',target):self.assertEqual(m.supervise(1), 'cycle_limit')
  state=m.load();self.assertIsNone(state['pending']);self.assertEqual(state['last']['state'],'batch_limit_reached');self.assertEqual(len(state['last']['token']),32)
 @unittest.skipUnless(os.name=='nt','Windows Job and child identity')
 def test_timeout_terminates_fake_child_and_retains_claim(self):
  target=self.root/'fake_sleep.py';target.write_text('import time\ntime.sleep(60)\n');token='d'*32;state={'schema':m.SCHEMA,'sequence':1,'pending':{'sequence':1,'token':token,'pid':None,'created':None},'last':None,'state':'running'};m.write(state)
  with mock.patch.object(m,'WORKER',target),mock.patch.object(m,'CHILD_SECONDS',.3):
   with self.assertRaises(TimeoutError):m.run_child(token,state)
  saved=m.load()['pending'];self.assertTrue(m.scheduler.original_process_dead(saved['pid'],saved['created']))
if __name__=='__main__':unittest.main(verbosity=2)
