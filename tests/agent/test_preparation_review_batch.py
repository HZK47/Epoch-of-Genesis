import contextlib,importlib.util,json,os,sys,tempfile,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
MODULE=Path(os.environ.get('EOG_TEST_PREP_BATCH',str(ROOT/'tools/agent/preparation_review_batch.py')))
spec=importlib.util.spec_from_file_location('prep_batch_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
REAL_LOCK=m.bridge.file_lock
class BatchTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(prefix='prep-batch-test-',dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
  self.src=self.root/'skills/demo/SKILL.md';self.src.parent.mkdir(parents=True);self.src.write_text('first line\nsecond line\n',encoding='utf8')
  self.config=self.root/'checklist.json';self.config.write_text(json.dumps({'schema':'eog-preparation-batch-checklist/v1','entries':[{'path':'skills/demo/SKILL.md','check':'Review evidence and integration.'}]}))
  self.state=self.root/'state';self.state.mkdir()
  self.stack=contextlib.ExitStack();self.addCleanup(self.stack.close)
  for obj,name,value in ((m,'ROOT',self.root),(m,'CHECKLIST',self.config),(m,'STATE',self.state),(m.prep,'ROOT',self.root)):
   self.stack.enter_context(mock.patch.object(obj,name,value))
  self.stack.enter_context(mock.patch.object(m.prep.artifact_rights,'load_current_policy',return_value={'sha256':set()}))
  self.stack.enter_context(mock.patch.object(m.prep.artifact_rights,'assert_named_path_allowed'))
  self.stack.enter_context(mock.patch.object(m.prep.snapshot,'open_checked',side_effect=lambda p,root:p.open('rb')))
  self.stack.enter_context(mock.patch.object(m.bridge,'file_lock',side_effect=lambda *a,**k:contextlib.nullcontext()))
 def plan(self):
  ident,plan=m.make_plan();m.write_plan(ident,plan);return ident,plan
 def fake(self,task,keys,**callbacks):
  self.assertEqual((task['reasoning_effort'],task['max_tokens']),('none',2048));self.assertEqual(keys,['synthetic'])
  callbacks['attempt_guard']('before_reservation',0);callbacks['attempt_reserve']('reserve',0);callbacks['attempt_guard']('before_request',0);callbacks['attempt_guard']('after_request',0)
  return {'ok':True,'finish_reason':'stop','content':'Unverified: check line 1.'}
 def test_all_text_is_numbered_and_overlapping_with_long_line(self):
  text='\n'.join(['a'*3000 for _ in range(9)]+['b'*9001,'end'])
  chunks=m.windows(text);self.assertGreater(len(chunks),2)
  for n in range(1,12):self.assertTrue(any(f'{n}.1/' in w for w in chunks),n)
  self.assertTrue(any('10.4/4:' in w for w in chunks))
  self.assertTrue(any(set(a.splitlines())&set(b.splitlines()) for a,b in zip(chunks,chunks[1:])))
 def test_cache_resumes_without_new_calls_and_preserves_budget(self):
  ident,plan=self.plan();self.assertEqual(m.execute(ident,0,query=self.fake,keys=['synthetic'])['status'],'complete')
  self.assertEqual(m.execute(ident,0,query=lambda *a,**k:self.fail('unexpected request'),keys=[])['status'],'cached')
  task=plan['tasks'][0];value=json.loads((self.state/'attempts'/(task['request_id']+'.json')).read_text());self.assertEqual(value['attempts'],1)
  self.assertIn('Unverified',m.cached(plan,0)['content'])
 def test_ordered_failover_reserves_each_actual_attempt(self):
  import io,urllib.error
  ident,plan=self.plan();seen=[]
  class Response:
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,n):return json.dumps({'choices':[{'message':{'content':'Unverified fixture.'},'finish_reason':'stop'}]}).encode()
  def fake_open(request,key,before_send,timeout=90):
   before_send();seen.append(key)
   if key=='first':raise urllib.error.HTTPError(m.bridge.URL,401,'fixture',{},None)
   return Response()
  with mock.patch.object(m.bridge,'metered_open',side_effect=fake_open),mock.patch.object(m.bridge,'agent_lease',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m.bridge,'request_slot',side_effect=lambda:contextlib.nullcontext()):
   result=m.execute(ident,0,query=m.bridge.query,keys=['first','second'])
  self.assertEqual(result['status'],'complete');self.assertEqual(seen,['first','second'])
  rid=plan['tasks'][0]['request_id'];self.assertEqual(json.loads((self.state/'attempts'/(rid+'.json')).read_text())['attempts'],2)
 def test_source_change_blocks_before_reservation(self):
  ident,plan=self.plan();self.src.write_text('changed',encoding='utf8')
  with self.assertRaisesRegex(ValueError,'source_changed'):m.execute(ident,0,query=lambda *a,**k:self.fail('must not send'),keys=[])
  self.assertFalse((self.state/'attempts').exists())
 def test_three_reservations_are_durable_and_cannot_reset(self):
  ident,plan=self.plan();rid=plan['tasks'][0]['request_id']
  for _ in range(3):m.reserve(ident,plan,rid)
  with self.assertRaisesRegex(ValueError,'budget_exhausted'):m.reserve(ident,plan,rid)
  self.assertEqual(json.loads((self.state/'attempts'/(rid+'.json')).read_text())['attempts'],3)
 def test_invalid_output_and_truncation_never_cache(self):
  ident,plan=self.plan()
  for value in ({'ok':True,'finish_reason':'length','content':'partial'},{'ok':True,'finish_reason':'stop','content':''}):
   self.assertEqual(m.execute(ident,0,query=lambda *a,**k:value,keys=[])['status'],'deferred')
  self.assertFalse(m.cache_path(plan['tasks'][0]['request_id']).exists())
 def test_live_disabled_before_provider_query(self):
  ident,_=self.plan()
  with mock.patch.object(m,'LIVE_ENABLED',False),mock.patch.object(m.bridge,'query',side_effect=AssertionError('provider called')):
   with self.assertRaisesRegex(RuntimeError,'live_batch_not_enabled'):m.execute(ident,0)
   with self.assertRaisesRegex(RuntimeError,'live_batch_not_enabled'):m.run_batch(ident)
 def test_worker_success_without_cache_never_marks_complete(self):
  ident,_=self.plan()
  with mock.patch.object(m,'LIVE_ENABLED',True),mock.patch.object(m.bridge,'BRIDGE_LIMITS_CONTRACT','eog-nvidia-actual-starts/v2',create=True),mock.patch.object(m.bridge,'BRIDGE_REASONING_CONTRACT','eog-nvidia-task-reasoning/v1',create=True),mock.patch.object(m.bridge,'MODEL',m.MODEL):
   report=m.run_batch(ident,launch=lambda plan,i,limit:{'index':i,'status':'complete'})
  self.assertFalse(report['all_responses_collected']);self.assertEqual(report['statuses']['0'],'deferred')
 def test_unsafe_names_and_duplicate_checklist_rejected(self):
  for name in ('../private.txt','.cache/private.txt','tools/../secret.py','C:/outside.txt','.claude/settings.local.json'):
   with self.subTest(name=name),self.assertRaises(ValueError):m.allowed_name(name)
  self.config.write_text('{"schema":"x","schema":"x","entries":[]}')
  with self.assertRaisesRegex(ValueError,'duplicate_json_key'):m.checklist()
 def test_worker_lease_requires_live_parent_and_held_batch_lock(self):
  ident,_=self.plan();token='a'*64;tokenhash=m.sha(token.encode('ascii'));lease=self.state/'leases'/(tokenhash+'.json')
  m.prep.atomic(lease,{'schema':'eog-preparation-worker-lease/v1','token_sha256':tokenhash,'plan_id':ident,'index':0,'attempt_limit':3,'parent_pid':123,'parent_created':456})
  with mock.patch.object(m.source_child,'parent_process_live',return_value=False):
   with self.assertRaisesRegex(ValueError,'invalid_worker_parent'):m.verify_worker_lease(token,ident,0)
  with mock.patch.object(m.source_child,'parent_process_live',return_value=True):
   with self.assertRaisesRegex(ValueError,'batch_lock_not_held'):m.verify_worker_lease(token,ident,0)
   with mock.patch.object(m.bridge,'file_lock',side_effect=TimeoutError):self.assertTrue(m.verify_worker_lease(token,ident,0))
  with self.assertRaisesRegex(ValueError,'invalid_worker_lease'):m.verify_worker_lease('invalid',ident,0)
 @unittest.skipUnless(os.name=='nt','Windows Job and real parent lease fixture')
 def test_real_job_private_stdin_lease_and_fake_provider(self):
  import re
  fixture=self.root/'synthetic-batch-worker.py';source=MODULE.read_text(encoding='utf8')
  source,count=re.subn(r'(?m)^LIVE_ENABLED=(?:True|False)$','LIVE_ENABLED=True',source)
  self.assertEqual(count,1,'unexpected worker enablement declaration')
  fake=("\nif __name__=='__main__':\n"
   " import socket\n"
   " def denied(*a,**k): raise AssertionError('network disabled')\n"
   " socket.socket.connect=denied\n"
   " ROOT=Path("+repr(str(self.root))+");STATE=ROOT/'state';CHECKLIST=ROOT/'checklist.json';prep.ROOT=ROOT\n"
   " prep.artifact_rights.load_current_policy=lambda:{'sha256':set()}\n"
   " prep.artifact_rights.assert_named_path_allowed=lambda *a:None\n"
   " prep.snapshot.open_checked=lambda p,root:p.open('rb')\n"
   " bridge.settings=lambda:['synthetic']\n"
   " def fake_query(task,keys,**cb):\n"
   "  cb['attempt_guard']('before_reservation',0);cb['attempt_reserve']('reserve',0);cb['attempt_guard']('before_request',0);cb['attempt_guard']('after_request',0)\n"
   "  return {'ok':True,'finish_reason':'stop','content':'Unverified fixture.'}\n"
   " bridge.query=fake_query\n")
  anchor="\nif __name__=='__main__':\n"
  self.assertEqual(source.count(anchor),1);fixture.write_text(source.replace(anchor,fake+anchor),encoding='utf8');self.addCleanup(fixture.unlink,missing_ok=True)
  ident,plan=self.plan()
  with mock.patch.object(m,'LIVE_ENABLED',True),mock.patch.object(m,'__file__',str(fixture)),mock.patch.object(m.bridge,'file_lock',side_effect=REAL_LOCK):
   report=m.run_batch(ident,limit=4)
  self.assertTrue(report['all_responses_collected'],report);self.assertEqual(report['statuses']['0'],'complete')
  self.assertEqual(json.loads((self.state/'attempts'/(plan['tasks'][0]['request_id']+'.json')).read_text())['attempts'],1)
  self.assertEqual(list((self.state/'leases').glob('*.json')),[])
  import subprocess
  payload=json.dumps({'plan_id':ident,'index':0,'attempt_limit':3,'token':'a'*64}).encode()
  direct=subprocess.run([sys.executable,str(fixture),'--worker'],input=payload,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10)
  self.assertNotEqual(direct.returncode,0);self.assertNotIn(b'Unverified fixture.',direct.stdout)
 def test_exhausted_window_is_deferred_and_later_window_runs(self):
  self.src.write_text('x'*30000,encoding='utf8');ident,plan=self.plan();self.assertGreater(len(plan['tasks']),1)
  first=plan['tasks'][0]['request_id']
  for _ in range(3):m.reserve(ident,plan,first)
  invoked=[]
  def launch(plan_id,index,limit):
   invoked.append(index);return m.execute(plan_id,index,query=self.fake,keys=['synthetic'],attempt_limit=limit)
  with mock.patch.object(m,'LIVE_ENABLED',True),mock.patch.object(m.bridge,'BRIDGE_LIMITS_CONTRACT','eog-nvidia-actual-starts/v2',create=True),mock.patch.object(m.bridge,'BRIDGE_REASONING_CONTRACT','eog-nvidia-task-reasoning/v1',create=True),mock.patch.object(m.bridge,'MODEL',m.MODEL):
   report=m.run_batch(ident,limit=1,launch=launch)
  self.assertEqual(invoked,[1]);self.assertEqual(report['statuses']['0'],'deferred');self.assertEqual(report['reasons']['0'],'budget_exhausted')
  self.assertEqual(report['statuses']['1'],'complete');self.assertFalse(report['all_responses_collected'])
  self.assertEqual(json.loads((self.state/'attempts'/(first+'.json')).read_text())['attempts'],3)
 def test_provider_failures_are_allowlisted_and_do_not_leak_raw_text(self):
  ident,_=self.plan()
  response={'ok':False,'error_code':'NVIDIA_ALL_KEYS_FAILED','failure_reasons':['connection or timeout','HTTP 429','SENTINEL_PRIVATE_MODEL_OUTPUT']}
  result=m.execute(ident,0,query=lambda *a,**k:response,keys=[])
  self.assertEqual(result['reason'],'provider_attempts_failed')
  self.assertEqual(result['provider_failures'],['provider_connection_or_timeout','provider_http_429','provider_failure_unknown'])
  self.assertNotIn('SENTINEL_PRIVATE',json.dumps(result))
 def test_truncated_and_empty_provider_outputs_have_distinct_reasons(self):
  ident,_=self.plan()
  for response,want in (({'ok':True,'finish_reason':'length','content':'partial'},'provider_output_truncated'),({'ok':True,'finish_reason':'stop','content':''},'provider_empty_output')):
   with self.subTest(want=want):self.assertEqual(m.execute(ident,0,query=lambda *a,**k:response,keys=[])['reason'],want)
 def test_changed_source_during_guard_is_sanitized_and_no_reservation(self):
  ident,_=self.plan()
  def fake(task,keys,**callbacks):
   self.src.write_text('changed during request',encoding='utf8')
   try:callbacks['attempt_guard']('before_reservation',0)
   except Exception:raise m.bridge.GuardedAttemptAbort('SENTINEL_SECRET_DETAIL')
  result=m.execute(ident,0,query=fake,keys=[])
  self.assertEqual(result['reason'],'source_or_checklist_changed');self.assertNotIn('SENTINEL',json.dumps(result));self.assertFalse((self.state/'attempts').exists())
 @unittest.skipUnless(os.name=='nt','Windows Job fixture')
 def test_worker_failure_categories_reach_progress_without_secrets(self):
  import re
  fixture=self.root/'synthetic-diagnostic-worker.py';source=MODULE.read_text(encoding='utf8')
  source,count=re.subn(r'(?m)^LIVE_ENABLED=(?:True|False)$','LIVE_ENABLED=True',source);self.assertEqual(count,1)
  fake=("\nif __name__=='__main__':\n"
   " import socket\n"
   " def denied(*a,**k): raise AssertionError('network disabled')\n"
   " socket.socket.connect=denied\n"
   " ROOT=Path("+repr(str(self.root))+");STATE=ROOT/'state';CHECKLIST=ROOT/'checklist.json';prep.ROOT=ROOT\n"
   " prep.artifact_rights.load_current_policy=lambda:{'sha256':set()}\n"
   " prep.artifact_rights.assert_named_path_allowed=lambda *a:None\n"
   " prep.snapshot.open_checked=lambda p,root:p.open('rb')\n"
   " bridge.settings=lambda:['synthetic-one','synthetic-two']\n"
   " def fake_query(task,keys,**cb):\n"
   "  for i in range(2): cb['attempt_guard']('before_reservation',i);cb['attempt_reserve']('reserve',i);cb['attempt_guard']('before_request',i);cb['attempt_guard']('after_request',i)\n"
   "  return {'ok':False,'failure_reasons':['connection or timeout','HTTP 429','SENTINEL_PRIVATE_OUTPUT']}\n"
   " bridge.query=fake_query\n")
  anchor="\nif __name__=='__main__':\n";self.assertEqual(source.count(anchor),1);fixture.write_text(source.replace(anchor,fake+anchor),encoding='utf8');self.addCleanup(fixture.unlink,missing_ok=True)
  ident,plan=self.plan()
  with mock.patch.object(m,'LIVE_ENABLED',True),mock.patch.object(m,'__file__',str(fixture)),mock.patch.object(m.bridge,'file_lock',side_effect=REAL_LOCK):report=m.run_batch(ident,limit=1)
  self.assertFalse(report['all_responses_collected']);self.assertEqual(report['reasons']['0'],'provider_attempts_failed')
  self.assertEqual(report['provider_failures']['0'],['provider_connection_or_timeout','provider_http_429','provider_failure_unknown'])
  self.assertNotIn('SENTINEL_PRIVATE',json.dumps(report))
  rid=plan['tasks'][0]['request_id'];self.assertEqual(json.loads((self.state/'attempts'/(rid+'.json')).read_text())['attempts'],2)
 def test_source_unavailable_is_visible_and_plan_incomplete(self):
  self.src.unlink();ident,plan=self.plan();self.assertEqual(len(plan['deferred']),1);self.assertEqual(plan['tasks'],[])
  with mock.patch.object(m,'LIVE_ENABLED',True),mock.patch.object(m.bridge,'BRIDGE_LIMITS_CONTRACT','eog-nvidia-actual-starts/v2',create=True),mock.patch.object(m.bridge,'BRIDGE_REASONING_CONTRACT','eog-nvidia-task-reasoning/v1',create=True),mock.patch.object(m.bridge,'MODEL',m.MODEL):report=m.run_batch(ident)
  self.assertFalse(report['all_responses_collected'])
if __name__=='__main__':unittest.main(verbosity=2)
