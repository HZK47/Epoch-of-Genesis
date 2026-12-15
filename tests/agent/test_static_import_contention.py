import contextlib, importlib.util, json, os, sys, tempfile, unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));STAGE=Path(os.environ.get('EOG_TEST_STATIC_STAGE',str(ROOT/'tools/agent')));sys.path.insert(0,str(ROOT/'tools/agent'))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
q=load('test_contention_queue',STAGE/'static_import_queue.py')
with mock.patch.dict(sys.modules,{'static_import_queue':q}):s=load('test_contention_supervisor',STAGE/'static_import_supervisor.py')
class ContentionTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.t.cleanup);self.p=Path(self.t.name)
  for obj,name,val in [(q,'STATE',self.p),(q,'PROGRESS',self.p/'progress.json'),(q,'STOP',self.p/'stop.json'),(q,'RUN_TOKEN',None),(s,'STATE',self.p),(s,'JOURNAL',self.p/'journal.json')]:
   p=mock.patch.object(obj,name,val);p.start();self.addCleanup(p.stop)
 def test_queue_exhaustion_is_a_bounded_success_checkpoint(self):
  with mock.patch.object(q,'worker_control',return_value=contextlib.nullcontext()),mock.patch.object(q,'run_once',return_value='snapshot_retryable') as run,mock.patch.object(q.time,'sleep'),mock.patch.object(sys,'argv',['queue','--work','--watch-seconds','300','--run-token','a'*32]):
   self.assertEqual(q.main(),2);self.assertEqual(run.call_count,q.MAX_ATTEMPTS)
  self.assertEqual(json.loads(q.PROGRESS.read_text())['state'],'snapshot_retry_exhausted')
 def test_supervisor_retries_only_with_no_pending_claim_or_child(self):
  token='a'*32;q.atomic(q.PROGRESS,{'state':'snapshot_retry_exhausted','run_token':token})
  for pending,dead,accepted in [(None,True,True),({'x':1},True,False),(None,False,False)]:
   with self.subTest(pending=pending,dead=dead),mock.patch.object(q,'ledger_read',return_value={'pending':pending}),mock.patch.object(q,'prior_child_dead',return_value=dead):
    if accepted:self.assertEqual(s.checkpoint(token),'snapshot_retry_exhausted')
    else:
     with self.assertRaisesRegex(ValueError,'contention_claim_unverified'):s.checkpoint(token)
 def test_supervisor_bounded_cycles_resume_and_cooldown(self):
  launched=[]
  def child(token,state):launched.append(token);q.atomic(q.PROGRESS,{'state':'snapshot_retry_exhausted','run_token':token});return 2
  with mock.patch.object(q,'ledger_read',return_value={'pending':None}),mock.patch.object(q,'prior_child_dead',return_value=True),mock.patch.object(s,'COOLDOWN',0):
   self.assertEqual(s.supervise(2,launch=child),'cycle_limit')
  self.assertEqual(len(launched),2);self.assertIsNone(s.load()['pending'])
if __name__=='__main__':unittest.main(verbosity=2)