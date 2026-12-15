import importlib.util
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('eog_toolchain_preflight',ROOT/'tools/toolchain/preflight.py')
p=importlib.util.module_from_spec(spec); spec.loader.exec_module(p)

class ToolchainPreflightTests(unittest.TestCase):
 def test_timeout_uses_tree_cleanup_and_propagates(self):
  proc=mock.Mock(returncode=None)
  proc.communicate.side_effect=[subprocess.TimeoutExpired('child',1),('', '')]
  with mock.patch.object(p.subprocess,'Popen',return_value=proc),mock.patch.object(p.run_bounded,'stop_tree') as stop:
   with self.assertRaises(subprocess.TimeoutExpired): p.command(['fake-child'],timeout=1)
   stop.assert_called_once_with(proc)
   self.assertEqual(proc.communicate.call_count,2)
 def test_real_timeout_terminates_descendant_process(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as directory:
   marker=str(Path(directory)/'descendant-survived')
   child='import pathlib,sys,time; time.sleep(4); pathlib.Path(sys.argv[1]).write_text("survived")'
   parent='import subprocess,sys,time; subprocess.Popen([sys.executable,"-c",sys.argv[1],sys.argv[2]]); time.sleep(30)'
   with self.assertRaises(subprocess.TimeoutExpired):
    p.command([sys.executable,'-c',parent,child,marker],timeout=2)
   time.sleep(3)
   self.assertFalse(Path(marker).exists(),'descendant survived the preflight timeout')
 def test_success_keeps_existing_first_line_result(self):
  proc=mock.Mock(returncode=0); proc.communicate.return_value=('first\nsecond\n','')
  with mock.patch.object(p.subprocess,'Popen',return_value=proc):
   self.assertEqual(p.command(['fake-child']),'first')
 def test_failure_does_not_report_pass(self):
  proc=mock.Mock(returncode=2); proc.communicate.return_value=('','failure')
  with mock.patch.object(p.subprocess,'Popen',return_value=proc):
   with self.assertRaisesRegex(RuntimeError,'exit 2'): p.command(['fake-child'])

if __name__=='__main__': unittest.main()
