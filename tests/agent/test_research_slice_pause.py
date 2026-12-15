"""Offline checks for owner-safe producer slice markers."""
import importlib.util,json,os,sys,tempfile,threading,unittest
from pathlib import Path
from unittest import mock
PROJECT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
STAGE=Path(os.environ.get('EOG_TEST_SLICE_TOOLS',str(PROJECT/'tools/agent')))
sys.path.insert(0,str(PROJECT/'tools/agent'))
def load(name):
 spec=importlib.util.spec_from_file_location('slice_'+name,STAGE/(name+'.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
capture=load('modrinth_capture_queue')
with mock.patch.dict(sys.modules,{'modrinth_capture_queue':capture}):
 candidate=load('modrinth_candidate_queue');supervisor=load('modrinth_capture_supervisor')
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=PROJECT/'.tmp');self.addCleanup(self.t.cleanup);self.state=Path(self.t.name)
  self.pause=self.state/'slice-stop.requested';self.owner=self.state/'stop.requested';self.pause.write_text('{"token":"fixture"}')
 def test_capture_stops_before_item_without_deleting_owner_marker(self):
  q={'items':[{'deferred_reason':'fixture'}]}
  with mock.patch.object(capture,'STATE',self.state),mock.patch.object(capture,'validate_queue'):
   self.assertEqual(capture.work(q,lambda _:self.fail('provider called')),'stopped')
  self.assertTrue(self.pause.exists());self.assertFalse(self.owner.exists())
 def test_candidate_stops_before_build_and_preserves_both_markers(self):
  counts={'attempted':0,'candidate_only':0,'deferred':0}
  with mock.patch.object(candidate,'STATE',self.state),mock.patch.object(capture,'validate_queue'),mock.patch.object(candidate,'snapshot_jobs',return_value=(counts,set(),{})):
   self.assertEqual(candidate.scan({'items':[{'record_id':'manifest:000001','deferred_reason':None}]},lambda _:self.fail('build called')),'stopped')
  self.assertTrue(self.pause.exists());self.assertFalse(self.owner.exists())
 def test_slice_pause_waits_for_live_child_and_commits_result(self):
  self.pause.unlink();ready=self.state/'ready';record=self.state/'record.json';script=self.state/'fake-builder.py'
  rid='manifest:000001';sha='a'*64;manifest='b'*64
  body={'status':'candidate_only','record_id':rid,'research_baseline_sha256':'c'*64,'candidate_sha256':sha,'manifest_sha256':manifest,'candidate':'.cache/agent/modrinth-source-findings/candidates/manifest-000001--'+sha+'.jsonl','manifest':'.cache/agent/modrinth-source-findings/candidates/manifest-000001--'+sha+'--'+manifest+'.json'}
  script.write_text('import json,pathlib,time\npathlib.Path('+repr(str(ready))+').write_text("ready")\ntime.sleep(.5)\nprint(json.dumps('+repr(body)+'))\n',encoding='utf8')
  item={'record_id':rid,'project_id':'AbCd1234','version_id':'AbCd5678','deferred_reason':None};counts={'total':1,'attempted':0,'candidate_only':0,'deferred':0}
  def pause_after_child_starts():
   deadline=time.monotonic()+5
   while not ready.exists() and time.monotonic()<deadline:time.sleep(.02)
   if ready.exists():self.pause.write_text('{"token":"fixture"}')
  thread=threading.Thread(target=pause_after_child_starts);thread.start()
  def store(_,value,__):record.write_text(json.dumps(value));return True
  with mock.patch.object(candidate,'STATE',self.state),mock.patch.object(capture,'validate_queue'),mock.patch.object(candidate,'snapshot_jobs',return_value=(counts,{rid},{})),mock.patch.object(candidate,'guarded_store',side_effect=store):
   result=candidate.scan({'items':[item]},lambda x:candidate.invoke_child(x,script,10))
  thread.join(5);self.assertFalse(thread.is_alive());self.assertTrue(ready.exists());self.assertEqual(result,'stopped')
  saved=json.loads(record.read_text());entry=saved['guarded_work']['builds'][-1]
  self.assertEqual(entry['status'],'done');self.assertEqual(entry['outcome']['status'],'candidate_only');self.assertFalse(self.owner.exists())
 def test_pause_during_started_build_claim_still_commits_one_result(self):
  self.pause.unlink();rid='manifest:000001';record=self.state/'record.json';item={'record_id':rid,'project_id':'AbCd1234','version_id':'AbCd5678','deferred_reason':None};counts={'total':1,'attempted':0,'candidate_only':0,'deferred':0};calls=[]
  def store(_,value,__):
   record.write_text(json.dumps(value));builds=value['guarded_work']['builds']
   if builds and builds[-1]['status']=='started':self.pause.write_text('{"token":"fixture"}')
   return True
  with mock.patch.object(candidate,'STATE',self.state),mock.patch.object(capture,'validate_queue'),mock.patch.object(candidate,'snapshot_jobs',return_value=(counts,{rid},{})),mock.patch.object(candidate,'guarded_store',side_effect=store):
   result=candidate.scan({'items':[item]},lambda _:calls.append('build') or {'status':'candidate_only'})
  self.assertEqual(result,'stopped');self.assertEqual(calls,['build']);builds=json.loads(record.read_text())['guarded_work']['builds'];self.assertEqual(len(builds),1);self.assertEqual(builds[0]['status'],'done');self.assertEqual(builds[0]['outcome']['status'],'candidate_only')
 def test_pause_during_started_refresh_claim_still_commits_result(self):
  for retry in (False,True):
   with self.subTest(retry=retry):
    self.pause.unlink(missing_ok=True);rid='manifest:000001';record=self.state/'record.json';item={'record_id':rid,'project_id':'AbCd1234','version_id':'AbCd5678','deferred_reason':None};counts={'total':1,'attempted':1,'candidate_only':0,'deferred':1};calls=[]
    first={'status':'done','phase':'initial','outcome':{'status':'deferred','reason':'candidate_version_unattested'}}
    checks=[{'status':'done','phase':'refresh_check','outcome':{'status':'deferred','reason':'candidate_version_unattested'}}] if retry else []
    refresh={'status':'done','outcome':{'status':'deferred','reason':'stop_requested'}} if retry else None
    previous={'item':item,'guarded_work':{'schema':'eog-guarded-candidate-work/v1','builds':[first]+checks,'refresh':refresh,'refresh_retry':None}}
    captured=candidate.Eligible();captured.add(rid);key='refresh_retry' if retry else 'refresh'
    def store(_,value,__):
     record.write_text(json.dumps(value));claim=value['guarded_work'][key]
     if claim and claim['status']=='started':self.pause.write_text('{"token":"fixture"}')
     return True
    def do_refresh(_):calls.append('refresh');return {'status':'index_only'}
    with mock.patch.object(candidate,'STATE',self.state),mock.patch.object(capture,'validate_queue'),mock.patch.object(candidate,'snapshot_jobs',return_value=(counts,captured,{rid:previous})),mock.patch.object(candidate,'guarded_store',side_effect=store):
     result=candidate.scan({'items':[item]},lambda _:self.fail('unexpected build'),refresh=do_refresh)
    self.assertEqual(result,'stopped');self.assertEqual(calls,['refresh']);self.assertEqual(json.loads(record.read_text())['guarded_work'][key]['status'],'done')
 def test_owner_stop_still_cancels_a_live_child(self):
  self.pause.unlink();ready=self.state/'ready';script=self.state/'fake-slow.py'
  script.write_text('import pathlib,time\npathlib.Path('+repr(str(ready))+').write_text("ready")\ntime.sleep(10)\n',encoding='utf8')
  item={'record_id':'manifest:000001','project_id':'AbCd1234','version_id':'AbCd5678'}
  def owner_stop():
   deadline=time.monotonic()+5
   while not ready.exists() and time.monotonic()<deadline:time.sleep(.02)
   if ready.exists():self.owner.write_text('{"owner":true}')
  thread=threading.Thread(target=owner_stop);thread.start();started=time.monotonic()
  with mock.patch.object(candidate,'STATE',self.state):outcome=candidate.invoke_child(item,script,15)
  thread.join(5);self.assertTrue(ready.exists());self.assertEqual(outcome,{'status':'deferred','reason':'stop_requested'});self.assertLess(time.monotonic()-started,8);self.assertTrue(self.owner.exists())
 def test_supervisor_observes_slice_pause_without_clearing_owner_stop(self):
  with mock.patch.object(supervisor,'STATE',self.state),mock.patch.object(supervisor,'STOP',self.owner):
   self.assertFalse(supervisor.wait_cooldown({'not_before_epoch':time.time()+10,'queue_sha256':'unused'}))
  self.assertFalse(self.owner.exists());self.assertTrue(self.pause.exists())
import time
if __name__=='__main__':unittest.main(verbosity=2)