import hashlib,importlib.util,json,os,pathlib,sys,tempfile,unittest
from unittest import mock
ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'));MODULE=pathlib.Path(os.environ.get('EOG_TEST_NVIDIA_SUPERVISOR',str(ROOT/'tools/agent/nvidia_driver_supervisor.py')))
spec=importlib.util.spec_from_file_location('nvidia_driver_supervisor_test',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.t.cleanup);self.root=pathlib.Path(self.t.name)
  for name,path in {'STATE':self.root,'JOURNAL':self.root/'journal.json','STOP':self.root/'stop.requested','CONTROL':self.root/'control.lock','WORKER':self.root/'worker.lock'}.items():
   p=mock.patch.object(m,name,path);p.start();self.addCleanup(p.stop)
  p=mock.patch.object(m,'check_driver');p.start();self.addCleanup(p.stop)
 def test_finite_cycles_save_exact_progress(self):
  seen=[]
  def launch(j,timeout):seen.append(m.load()['pending']['sequence']);return 0,'budget_reached'
  with mock.patch.object(m,'driver_snapshot',side_effect=[0,1,1,2]):self.assertEqual(m.supervise(2,300,launch=launch),'budget_reached')
  j=m.load();self.assertEqual(seen,[1,2]);self.assertIsNone(j['pending']);self.assertEqual(j['last']['completed_after'],2)
 def test_ambiguous_crash_never_replays(self):
  def crash(j,timeout):raise TimeoutError('fixture')
  with mock.patch.object(m,'driver_snapshot',return_value=0):
   self.assertEqual(m.supervise(2,30,launch=crash),'reconciliation_required')
   self.assertEqual(m.supervise(2,30,launch=lambda *a:self.fail('replay forbidden')),'reconciliation_required')
  self.assertIsNotNone(m.load()['pending'])
 def test_blocked_driver_and_claim_never_start_child(self):
  for reason in ('driver_stopped_or_blocked','driver_claim_requires_reconciliation'):
   with self.subTest(reason=reason),mock.patch.object(m,'driver_snapshot',side_effect=m.Blocked(reason)):
    self.assertEqual(m.supervise(1,30,launch=lambda *a:self.fail('must not launch')),'blocked')
   m.JOURNAL.unlink()
 def test_stop_before_or_during_child_is_preserved(self):
  m.stop()
  with mock.patch.object(m,'driver_snapshot',side_effect=[0,1]):self.assertEqual(m.supervise(1,30,launch=lambda *a:self.fail('must not launch')),'stopped')
  m.STOP.unlink();m.JOURNAL.unlink()
  def child(j,t):m.stop();return 0,'budget_reached'
  with mock.patch.object(m,'driver_snapshot',side_effect=[0,1]):self.assertEqual(m.supervise(1,30,launch=child),'stopped')
  self.assertTrue(m.STOP.exists());self.assertIsNone(m.load()['pending'])
 def test_resume_does_not_clear_blocked_driver(self):
  m.stop()
  with mock.patch.object(m,'driver_snapshot',side_effect=m.Blocked('driver_stopped_or_blocked')):
   with self.assertRaises(m.Blocked):m.resume()
  self.assertTrue(m.STOP.exists())
 def test_unverified_driver_progress_stops_with_claim(self):
  with mock.patch.object(m,'driver_snapshot',side_effect=[5,5]):self.assertEqual(m.supervise(1,30,launch=lambda *a:(0,'budget_reached')),'reconciliation_required')
  self.assertIsNotNone(m.load()['pending'])
 @unittest.skipUnless(os.name=='nt','Windows job fixture')
 def test_actual_child_gate_saves_identity_before_authorization(self):
  target=self.root/'fake.py';target.write_text('import json,os;from pathlib import Path; j=json.loads(Path('+repr(str(self.root/'journal.json'))+').read_text()); assert j["pending"]["pid"]==os.getpid() and j["pending"]["created"]>0; print(json.dumps({"state":"budget_reached"}))')
  j=m.load();j['sequence']=1;j['state']='running';j['pending']={'sequence':1,'pid':None,'created':None,'completed_before':0};m.save(j)
  with mock.patch.object(m,'TARGET',target),mock.patch.object(m,'EXPECTED',hashlib.sha256(target.read_bytes()).hexdigest()):code,state=m.run_child(j,10)
  self.assertEqual((code,state),(0,'budget_reached'));pending=m.load()['pending'];self.assertGreater(pending['pid'],0);self.assertGreater(pending['created'],0);self.assertTrue(m.scheduler.original_process_dead(pending['pid'],pending['created']))
 @unittest.skipUnless(os.name=='nt','Windows job fixture')
 def test_stop_acknowledged_before_gate_prevents_child_execution(self):
  target=self.root/'forbidden.py';marker=self.root/'executed';target.write_text('from pathlib import Path;Path('+repr(str(marker))+').write_text("bad")')
  real=m.scheduler.process_identity
  def stop_after_spawn(proc):
   value=real(proc);m.stop();return value
  with mock.patch.object(m,'TARGET',target),mock.patch.object(m,'EXPECTED',hashlib.sha256(target.read_bytes()).hexdigest()),mock.patch.object(m,'driver_snapshot',return_value=0),mock.patch.object(m.scheduler,'process_identity',side_effect=stop_after_spawn):
   self.assertEqual(m.supervise(1,30),'stopped')
  self.assertFalse(marker.exists());self.assertTrue(m.STOP.exists());self.assertIsNone(m.load()['pending'])
 @unittest.skipUnless(os.name=='nt','Windows job fixture')
 def test_child_rejects_file_replaced_after_parent_check(self):
  target=self.root/'driver.py';marker=self.root/'executed';target.write_text('print("original")');expected=hashlib.sha256(target.read_bytes()).hexdigest()
  j=m.load();j['sequence']=1;j['state']='running';j['pending']={'sequence':1,'pid':None,'created':None,'completed_before':0};m.save(j)
  def replace_after_check():target.write_text('from pathlib import Path;Path('+repr(str(marker))+').write_text("bad")')
  with mock.patch.object(m,'TARGET',target),mock.patch.object(m,'EXPECTED',expected),mock.patch.object(m,'check_driver',side_effect=replace_after_check):
   with self.assertRaisesRegex(m.Blocked,'child_output_invalid'):m.run_child(j,10)
  self.assertFalse(marker.exists());self.assertIsNotNone(m.load()['pending'])
 @unittest.skipUnless(os.name=='nt','Windows job fixture')
 def test_timed_out_child_is_killed_claim_retained(self):
  target=self.root/'sleep.py';target.write_text('import time;time.sleep(60)')
  j=m.load();j['sequence']=1;j['state']='running';j['pending']={'sequence':1,'pid':None,'created':None,'completed_before':0};m.save(j)
  with mock.patch.object(m,'TARGET',target),mock.patch.object(m,'EXPECTED',hashlib.sha256(target.read_bytes()).hexdigest()):
   with self.assertRaises(m.Blocked):m.run_child(j,.3)
  p=m.load()['pending'];self.assertTrue(m.scheduler.original_process_dead(p['pid'],p['created']))
if __name__=='__main__':unittest.main(verbosity=2)
