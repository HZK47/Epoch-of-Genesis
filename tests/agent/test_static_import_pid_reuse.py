import importlib.util, os, subprocess, sys, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));STAGE=Path(os.environ.get('EOG_TEST_RECONCILE_STAGE',str(ROOT/'tools/agent')));sys.path.insert(0,str(ROOT/'tools/agent'))
spec=importlib.util.spec_from_file_location('pid_reconcile',STAGE/'static_import_reconcile.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class PIDProofTests(unittest.TestCase):
 def test_only_substantially_newer_well_formed_identity_proves_reuse(self):
  created=134418347019370016
  for output,expected in [('134418383776669460',True),(str(created),False),(str(created+600000000),False),('',False),('123x',False),('134418383776669460\nextra',False)]:
   with self.subTest(output=output),mock.patch.object(m.subprocess,'run',return_value=SimpleNamespace(stdout=output)):
    self.assertEqual(m.pid_reused_by_cim(6976,created),expected)
 def test_unknown_or_invalid_fails_closed(self):
  with mock.patch.object(m.subprocess,'run',side_effect=subprocess.TimeoutExpired('powershell',20)):
   self.assertFalse(m.pid_reused_by_cim(6976,134418347019370016))
  with mock.patch.object(m.subprocess,'run',side_effect=AssertionError('must not run')):
   for bad in (0,-1,'6976',True):self.assertFalse(m.pid_reused_by_cim(bad,134418347019370016))
 def test_kernel_proof_short_circuits_cim_and_unknown_does_not(self):
  with mock.patch.object(m.scheduler,'original_process_dead',return_value=True),mock.patch.object(m,'pid_reused_by_cim',side_effect=AssertionError('must not run')):
   self.assertTrue(m.recorded_process_dead(1,1))
  with mock.patch.object(m.scheduler,'original_process_dead',return_value=False),mock.patch.object(m,'pid_reused_by_cim',return_value=False):
   self.assertFalse(m.recorded_process_dead(1,1))
if __name__=='__main__':unittest.main(verbosity=2)