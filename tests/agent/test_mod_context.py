import contextlib,hashlib,importlib.util,io,json,os,sys,tempfile,threading,time,types,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'));MODULE=Path(os.environ.get('EOG_TEST_MOD_CONTEXT',str(ROOT/'tools/agent/mod_context.py')))
spec=importlib.util.spec_from_file_location('mod_context',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
REAL_GUARD=m.importer._guard_evidence_read
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);owner=Path(self.tmp.name)/'owner';owner.mkdir();self.owner=owner
  files={'mod_manifest.csv':'Mod,Link\nCreate,https://example.org/mod\nCreate Extra,https://example.org/mod\nSome Create,https://example.org/mod\n','mods_excluded.csv':'Mod,Link\n','mods_reserve.csv':'Mod,Link\n','atlas_mods.csv':'Mod,Link,What it does (summary),Side\nCreate,https://example.org/mod,Fixture,Both\n','atlas_dependencies.csv':'Mod,Depends on,In pack,Type\nCreate,Library,Yes,required\n','atlas_connections.csv':'Mod A,Mod B,Kind\nCreate,Other,compatibility\n','requirements.csv':'Mods involved,Requirement\n','config_changes.csv':'Mod,Change\n'}
  for name,text in files.items():(owner/name).write_text(text,encoding='utf8')
  p=mock.patch.object(m,'OWNER_BASE',owner);p.start();self.addCleanup(p.stop)
  p=mock.patch.object(m.importer,'_guard_evidence_read',lambda rid:contextlib.nullcontext());p.start();self.addCleanup(p.stop)
 def test_exact_and_partial_paginate(self):
  first=m.search('create',0,1);self.assertEqual([r['name'] for r in first['matches']],['Create']);self.assertEqual(first['next_offset'],1)
  self.assertEqual(len(m.search('create',0,10,True)['matches']),1);self.assertEqual(m.search('manifest:000002',0,2)['matches'][0]['name'],'Create Extra')
 def test_search_never_opens_mixed_research_index(self):
  original=Path.open
  def only_owner(path,*args,**kwargs):
   if not path.is_relative_to(self.owner):raise AssertionError('mixed research read')
   return original(path,*args,**kwargs)
  with mock.patch.object(m.importer,'_guard_evidence_read',side_effect=AssertionError('unexpected guard')),mock.patch.object(Path,'open',new=only_owner):
   found=m.search('manifest:000001',0,5)
  self.assertEqual(found['matches'][0]['name'],'Create');self.assertNotIn('research_status',found['matches'][0])
 def test_owner_sections_preserve_source_and_join_rules(self):
  dep=m.detail('manifest:000001','dependencies',0,5);self.assertEqual(dep['items'][0]['fields']['Depends on'],'Library');self.assertTrue(dep['items'][0]['source']['path'].endswith('atlas_dependencies.csv'))
  conn=m.detail('manifest:000001','compatibility',0,5);self.assertEqual(conn['items'][0]['fields']['Mod B'],'Other')
  with (self.owner/'mod_manifest.csv').open('a',encoding='utf8') as f:f.write('Create,https://example.org/other\n')
  self.assertEqual(m.detail('manifest:000001','dependencies',0,5)['items'],[])
 def test_held_detail_stops_before_owner_or_capture_read(self):
  @contextlib.contextmanager
  def denied(rid):raise ValueError('rights held');yield
  with mock.patch.object(m.importer,'_guard_evidence_read',denied),mock.patch.object(m,'owner_rows',side_effect=AssertionError('must not read')):
   with self.assertRaisesRegex(ValueError,'rights held'):m.detail('manifest:000001','evidence',0,5)
 def test_static_uses_guarded_lookup_and_compacts(self):
  value={'artifact_sha256':'a'*64,'artifact_source_url':'https://example.org/jar','report_sha256':'b'*64,'report_project_path':'.cache/report.json','static':{'class_scan':{'scanned':9,'skipped_due_to_limits':1},'unrelated':'x'*5000}}
  with mock.patch.dict(sys.modules,{'static_evidence_lookup':types.SimpleNamespace(lookup=lambda rid:[value])}):result=m.detail('manifest:000001','static',0,5)
  self.assertEqual(result['items'][0]['class_scan']['skipped_due_to_limits'],1);self.assertNotIn('unrelated',json.dumps(result))
 def test_missing_and_page_are_explicit(self):
  self.assertEqual(m.detail('manifest:999999','summary',0,5)['state'],'not_found')
  self.assertEqual(m.detail('manifest:000001','dependencies',1,5)['state'],'unknown_or_no_more_items')
 def test_owner_limits_and_invalid_page(self):
  with mock.patch.object(m,'MAX_OWNER_FILE',1):
   with self.assertRaisesRegex(ValueError,'unsafe_owner_list'):m.search('x',0,1)
  with mock.patch('sys.argv',['tool','search','a','--limit','1000']):self.assertEqual(m.main(),2)
 def write_fixture_owner_stamps(self,base):
  owner=base/'docs/spec/csv';owner.mkdir(parents=True,exist_ok=True)
  for _,name in m.OWNER_LISTS:(owner/name).write_text('Mod,Link\nFixture,https://example.org\n')
  with mock.patch.object(m,'ROOT',base):return m.input_stamps()
 def test_findings_seek_only_requested_record_and_reject_stale(self):
  base=Path(self.tmp.name);index=base/'mod-index.jsonl';cache=base/'.cache/agent';cache.mkdir(parents=True)
  held=json.dumps({'record_id':'manifest:000002','fresh_research':{'findings':[{'summary':'HELD SECRET'}]}}).encode()+b'\n'
  wanted=json.dumps({'record_id':'manifest:000001','fresh_research':{'findings':[{'field':'feature','summary':'allowed','source_url':'https://example.org'}]}}).encode()+b'\n'
  index.write_bytes(held+wanted);st=index.stat();entry={'offset':len(held),'length':len(wanted),'sha256':hashlib.sha256(wanted).hexdigest()}
  side={'schema':'eog-mod-index-offsets/v1','index_sha256':hashlib.sha256(held+wanted).hexdigest(),'index_size':st.st_size,'index_mtime_ns':st.st_mtime_ns,'index_inode':st.st_ino,'entries':{'manifest:000001':entry}}
  side['input_stamps']=self.write_fixture_owner_stamps(base)
  (cache/'mod-index-offsets.json').write_text(json.dumps(side))
  with mock.patch.object(m,'ROOT',base),mock.patch.object(m,'INDEX',index):
   original_open=Path.open;reads=[]
   class Watched:
    def __init__(self,f):self.f=f
    def __enter__(self):return self
    def __exit__(self,*args):self.f.close()
    def fileno(self):return self.f.fileno()
    def seek(self,*args):return self.f.seek(*args)
    def read(self,n):reads.append((self.f.tell(),n));return self.f.read(n)
   def safe_open(path,*args,**kwargs):
    f=original_open(path,*args,**kwargs)
    return Watched(f) if path==index else f
   with mock.patch.object(Path,'open',new=safe_open):
    out=m.detail('manifest:000001','findings',0,5)
   self.assertEqual(reads,[(len(held),len(wanted))]);self.assertEqual(out['items'][0]['summary'],'allowed');self.assertNotIn('HELD SECRET',json.dumps(out))
   entry['sha256']='0'*64;(cache/'mod-index-offsets.json').write_text(json.dumps(side))
   with self.assertRaisesRegex(ValueError,'record_hash_mismatch'):m.detail('manifest:000001','findings',0,5)
 def test_index_replacement_during_target_read_is_rejected(self):
  base=Path(self.tmp.name);index=base/'index.jsonl';cache=base/'.cache/agent';cache.mkdir(parents=True)
  old=json.dumps({'record_id':'manifest:000001','fresh_research':{'findings':[]}}).encode()+b'\n';index.write_bytes(old);st=index.stat()
  side={'schema':'eog-mod-index-offsets/v1','index_sha256':hashlib.sha256(old).hexdigest(),'index_size':st.st_size,'index_mtime_ns':st.st_mtime_ns,'index_inode':st.st_ino,'entries':{'manifest:000001':{'offset':0,'length':len(old),'sha256':hashlib.sha256(old).hexdigest()}}}
  side['input_stamps']=self.write_fixture_owner_stamps(base)
  (cache/'mod-index-offsets.json').write_text(json.dumps(side));replacement=base/'new.jsonl';replacement.write_bytes(old.replace(b'000001',b'000002'))
  original=Path.open;changed=[]
  class Watched:
   def __init__(self,f):self.f=f
   def __enter__(self):return self
   def __exit__(self,*args):self.f.close()
   def fileno(self):return self.f.fileno()
   def seek(self,*args):return self.f.seek(*args)
   def read(self,n):
    value=self.f.read(n)
    try:os.replace(replacement,index);changed.append('replaced')
    except PermissionError:changed.append('blocked')
    return value
  def open_file(path,*args,**kwargs):
   f=original(path,*args,**kwargs)
   return Watched(f) if path==index else f
  with mock.patch.object(m,'ROOT',base),mock.patch.object(m,'INDEX',index),mock.patch.object(Path,'open',new=open_file):
   if os.name=='nt':
    try:result=m.detail('manifest:000001','findings',0,5)
    except ValueError as exc:self.assertEqual(str(exc),'index_changed');self.assertEqual(changed,['replaced'])
    else:self.assertEqual(changed,['blocked']);self.assertEqual(result['items'],[])
   else:
    with self.assertRaisesRegex(ValueError,'index_changed'):m.detail('manifest:000001','findings',0,5)
 def test_findings_hold_blocks_before_offset_or_index_open(self):
  @contextlib.contextmanager
  def denied(rid):raise ValueError('rights held');yield
  with mock.patch.object(m.importer,'_guard_evidence_read',denied),mock.patch.object(m,'indexed_record',side_effect=AssertionError('read forbidden')):
   with self.assertRaisesRegex(ValueError,'rights held'):m.detail('manifest:000001','findings',0,5)
 def test_transient_timeout_retries_once_with_sleep(self):
  with mock.patch('sys.argv',['tool','detail','manifest:000001','--section','findings']),mock.patch.object(m,'detail',side_effect=[TimeoutError('private'),{'state':'available'}]) as detail,mock.patch.object(m.time,'sleep') as sleep,mock.patch('sys.stdout',new_callable=io.StringIO) as out:
   self.assertEqual(m.main(),0)
  self.assertEqual(detail.call_count,2);sleep.assert_called_once_with(1);self.assertEqual(json.loads(out.getvalue()),{'state':'available'})
 def test_busy_after_retry_is_explicit_and_sanitized(self):
  with mock.patch('sys.argv',['tool','detail','manifest:000001']),mock.patch.object(m,'detail',side_effect=TimeoutError('private details')) as detail,mock.patch.object(m.time,'sleep'),mock.patch('sys.stdout',new_callable=io.StringIO) as out:
   self.assertEqual(m.main(),2)
  self.assertEqual(detail.call_count,2);self.assertEqual(json.loads(out.getvalue()),{'state':'unavailable','reason':'rights_or_resource_busy','retryable':True})
 def test_rights_hold_never_retries_or_leaks(self):
  with mock.patch('sys.argv',['tool','detail','manifest:000001']),mock.patch.object(m,'detail',side_effect=RuntimeError('result_not_rights_allowed')) as detail,mock.patch.object(m.time,'sleep') as sleep,mock.patch('sys.stdout',new_callable=io.StringIO) as out:
   self.assertEqual(m.main(),2)
  self.assertEqual(detail.call_count,1);sleep.assert_not_called();self.assertEqual(json.loads(out.getvalue())['reason'],'rights_held_or_unverified')
 @unittest.skipUnless(os.name=='nt','Windows rights gate')
 def test_real_gate_waits_then_reads_only_after_release(self):
  import nemotron_rights_state_gate as state
  import nemotron_rights_prefilter as rights
  import nvidia_mcp
  lock=Path(self.tmp.name)/'rights.lock';started=threading.Event();done=threading.Event();out=[];errors=[]
  @contextlib.contextmanager
  def metadata(root):
   yield {'statuses':{'manifest:000001':'allowed'}}
  def run():
   started.set()
   try:out.append(m.detail('manifest:000001','findings',0,5))
   except Exception as exc:errors.append(exc)
   finally:done.set()
  with mock.patch.object(m.importer,'_guard_evidence_read',REAL_GUARD),mock.patch.object(state,'PATH',lock),mock.patch.object(rights,'guarded_metadata',side_effect=metadata),mock.patch.object(rights,'check_unchanged'),mock.patch.object(m,'indexed_record',return_value=({'fresh_research':{'findings':[]}},'unknown_legacy_sidecar')):
   with nvidia_mcp.file_lock(lock,wait=0):
    worker=threading.Thread(target=run);worker.start();self.assertTrue(started.wait(2));self.assertFalse(done.wait(.4))
   worker.join(10);self.assertFalse(worker.is_alive())
  self.assertFalse(errors);self.assertEqual(out[0]['state'],'unknown_or_no_more_items')
 def test_main_hard_output_limit(self):
  with mock.patch.object(m,'search',return_value={'data':'x'*(m.MAX_OUTPUT+1)}),mock.patch('sys.argv',['tool','search','a']):self.assertEqual(m.main(),2)
 def test_findings_reports_overlay_change_without_reading_other_records(self):
  base=Path(self.tmp.name);index=base/'mod-index.jsonl';cache=base/'.cache/agent';cache.mkdir(parents=True)
  overlay=base/'docs/research/research-findings.jsonl';overlay.parent.mkdir(parents=True);overlay.write_text('old fixture')
  wanted=json.dumps({'record_id':'manifest:000001','fresh_research':{'findings':[{'summary':'old finding'}]}}).encode()+b'\n';index.write_bytes(wanted);st=index.stat()
  side={'schema':'eog-mod-index-offsets/v1','index_sha256':hashlib.sha256(wanted).hexdigest(),'index_size':st.st_size,'index_mtime_ns':st.st_mtime_ns,'index_inode':st.st_ino,'entries':{'manifest:000001':{'offset':0,'length':len(wanted),'sha256':hashlib.sha256(wanted).hexdigest()}}}
  self.write_fixture_owner_stamps(base)
  with mock.patch.object(m,'ROOT',base),mock.patch.object(m,'INDEX',index):
   side['input_stamps']=m.input_stamps();(cache/'mod-index-offsets.json').write_text(json.dumps(side))
   before=m.detail('manifest:000001','findings',0,5);self.assertEqual(before['index_input_freshness'],'inputs_current')
   overlay.write_text('new fixture evidence')
   after=m.detail('manifest:000001','findings',0,5);self.assertEqual(after['index_input_freshness'],'inputs_changed');self.assertEqual(after['items'][0]['summary'],'old finding')
   del side['input_stamps'];(cache/'mod-index-offsets.json').write_text(json.dumps(side))
   with self.assertRaisesRegex(m.IndexFreshnessError,'index_freshness_unknown_rebuild_offsets'):m.detail('manifest:000001','findings',0,5)
 def test_change_during_index_read_reports_changed(self):
  base=Path(self.tmp.name);index=base/'mod-index.jsonl';cache=base/'.cache/agent';cache.mkdir(parents=True)
  wanted=json.dumps({'record_id':'manifest:000001','fresh_research':{'findings':[]}}).encode()+b'\n';index.write_bytes(wanted);st=index.stat()
  side={'schema':'eog-mod-index-offsets/v1','index_sha256':hashlib.sha256(wanted).hexdigest(),'index_size':st.st_size,'index_mtime_ns':st.st_mtime_ns,'index_inode':st.st_ino,'entries':{'manifest:000001':{'offset':0,'length':len(wanted),'sha256':hashlib.sha256(wanted).hexdigest()}}}
  stamps=self.write_fixture_owner_stamps(base);side['input_stamps']=stamps;changed={**stamps,'docs/research/research-findings.jsonl':[1,2,3,4]}
  (cache/'mod-index-offsets.json').write_text(json.dumps(side))
  with mock.patch.object(m,'ROOT',base),mock.patch.object(m,'INDEX',index),mock.patch.object(m,'input_stamps',side_effect=[stamps,changed]):
   self.assertEqual(m.detail('manifest:000001','findings',0,5)['index_input_freshness'],'inputs_changed')
 def test_changed_owner_identity_blocks_before_index_open(self):
  base=Path(self.tmp.name);index=base/'mod-index.jsonl';cache=base/'.cache/agent';cache.mkdir(parents=True)
  stamps=self.write_fixture_owner_stamps(base);old={'schema':'eog-mod-index-offsets/v1','index_sha256':'a'*64,'index_size':0,'index_mtime_ns':0,'index_inode':0,'entries':{},'input_stamps':stamps}
  (cache/'mod-index-offsets.json').write_text(json.dumps(old));(base/'docs/spec/csv/mod_manifest.csv').write_text('Mod,Link\nDifferent,https://example.org\n')
  real_open=Path.open
  def checked_open(path,*a,**kw):
   if path==index:raise AssertionError('stale identity index must not be opened')
   return real_open(path,*a,**kw)
  with mock.patch.object(m,'ROOT',base),mock.patch.object(m,'INDEX',index),mock.patch.object(Path,'open',checked_open):
   with self.assertRaisesRegex(m.IndexFreshnessError,'index_owner_identity_stale'):m.detail('manifest:000001','findings',0,5)
 def test_owner_atomic_replacement_during_row_read_blocks_output(self):
  base=Path(self.tmp.name);index=base/'mod-index.jsonl';cache=base/'.cache/agent';cache.mkdir(parents=True)
  wanted=json.dumps({'record_id':'manifest:000001','fresh_research':{'findings':[{'summary':'old subject'}]}}).encode()+b'\n';index.write_bytes(wanted);st=index.stat()
  stamps=self.write_fixture_owner_stamps(base);side={'schema':'eog-mod-index-offsets/v1','index_sha256':hashlib.sha256(wanted).hexdigest(),'index_size':st.st_size,'index_mtime_ns':st.st_mtime_ns,'index_inode':st.st_ino,'entries':{'manifest:000001':{'offset':0,'length':len(wanted),'sha256':hashlib.sha256(wanted).hexdigest()}},'input_stamps':stamps}
  (cache/'mod-index-offsets.json').write_text(json.dumps(side));owner=base/'docs/spec/csv/mod_manifest.csv';replacement=owner.with_name('replacement.csv');replacement.write_text('Mod,Link\nDifferent,https://example.org\n')
  original=Path.open;did_replace=[]
  class Watched:
   def __init__(self,f):self.f=f
   def __enter__(self):return self
   def __exit__(self,*args):self.f.close()
   def fileno(self):return self.f.fileno()
   def seek(self,*args):return self.f.seek(*args)
   def read(self,n):
    result=self.f.read(n);os.replace(replacement,owner);did_replace.append(True);return result
  def watched_open(path,*args,**kwargs):
   f=original(path,*args,**kwargs);return Watched(f) if path==index else f
  with mock.patch.object(m,'ROOT',base),mock.patch.object(m,'INDEX',index),mock.patch.object(Path,'open',new=watched_open):
   with self.assertRaisesRegex(m.IndexFreshnessError,'index_owner_identity_stale'):m.detail('manifest:000001','findings',0,5)
  self.assertEqual(did_replace,[True])
 def test_cli_freshness_error_is_explicit(self):
  with mock.patch('sys.argv',['tool','detail','manifest:000001','--section','findings']),mock.patch.object(m,'detail',side_effect=m.IndexFreshnessError('index_owner_identity_stale')),mock.patch('sys.stdout',new_callable=io.StringIO) as out:
   self.assertEqual(m.main(),2)
  self.assertEqual(json.loads(out.getvalue()),{'state':'unavailable','reason':'index_owner_identity_stale','retryable':False})
if __name__=='__main__':unittest.main(verbosity=2)