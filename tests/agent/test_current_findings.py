import contextlib,importlib.util,io,json,os,sys,tempfile,time,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'));MODULE=Path(os.environ.get('EOG_TEST_MOD_CONTEXT',str(ROOT/'tools/agent/mod_context.py')))
spec=importlib.util.spec_from_file_location('current_findings_test',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name);self.owner=self.root/'docs/spec/csv';self.owner.mkdir(parents=True);self.out=self.root/'docs/research';self.out.mkdir(parents=True);self.overlay=self.out/'research-findings.jsonl';self.csv=self.owner/'mod_manifest.csv';self.csv.write_text('Mod,Link\nCreate,https://example.org/create\nOther,https://example.org/other\n',encoding='utf8')
  self.row={'record_id':'manifest:000001','name':'Create','research_list':'manifest','source_link':'https://example.org/create','status':'in_progress','findings':[{'field':'old','summary':'old finding','source_url':'https://example.org/old','scope':'fixture','attempt_id':'one'},{'field':'new','summary':'newly merged evidence','source_url':'https://example.org/new','scope':'fixture','attempt_id':'two'}]}
  self.other={'record_id':'manifest:000002','name':'Other','research_list':'manifest','source_link':'https://example.org/other','findings':[{'summary':'UNRELATED PRIVATE CONTENT'}]};self.write([self.row,self.other])
  for obj,name,value in [(m,'ROOT',self.root),(m,'OWNER_BASE',self.owner),(m.importer,'_guard_evidence_read',lambda rid:contextlib.nullcontext())]:
   p=mock.patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
 def write(self,rows):self.overlay.write_bytes(b''.join((json.dumps(x)+'\n').encode() for x in rows))
 def test_current_overlay_new_evidence_paginates_without_other_rows(self):
  out=m.detail('manifest:000001','current-findings',0,1);self.assertEqual(out['items'][0]['summary'],'old finding');self.assertEqual(out['next_offset'],1)
  out=m.detail('manifest:000001','current-findings',1,1);self.assertEqual(out['items'][0]['summary'],'newly merged evidence');self.assertIsNone(out['next_offset']);self.assertNotIn('UNRELATED PRIVATE CONTENT',json.dumps(out))
 def test_identity_reorder_and_source_change_fail_closed(self):
  self.csv.write_text('Mod,Link\nOther,https://example.org/other\nCreate,https://example.org/create\n')
  with self.assertRaisesRegex(ValueError,'research_identity_mismatch'):m.detail('manifest:000001','current-findings',0,5)
  self.csv.write_text('Mod,Link\nCreate,https://example.org/different\nOther,https://example.org/other\n')
  with self.assertRaisesRegex(ValueError,'research_identity_mismatch'):m.detail('manifest:000001','current-findings',0,5)
 def test_duplicate_record_rejected_and_missing_is_unknown(self):
  self.write([self.row,self.other,self.row])
  with self.assertRaisesRegex(ValueError,'duplicate_research_record'):m.detail('manifest:000001','current-findings',0,5)
  self.write([self.other]);self.assertEqual(m.detail('manifest:000001','current-findings',0,5)['state'],'record_not_present')
 def test_held_record_never_reads_owner_or_overlay(self):
  @contextlib.contextmanager
  def held(rid):raise ValueError('held');yield
  with mock.patch.object(m.importer,'_guard_evidence_read',held),mock.patch.object(m,'current_research_record',side_effect=AssertionError('read forbidden')):
   with self.assertRaisesRegex(ValueError,'held'):m.detail('manifest:000001','current-findings',0,5)
 def test_owner_change_during_scan_rejected(self):
  original=m.current_owner_identity;calls=[]
  def changed(rid):
   result=original(rid);calls.append(1)
   if len(calls)==1:self.csv.write_text('Mod,Link\nOther,https://example.org/other\nCreate,https://example.org/create\n')
   return result
  with mock.patch.object(m,'current_owner_identity',side_effect=changed):
   with self.assertRaisesRegex(ValueError,'owner_list_changed'):m.detail('manifest:000001','current-findings',0,5)
 def test_overlay_replacement_during_scan_detected_or_os_blocked(self):
  replacement=self.out/'replacement';replacement.write_bytes(self.overlay.read_bytes()+b'\n');original=Path.open;attempt=[]
  class Watch:
   def __init__(self,f):self.f=f
   def __enter__(self):return self
   def __exit__(self,*a):self.f.close()
   def fileno(self):return self.f.fileno()
   def readline(self,n):
    result=self.f.readline(n)
    if not attempt:
     try:os.replace(replacement,self_path);attempt.append('replaced')
     except PermissionError:attempt.append('blocked')
    return result
  self_path=self.overlay
  def watched(path,*a,**kw):
   f=original(path,*a,**kw);return Watch(f) if path==self_path else f
  with mock.patch.object(Path,'open',new=watched):
   try:out=m.detail('manifest:000001','current-findings',0,5)
   except ValueError as exc:self.assertEqual(str(exc),'research_file_changed');self.assertEqual(attempt,['replaced'])
   else:self.assertEqual(attempt,['blocked']);self.assertEqual(out['state'],'available')
 def test_file_and_row_bounds_fail_closed(self):
  with mock.patch.object(m,'MAX_RESEARCH_FILE',10):
   with self.assertRaisesRegex(ValueError,'research_file_too_large'):m.detail('manifest:000001','current-findings',0,5)
  with mock.patch.object(m,'MAX_ROW',32):
   with self.assertRaisesRegex(ValueError,'research_row_too_large'):m.detail('manifest:000001','current-findings',0,5)
 def test_buffered_scan_of_large_synthetic_overlay_is_bounded_and_fast(self):
  filler='x'*8192
  with self.overlay.open('wb') as out:
   out.write((json.dumps(self.row)+'\n').encode())
   for i in range(2,2702):out.write((json.dumps({'record_id':'manifest:%06d'%i,'padding':filler})+'\n').encode())
  self.assertGreater(self.overlay.stat().st_size,20*1024*1024)
  original=Path.open;observed=[]
  def checked_open(path,*args,**kwargs):
   f=original(path,*args,**kwargs)
   if path==self.overlay:observed.append(isinstance(f,io.BufferedReader))
   return f
  started=time.monotonic()
  with mock.patch.object(Path,'open',new=checked_open):out=m.detail('manifest:000001','current-findings',0,1)
  elapsed=time.monotonic()-started
  self.assertEqual(observed,[True]);self.assertLess(elapsed,15);self.assertEqual(out['items'][0]['summary'],'old finding')
 def test_main_returns_compact_guarded_current_page(self):
  with mock.patch('sys.argv',['tool','detail','manifest:000001','--section','current-findings','--limit','1']),mock.patch('sys.stdout',new_callable=__import__('io').StringIO) as out:
   self.assertEqual(m.main(),0)
  self.assertEqual(json.loads(out.getvalue())['next_offset'],1);self.assertLessEqual(len(out.getvalue()),m.MAX_OUTPUT)
if __name__=='__main__':unittest.main(verbosity=2)
