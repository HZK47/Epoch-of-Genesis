import contextlib,importlib.util,io,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('staged_capture_queue',ROOT/'tools/agent/modrinth_capture_queue.py')
q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q)


class Tests(unittest.TestCase):
 def setUp(self):
  base=ROOT/'.tmp';base.mkdir(exist_ok=True);self.tmp=tempfile.TemporaryDirectory(prefix='capture-prepare-test-',dir=base);self.addCleanup(self.tmp.cleanup)
  self.state=Path(self.tmp.name)/'state';p=patch.object(q,'STATE',self.state);p.start();self.addCleanup(p.stop)
 def test_prepare_fails_before_legacy_queue_generation(self):
  output=io.StringIO()
  with patch.object(sys,'argv',['queue','--prepare']),patch.object(q,'make_queue',side_effect=AssertionError('unsafe generator called')),contextlib.redirect_stderr(output):
   self.assertEqual(q.main(),2)
  self.assertIn('transitive-rights-safe preparation',output.getvalue());self.assertFalse(self.state.exists())
 def test_resume_existing_queue_is_unchanged(self):
  self.state.mkdir();(self.state/'stop.requested').write_text('requested')
  fixture={'schema':'eog-modrinth-source-queue/v1','items':[]}
  with patch.object(sys,'argv',['queue','--resume']),patch.object(q.nvidia_mcp,'file_lock',side_effect=lambda *a,**k:contextlib.nullcontext()),patch.object(q,'read_json',return_value=fixture),patch.object(q,'work',return_value='queue_exhausted') as work:
   self.assertEqual(q.main(),0);work.assert_called_once_with(fixture)
  self.assertFalse((self.state/'stop.requested').exists())


if __name__=='__main__':unittest.main()
