import contextlib, importlib.util, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('jar_rotation',ROOT/'tools/agent/jar_rotation.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

class RotationTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup)
  self.stop=patch.object(mod,'STOP',Path(self.tmp.name)/'stop');self.stop.start();self.addCleanup(self.stop.stop)
  self.save=patch.object(mod,'save');self.save.start();self.addCleanup(self.save.stop)
 def good(self):return {'tag':mod.TAG,'scan':'batch_complete','restarts':{'nvidia':1,'source':2,'readme':3,'static':{'pid':4}}}
 def test_legacy_failure_prevents_new_handoff(self):
  with patch.object(mod,'wait_for',return_value=True),patch.object(mod.handoff.handoff,'read',return_value={'tag':mod.TAG}),patch.object(mod.handoff,'run') as run:
   result=mod.work(max_seconds=1,max_cycles=1)
  self.assertEqual(result['error_code'],'legacy_handoff_unverified');run.assert_not_called()
 def test_progress_requires_completed_nvidia_batch(self):
  with patch.object(mod,'wait_for',side_effect=[True,True]),patch.object(mod.handoff.handoff,'read',return_value=self.good()),patch.object(mod,'checkpoint',side_effect=[(81,100,'a'),(97,100,'a')]),patch.object(mod,'nvidia_completed',return_value=15),patch.object(mod.bridge,'file_lock',return_value=contextlib.nullcontext()),patch.object(mod.handoff,'run',return_value=self.good()) as run:
   result=mod.work(max_seconds=10,max_cycles=1)
  self.assertEqual(result['state'],'budget_reached');self.assertEqual(result['index'],97);run.assert_called_once_with(max_wait=11400,batch_size=16)
 def test_unchanged_checkpoint_blocks(self):
  with patch.object(mod,'wait_for',return_value=True),patch.object(mod.handoff.handoff,'read',return_value=self.good()),patch.object(mod,'checkpoint',side_effect=[(81,100,'a'),(81,100,'a')]),patch.object(mod,'nvidia_completed',return_value=15),patch.object(mod.bridge,'file_lock',return_value=contextlib.nullcontext()),patch.object(mod.handoff,'run',return_value=self.good()):
   result=mod.work(max_seconds=10,max_cycles=1)
  self.assertEqual(result['error_code'],'batch_progress_unverified')
 def test_failed_restart_blocks(self):
  bad=self.good();bad['restarts']['nvidia']='not_safely_stopped';self.assertFalse(mod.result_safe(bad))

if __name__=='__main__':unittest.main()