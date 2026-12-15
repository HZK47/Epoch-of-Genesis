"""Behavior tests for the cooperative research overlay merge gate."""
import contextlib,hashlib,importlib.util,io,json,os,subprocess,sys,tempfile,threading,time,unittest
from pathlib import Path
from unittest import mock

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('research_index_lock_test',ROOT/'tools/agent/mod_index.py')
index=importlib.util.module_from_spec(spec); spec.loader.exec_module(index)

class ResearchLockTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp'); self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name); self.out=self.root/'out'; self.out.mkdir()
  self.batch=self.root/'batch.jsonl'; self.dest=self.out/index.RESEARCH_FILE
  self.row={'record_id':'manifest:000001','name':'Example','research_list':'manifest','source_link':'','status':'in_progress','attempts':[],'findings':[]}
  self.subject={'record_id':'manifest:000001','name':'Example','research_list':'manifest','list_entry':{'fields':{'Link':''}}}
  self.batch.write_text(json.dumps(self.row)+'\n',encoding='utf-8')
 def test_stale_baseline_rejected_without_write(self):
  with mock.patch.object(index,'OUT',self.out),mock.patch.object(index,'research_subjects',return_value={self.row['record_id']:self.subject}),contextlib.redirect_stdout(io.StringIO()):
   index.merge_research(self.batch,hashlib.sha256(b'').hexdigest())
   original=self.dest.read_bytes()
   with self.assertRaisesRegex(ValueError,'expected baseline'):index.merge_research(self.batch,hashlib.sha256(b'').hexdigest())
   self.assertEqual(self.dest.read_bytes(),original)
   index.merge_research(self.batch,hashlib.sha256(original).hexdigest())
 def test_outside_writer_change_during_merge_is_not_overwritten(self):
  self.dest.write_text(json.dumps(self.row)+'\n',encoding='utf-8'); original=index.read_research
  def read(path,subjects,**kw):
   result=original(path,subjects,**kw)
   if Path(path)==self.batch: self.dest.write_bytes(b'other-writer-data')
   return result
  with mock.patch.object(index,'OUT',self.out),mock.patch.object(index,'research_subjects',return_value={self.row['record_id']:self.subject}),mock.patch.object(index,'read_research',side_effect=read),contextlib.redirect_stdout(io.StringIO()):
   with self.assertRaisesRegex(ValueError,'changed during merge'):index.merge_research(self.batch)
  self.assertEqual(self.dest.read_bytes(),b'other-writer-data')
 def test_build_and_merge_serialize_on_same_research_lock(self):
  started=threading.Event(); release=threading.Event(); merge_done=threading.Event(); failures=[]
  def generate():
   started.set()
   if not release.wait(timeout=5): raise RuntimeError('test release timeout')
   return {},{'output_records':1,'unresolved_references':0}
  def run_build():
   try: index.build(check=True)
   except Exception as exc: failures.append(exc)
  def run_merge():
   try: index.merge_research(self.batch)
   except Exception as exc: failures.append(exc)
   finally: merge_done.set()
  with mock.patch.object(index,'OUT',self.out),mock.patch.object(index,'research_subjects',return_value={self.row['record_id']:self.subject}),mock.patch.object(index,'generate',side_effect=generate),contextlib.redirect_stdout(io.StringIO()):
   build=threading.Thread(target=run_build);merge=threading.Thread(target=run_merge)
   try:
    build.start();self.assertTrue(started.wait(timeout=5));merge.start()
    self.assertFalse(merge_done.wait(timeout=.3),'merge bypassed active build lock')
   finally:
    release.set();build.join(timeout=10);merge.join(timeout=10)
   self.assertFalse(build.is_alive());self.assertFalse(merge.is_alive());self.assertFalse(failures)
   self.assertTrue(merge_done.is_set());self.assertTrue(self.dest.exists())

 def test_separate_process_is_excluded_until_lock_released(self):
  ready=self.root/'ready'; code="import sys,time; from pathlib import Path; sys.path.insert(0,sys.argv[1]); import mod_index\nwith mod_index.research_write_lock(Path(sys.argv[2])):\n Path(sys.argv[3]).write_text('ready'); time.sleep(2)\n"
  proc=subprocess.Popen([sys.executable,'-c',code,str(ROOT/'tools/agent'),str(self.dest),str(ready)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
  try:
   deadline=time.monotonic()+5
   while not ready.exists() and time.monotonic()<deadline and proc.poll() is None: time.sleep(.05)
   self.assertTrue(ready.exists(),'child did not acquire lock')
   with self.assertRaises(TimeoutError):
    with index.research_write_lock(self.dest,timeout=.2): pass
   self.assertEqual(proc.wait(timeout=5),0)
   with index.research_write_lock(self.dest,timeout=1): pass
  finally:
   if proc.poll() is None:
    if os.name=='nt': subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5,check=False)
    else: proc.kill()
    proc.wait(timeout=5)

if __name__=='__main__': unittest.main()
