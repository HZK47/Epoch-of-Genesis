import importlib.util,io,json,os,sys,tempfile,threading,time,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));stage=Path(os.environ.get('EOG_TEST_BUG_REVIEW',str(ROOT/'tools/agent/nvidia_bug_review.py'))).parent;sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('nvidia_bug_review',stage/'nvidia_bug_review.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);sys.modules['nvidia_bug_review']=m
spec=importlib.util.spec_from_file_location('fixture_review_adapter',stage/'nvidia_bug_review_mcp.py');adapter=importlib.util.module_from_spec(spec);spec.loader.exec_module(adapter)
class StopTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.t.cleanup);self.state=Path(self.t.name);self.stop=self.state/'stop.requested'
  self.a=mock.patch.object(m,'STATE',self.state);self.b=mock.patch.object(m,'STOP',self.stop);self.a.start();self.b.start();self.addCleanup(self.a.stop);self.addCleanup(self.b.stop)
 def test_stop_waits_for_resume_and_survives_clear(self):
  self.stop.write_bytes(b'old'); started=threading.Event(); finished=threading.Event(); errors=[]
  def request():
   started.set()
   try:self.assertEqual(adapter.handle({'action':'stop'}),{'state':'stop_requested'})
   except Exception as e:errors.append(e)
   finally:finished.set()
  with m.bridge.file_lock(self.state/'control.lock',wait=0):
   thread=threading.Thread(target=request);thread.start();self.assertTrue(started.wait(2));self.assertFalse(finished.wait(.3));self.stop.unlink()
  thread.join(5);self.assertFalse(thread.is_alive());self.assertEqual(errors,[]);self.assertEqual(json.loads(self.stop.read_text()),{'requested':True})
 def test_stop_uses_bounded_control_lock_and_cli_delegates(self):
  with mock.patch.object(m.bridge,'file_lock',side_effect=TimeoutError('fixture')) as lock:
   with self.assertRaises(TimeoutError):m.request_stop()
   self.assertEqual(lock.call_args.kwargs['wait'],30)
  with mock.patch.object(sys,'argv',['review','--stop']),mock.patch.object(m,'request_stop',return_value={'state':'stop_requested'}) as request,mock.patch('sys.stdout',new_callable=io.StringIO) as out:
   m.main()
  request.assert_called_once();self.assertEqual(json.loads(out.getvalue()),{'state':'stop_requested'})
if __name__=='__main__':unittest.main(verbosity=2)
