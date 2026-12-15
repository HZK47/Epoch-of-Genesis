
import contextlib,importlib.util,json,os,sys,tempfile,types,unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
MERGER=Path(os.environ.get('EOG_TEST_SOURCE_ONLY_MERGER',str(ROOT/'tools/agent/modrinth_source_only_merge.py')))
spec=importlib.util.spec_from_file_location('source_only_merge',MERGER)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class SourceOnlyTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name)
  self.source=self.base/'source';self.candidate=self.base/'candidate';self.source.mkdir();self.candidate.mkdir()
  self.state=self.base/'state';self.jar=self.base/'jar';self.jar.mkdir()
  self.patches=[mock.patch.object(m,'ROOT',self.base),mock.patch.object(m,'STATE',self.state),
   mock.patch.object(m,'PROGRESS',self.state/'progress.json'),mock.patch.object(m,'LEDGER',self.state/'processed.json'),
   mock.patch.object(m,'STOP',self.state/'stop.requested'),mock.patch.object(m.watcher,'STATE',self.candidate),
   mock.patch.object(m.watcher,'CAPTURE_STATE',self.source),mock.patch.object(m.jar_coord,'COORD',self.jar),
   mock.patch.object(m.jar_coord,'PROGRESS',self.jar/'progress.json'),mock.patch.object(m.jar_coord,'SCHEDULER_LOCK',self.base/'research-scheduler.lock'),
   mock.patch.object(m.jar_coord,'scheduler_active',return_value=False)]
  for p in self.patches:p.start();self.addCleanup(p.stop)
  self.queue={'schema':'eog-modrinth-source-queue/v1','items':[]}
  self.binding={'schema':'fixture','queue_sha256':'a'*64}
  def put(path,obj):path.write_text(json.dumps(obj),encoding='utf8')
  put(self.source/'queue.json',self.queue);put(self.source/'progress.json',{'status':'queue_exhausted'})
  put(self.candidate/'binding.json',self.binding);put(self.candidate/'progress.json',{'status':'capture_exited_final_scan_complete'})
  ts=(self.source/'progress.json').stat().st_mtime_ns;os.utime(self.candidate/'progress.json',ns=(ts+1000000000,ts+1000000000))
  p=mock.patch.object(m.watcher,'queue_binding',return_value=self.binding);p.start();self.addCleanup(p.stop)
 def test_binding_is_source_only_and_detects_queue_and_progress_changes(self):
  a=m.source_phase_binding();self.assertRegex(a,r'^[a-f0-9]{64}$')
  (self.source/'queue.json').write_text(json.dumps(dict(self.queue,created_at='different')))
  b=m.source_phase_binding();self.assertNotEqual(a,b)
  (self.source/'progress.json').write_text(json.dumps({'status':'stopped'}))
  self.assertIsNone(m.source_phase_binding())
 def test_stale_prior_queue_completion_is_rejected(self):
  queue=self.source/'queue.json';source_progress=self.source/'progress.json';watch_progress=self.candidate/'progress.json'
  prior=source_progress.stat().st_mtime_ns
  os.utime(queue,ns=(prior+1000000000,prior+1000000000))
  os.utime(watch_progress,ns=(prior+2000000000,prior+2000000000))
  self.assertIsNone(m.source_phase_binding())
  os.utime(source_progress,ns=(prior+1000000000,prior+1000000000))
  self.assertIsNotNone(m.source_phase_binding())
 def test_binding_rejects_changed_candidate_queue_identity(self):
  (self.candidate/'binding.json').write_text(json.dumps({'schema':'wrong'}))
  with self.assertRaisesRegex(ValueError,'producer_queue_changed'):m.source_phase_binding()
 def test_unknown_or_pending_jar_checkpoint_blocks_source(self):
  (self.jar/'progress.json').write_text(json.dumps({'pending_transaction':True}))
  self.assertFalse(m.producers_completed())
  (self.jar/'progress.json').write_text('{}')
  with self.assertRaisesRegex(ValueError,'invalid_checkpoint'):m.producers_completed()
 def test_phase_locks_and_no_jar_completion_requirement(self):
  held=[]
  @contextlib.contextmanager
  def lock(path,wait=0):
   held.append(Path(path))
   try:yield
   finally:held.pop()
  @contextlib.contextmanager
  def jarlock():
   held.append(self.jar/'coordinator.lock')
   try:yield
   finally:held.pop()
  def process(frozen,queue_sha,source_sha):
   self.assertEqual(held,[self.state/'worker.lock',self.source/'supervisor.lock',self.candidate/'worker.lock',self.source/'worker.lock',self.jar/'coordinator.lock',self.base/'research-scheduler.lock',self.base/'.cache/agent/nvidia-source-bound/jobs/global-scheduler.lock'])
   self.assertEqual(source_sha,m.source_phase_binding());return 'fixture_finished'
  phase=types.SimpleNamespace(nvidia_orphan_exists=lambda:False)
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m.jar_coord,'coordinator_lock',side_effect=jarlock),mock.patch.object(m,'frozen_candidates',return_value=({},'b'*64)),mock.patch.object(m,'process',side_effect=process),mock.patch.dict(sys.modules,{'github_readme_phase':phase}):
   self.assertEqual(m.run(),'fixture_finished')
  self.assertFalse(held)
 def test_orphan_does_not_enter_processing(self):
  held=[]
  @contextlib.contextmanager
  def lock(path,wait=0):
   held.append(path)
   try:yield
   finally:held.pop()
  @contextlib.contextmanager
  def jarlock():yield
  def sleep(seconds):m.atomic(m.STOP,{'requested':True})
  phase=types.SimpleNamespace(nvidia_orphan_exists=lambda:True)
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m.jar_coord,'coordinator_lock',side_effect=jarlock),mock.patch.object(m.time,'sleep',side_effect=sleep),mock.patch.object(m,'process',side_effect=AssertionError('orphan overlap')),mock.patch.dict(sys.modules,{'github_readme_phase':phase}):
   self.assertEqual(m.run(),'stopped')
  self.assertFalse(held)

if __name__=='__main__':unittest.main()
