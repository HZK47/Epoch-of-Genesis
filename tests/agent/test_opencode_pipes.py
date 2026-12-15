import importlib.util, os, pathlib, subprocess, sys, unittest
from unittest import mock
ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',pathlib.Path(__file__).resolve().parents[2]))
PATH=pathlib.Path(os.environ.get('EOG_TEST_OPENCODE_FILE',ROOT/'tools/agent/opencode_agent.py'))
spec=importlib.util.spec_from_file_location('eog_pipe_test_agent',PATH);agent=importlib.util.module_from_spec(spec);spec.loader.exec_module(agent)
class PipeTests(unittest.TestCase):
 def run_child(self,code,timeout,cap):
  proc=subprocess.Popen([sys.executable,'-c',code],stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
  try:
   with mock.patch.object(agent,'MAX_PROCESS_OUTPUT_BYTES',cap):out,reason=agent.bounded_output(proc,timeout)
   self.assertIsNotNone(proc.poll());self.assertTrue(proc.stdout.closed);self.assertTrue(proc.stderr.closed)
   return out,reason
  finally:
   if proc.poll() is None:proc.kill();proc.wait(timeout=5)
 def test_normal_exit_closes_both(self):
  out,reason=self.run_child("import sys;print('hello');print('diagnostic',file=sys.stderr)",5,4096);self.assertIn(b'hello',out);self.assertIsNone(reason)
 def test_output_limit_closes_both(self):
  out,reason=self.run_child("import sys,time;sys.stdout.write('x'*200000);sys.stdout.flush();time.sleep(10)",5,1024);self.assertEqual(reason,'OPENCODE_OUTPUT_LIMIT');self.assertLessEqual(len(out),1024)
 def test_timeout_closes_both(self):
  out,reason=self.run_child("import time;time.sleep(10)",.3,4096);self.assertEqual(reason,'OPENCODE_TIMEOUT')
if __name__=='__main__':unittest.main(verbosity=2)
