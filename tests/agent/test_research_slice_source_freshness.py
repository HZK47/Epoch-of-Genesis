import importlib.util,json,os,unittest
from pathlib import Path
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
spec=importlib.util.spec_from_file_location('slice_freshness_fixture',ROOT/'tests/agent/test_research_slice_coordinator.py');base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base);m=base.m
class SourceFreshnessTests(unittest.TestCase):
 setUp=base.Tests.setUp
 state0=base.Tests.state0
 def terminal(self,status='queue_exhausted',candidate_newer=False):
  state=self.state0();(self.source/'progress.json').write_text(json.dumps({'status':status}));(self.candidate/'binding.json').write_text(json.dumps({'schema':'eog-capture-binding/v1','queue_sha256':state['source_sha256'],'queue_mtime_ns':self.sourceq.stat().st_mtime_ns}));(self.candidate/'progress.json').write_text(json.dumps({'status':'capture_exited_final_scan_complete'}))
  queue=self.sourceq.stat().st_mtime_ns;source=queue+2_000_000_000;candidate=source+(1_000_000_000 if candidate_newer else -1_000_000_000);os.utime(self.source/'progress.json',ns=(source,source));os.utime(self.candidate/'progress.json',ns=(candidate,candidate));return state
 def test_stale_candidate_cannot_complete_research(self):
  state=self.terminal();self.assertFalse(m.candidate_complete(state));stamp=(self.source/'progress.json').stat().st_mtime_ns+1000000000;os.utime(self.candidate/'progress.json',ns=(stamp,stamp));self.assertTrue(m.candidate_complete(state))
 def test_candidate_does_not_complete_while_source_is_running(self):
  state=self.terminal(status='running',candidate_newer=True);self.assertFalse(m.candidate_complete(state))
if __name__=='__main__':unittest.main(verbosity=2)