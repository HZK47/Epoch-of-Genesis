import contextlib,importlib.util,json,os,pathlib,sys,tempfile,threading,unittest
from unittest import mock
ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])));sys.path.insert(0,str(ROOT/'tools/agent'))
MODULE=pathlib.Path(os.environ.get('EOG_TEST_BATCH_DRIVER',str(ROOT/'tools/agent/nvidia_batch_driver.py')))
spec=importlib.util.spec_from_file_location('batch_driver_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class DriverTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name);self.state=self.root/'driver';self.jobs=self.root/'jobs';self.jobs.mkdir();self.plans={}
  self.stack=unittest.mock._patch if False else None
  patches=[mock.patch.object(m,'STATE',self.state),mock.patch.object(m,'JOURNAL',self.state/'journal.json'),mock.patch.object(m,'STOP',self.state/'stop.requested'),mock.patch.object(m,'CONTROL',self.state/'control.lock'),mock.patch.object(m,'WORKER',self.state/'worker.lock'),mock.patch.object(m,'COOLDOWN_SECONDS',0),mock.patch.object(m,'verify_scheduler'),mock.patch.object(m.scheduler,'STATE',self.jobs),mock.patch.object(m.scheduler.child,'WORK',self.root/'work'),mock.patch.object(m.scheduler,'load_job',side_effect=lambda run:(self.plans[run],'a'*64))]
  for patch in patches:patch.start();self.addCleanup(patch.stop)
 def terminal(self,run,rid):
  job=self.jobs/run;job.mkdir(parents=True,exist_ok=True);self.plans[run]=[{'record_id':rid,'receipt_sha256':'a'*64}]
  active=m.load()['active'];(job/'canary-mode.json').write_text(json.dumps({'schema':'eog-nvidia-batch/v1','mode':'concurrent_batch_v1','run_id':run,'after':active['after'],'limit':16}))
  (job/'checkpoint.json').write_text(json.dumps({'schema':'eog-nvidia-job-checkpoint/v1','run_id':run,'records':{rid:{'status':'candidate_unverified','launches':1}}}))
  (job/'progress.json').write_text(json.dumps({'schema':'eog-nvidia-job-progress/v1','state':'queue_processed','counts':{},'next_after':rid}))
 def test_two_batches_persist_unique_run_ids_and_resume_cursor(self):
  seen=[]
  def run(rid,batch):
   seen.append((rid,batch));self.terminal(rid,'manifest:%06d'%len(seen));return 'queue_processed'
  with mock.patch.object(m.scheduler,'work',side_effect=run):self.assertEqual(m.work(2),'budget_reached')
  j=m.load();self.assertEqual(j['cursor'],'manifest:000002');self.assertEqual(j['completed_batches'],2);self.assertIsNone(j['active']);self.assertNotEqual(seen[0][0],seen[1][0]);self.assertEqual(seen[1][1][0],'manifest:000001')
 def test_prior_terminal_checkpoint_advances_without_reinvocation(self):
  self.state.mkdir();j=m.load();j['active']={'run_id':'a'*32,'after':'','limit':16};j['state']='working';m.save(j);self.terminal('a'*32,'manifest:000001')
  with mock.patch.object(m.scheduler,'work',side_effect=AssertionError('duplicate send')):self.assertEqual(m.work(1),'budget_reached')
  self.assertEqual(m.load()['cursor'],'manifest:000001')
 def test_started_claim_blocks_before_scheduler_reinvocation(self):
  self.state.mkdir();j=m.load();j['active']={'run_id':'a'*32,'after':'','limit':16};j['state']='working';m.save(j);job=self.jobs/('a'*32);job.mkdir()
  (job/'canary-mode.json').write_text(json.dumps({'schema':'eog-nvidia-batch/v1','mode':'concurrent_batch_v1','run_id':'a'*32,'after':'','limit':16}))
  (job/'checkpoint.json').write_text(json.dumps({'schema':'eog-nvidia-job-checkpoint/v1','run_id':'a'*32,'records':{'manifest:000001':{'status':'started'}}}))
  with mock.patch.object(m.scheduler,'work',side_effect=AssertionError('duplicate send')):
   with self.assertRaisesRegex(m.Blocked,'started_claim_requires_reconciliation'):m.work(1)
  self.assertEqual(m.load()['reason'],'started_claim_requires_reconciliation')
 def test_slice_reuses_same_job_and_wraps_cursor(self):
  seen=[]
  def run(rid,batch):
   seen.append((rid,batch));job=self.jobs/rid;job.mkdir(parents=True,exist_ok=True)
   (job/'canary-mode.json').write_text(json.dumps({'schema':'eog-nvidia-batch/v1','mode':'concurrent_batch_v1','run_id':rid,'after':batch[0],'limit':batch[1]}))
   state='batch_slice_expired' if len(seen)==1 else 'batch_scan_complete';data={'schema':'eog-nvidia-job-progress/v1','state':state,'counts':{}}
   if state=='batch_scan_complete':data['next_after']=''
   (job/'progress.json').write_text(json.dumps(data));return state
  with mock.patch.object(m.scheduler,'work',side_effect=run):self.assertEqual(m.work(1),'budget_reached')
  self.assertEqual(seen[0],seen[1]);self.assertEqual(m.load()['sweeps'],1);self.assertEqual(m.load()['cursor'],'')
 def test_terminal_mismatch_never_advances(self):
  self.state.mkdir();j=m.load();j['active']={'run_id':'a'*32,'after':'','limit':16};j['state']='working';m.save(j);self.terminal('a'*32,'manifest:000001')
  p=self.jobs/('a'*32)/'progress.json';d=json.loads(p.read_text());d['next_after']='manifest:000002';p.write_text(json.dumps(d))
  with self.assertRaisesRegex(m.Blocked,'terminal_checkpoint_mismatch'):m.work(1)
  self.assertEqual(m.load()['cursor'],'');self.assertEqual(m.load()['state'],'blocked')
 def test_duplicate_worker_cannot_mutate_active_journal(self):
  self.state.mkdir();j=m.load();j['state']='working';m.save(j);before=m.JOURNAL.read_bytes()
  with m.bridge.file_lock(m.WORKER,wait=0):
   with self.assertRaises(TimeoutError):m.work(1)
  self.assertEqual(before,m.JOURNAL.read_bytes())
 def test_stop_before_mode_explicit_resume_recovers_same_job(self):
  entered=threading.Event();release=threading.Event();results=[];errors=[];seen=[]
  real_work=m.scheduler.work
  @contextlib.contextmanager
  def phase(stop,status,*args):
   entered.set();self.assertTrue(release.wait(5))
   if stop.exists():raise m.scheduler.PhaseStopped()
   yield
  def run(rid,batch):
   seen.append(rid)
   if len(seen)==1:return real_work(rid,batch=batch)
   self.terminal(rid,'manifest:000001');return 'queue_processed'
  def execute():
   try:results.append(m.work(1))
   except BaseException as exc:errors.append(exc)
  with mock.patch.object(m.scheduler,'work',side_effect=run),mock.patch.object(m.scheduler,'canary_phase',side_effect=phase):
   t=threading.Thread(target=execute);t.start();self.assertTrue(entered.wait(5));m.request_stop();active=m.load()['active'];job=self.jobs/active['run_id']
   self.assertEqual(json.loads((job/'stop.requested').read_text())['origin'],'eog_nvidia_batch_driver');release.set();t.join(8)
   self.assertFalse(t.is_alive());self.assertEqual(errors,[]);self.assertEqual(results,['stopped']);self.assertTrue(m.STOP.exists())
   self.assertFalse((job/'canary-mode.json').exists());m.clear_stop();self.assertFalse(m.STOP.exists());self.assertFalse((job/'stop.requested').exists())
   self.assertEqual(m.work(1),'budget_reached');self.assertEqual(seen[0],seen[1])
 def test_initialized_stopped_job_resumes_exact_id_without_discarding_checkpoint(self):
  self.state.mkdir();j=m.load();j['active']={'run_id':'a'*32,'after':'','limit':16};j['state']='working';m.save(j)
  job=self.jobs/('a'*32);job.mkdir();(job/'canary-mode.json').write_text(json.dumps({'schema':'eog-nvidia-batch/v1','mode':'concurrent_batch_v1','run_id':'a'*32,'after':'','limit':16}))
  (job/'checkpoint.json').write_text(json.dumps({'schema':'eog-nvidia-job-checkpoint/v1','run_id':'a'*32,'records':{'manifest:000001':{'status':'pending','launches':0}}}))
  (job/'progress.json').write_text(json.dumps({'schema':'eog-nvidia-job-progress/v1','state':'stopped','counts':{}}))
  m.request_stop();m.clear_stop();self.assertTrue(m.load()['resume_stopped']);self.assertTrue((job/'checkpoint.json').exists());seen=[]
  def run(rid,batch):seen.append(rid);self.terminal(rid,'manifest:000001');return 'queue_processed'
  with mock.patch.object(m.scheduler,'work',side_effect=run):self.assertEqual(m.work(1),'budget_reached')
  self.assertEqual(seen,['a'*32]);self.assertFalse(m.load()['resume_stopped'])
 def test_external_child_stop_never_cleared(self):
  self.state.mkdir();j=m.load();j['active']={'run_id':'a'*32,'after':'','limit':16};m.save(j);job=self.jobs/('a'*32);job.mkdir();(job/'stop.requested').write_text('{"requested":true}')
  m.request_stop();self.assertEqual(json.loads((job/'stop.requested').read_text()),{'requested':True})
  with self.assertRaisesRegex(m.Blocked,'external_child_stop'):m.clear_stop()
  self.assertTrue((job/'stop.requested').exists());self.assertTrue(m.STOP.exists())
 def test_resume_refuses_started_claim_and_live_worker(self):
  self.state.mkdir();j=m.load();j['active']={'run_id':'a'*32,'after':'','limit':16};m.save(j);m.request_stop();job=self.jobs/('a'*32)
  with m.bridge.file_lock(m.WORKER,wait=0):
   with self.assertRaises(TimeoutError):m.clear_stop()
  (job/'canary-mode.json').write_text(json.dumps({'schema':'eog-nvidia-batch/v1','mode':'concurrent_batch_v1','run_id':'a'*32,'after':'','limit':16}))
  (job/'checkpoint.json').write_text(json.dumps({'schema':'eog-nvidia-job-checkpoint/v1','run_id':'a'*32,'records':{'manifest:000001':{'status':'started'}}}))
  with self.assertRaisesRegex(m.Blocked,'started_claim_requires_reconciliation'):m.clear_stop()
  self.assertTrue((job/'stop.requested').exists());self.assertTrue(m.STOP.exists())
 def test_foreign_future_cooldown_blocks(self):
  self.state.mkdir();j=m.load();j['not_before']=int(m.time.time())+9999;m.save(j)
  with self.assertRaisesRegex(m.Blocked,'cooldown_clock_invalid'):m.work(1)
 def test_terminal_plan_cannot_skip_pending(self):
  self.state.mkdir();j=m.load();j['active']={'run_id':'a'*32,'after':'','limit':16};m.save(j);self.terminal('a'*32,'manifest:000001')
  p=self.jobs/('a'*32)/'checkpoint.json';d=json.loads(p.read_text());d['records']['manifest:000001']['status']='pending';p.write_text(json.dumps(d))
  with self.assertRaisesRegex(m.Blocked,'terminal_checkpoint_mismatch'):m.work(1)
if __name__=='__main__':unittest.main(verbosity=2)