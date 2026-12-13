"""Mock-only shutdown tests; these do not start a Minecraft runtime."""
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
RUNNER=ROOT/'tools/agent/run_headless.py'

class HeadlessStopTests(unittest.TestCase):
    def run_mock(self, code, extra=()):
        return subprocess.run([sys.executable,str(RUNNER),'--seconds','1','--grace-seconds','2','--',sys.executable,'-c',code,*extra],cwd=ROOT,text=True,capture_output=True,timeout=15)

    def test_normal_exit(self):
        result=self.run_mock('print("done")')
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    def test_sends_stop_and_waits(self):
        parent=ROOT/'.tmp';parent.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent) as d:
            marker=Path(d)/'stop.txt'
            code='import pathlib,sys; line=sys.stdin.readline(); pathlib.Path(sys.argv[1]).write_text(line)'
            result=self.run_mock(code,[str(marker)])
            self.assertEqual(result.returncode,124,result.stdout+result.stderr)
            self.assertEqual(marker.read_text(),'stop\n')

    def test_forces_unresponsive_process(self):
        start=time.monotonic();result=self.run_mock('import time; time.sleep(30)')
        self.assertEqual(result.returncode,124,result.stdout+result.stderr)
        self.assertLess(time.monotonic()-start,12)

if __name__=='__main__':unittest.main()
