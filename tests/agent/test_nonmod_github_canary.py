import contextlib,importlib.util,io,json,os,pathlib,socket,subprocess,sys,tempfile,threading,time,unittest
from unittest import mock
from urllib.error import HTTPError

ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
MODULE=pathlib.Path(os.environ.get('EOG_TEST_CANARY',str(ROOT/'tools/agent/nonmod_github_canary.py')))
spec=importlib.util.spec_from_file_location('canary_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name)
  self.state=self.root/'state';self.state.mkdir();self.research=self.root/'research.jsonl'
  self.identity={'record_id':'manifest:000001','name':'Sample Mod','research_list':'manifest','source_link':''}
  self.other=dict(self.identity,record_id='manifest:000002',name='Other Mod')
  self.research.write_text(json.dumps(self.identity)+'\n'+json.dumps(self.other)+'\n')
  self.gate={'statuses':{self.identity['record_id']:'allowed',self.other['record_id']:'allowed'}}
  patches=[mock.patch.object(m,'ROOT',self.root),mock.patch.object(m,'STATE',self.state),mock.patch.object(m,'QUEUE',self.state/'queue.json'),
   mock.patch.object(m,'STOP',self.state/'stop.requested'),mock.patch.object(m,'PROGRESS',self.state/'progress.json'),
   mock.patch.object(m,'RESEARCH',self.research),mock.patch.object(m,'safe',side_effect=lambda p:p),
   mock.patch.object(m.state,'hold',side_effect=lambda **kw:contextlib.nullcontext()),
   mock.patch.object(m.rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext(self.gate)),
   mock.patch.object(m.rights,'check_unchanged'),mock.patch.object(m.evidence,'reserve_source',return_value=True),
   mock.patch.object(m,'concurrent_phase',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m.time,'sleep')]
  for patch in patches:patch.start();self.addCleanup(patch.stop)
 def queue(self):
  queue={'schema':'eog-nonmod-github-canary/v1','record_limit':1,'items':[self.identity]};m.QUEUE.write_bytes(m.canonical(queue)+b'\n');return queue
 def test_preparation_persists_exactly_one_allowed_record(self):
  self.gate['statuses'][self.identity['record_id']]='held';queue=m.prepare_queue()
  self.assertEqual(queue['record_limit'],1);self.assertEqual(queue['items'],[self.other]);m.valid_queue(queue)
  for changed in (dict(queue,items=[]),dict(queue,items=[self.identity,self.other]),dict(queue,record_limit=2),dict(queue,record_limit=True)):
   with self.assertRaisesRegex(ValueError,'invalid_queue'):m.valid_queue(changed)
 def test_pre_http_lock_contention_does_not_claim_or_send(self):
  queue=self.queue();opened=[];real=m.identity_guard;calls=[]
  @contextlib.contextmanager
  def guard(identity,repo=None):
   calls.append(1)
   if len(calls)%2==0:raise m.PhaseWaiting()
   with real(identity,repo) as gate:yield gate
  def invoke(identity,before_http,on_blocked):before_http();opened.append(True);return {'status':'deferred','reason':'unexpected'}
  with mock.patch.object(m,'identity_guard',side_effect=guard):self.assertEqual(m.work(queue,invoke),'queue_exhausted')
  self.assertFalse(opened);self.assertFalse((self.state/'results/manifest-000001.json').exists())
  self.assertEqual(json.loads((self.state/'deferrals/manifest-000001.json').read_text())['reason'],'phase_or_state_contention')
 def test_claim_is_durable_before_first_send(self):
  queue=self.queue();calls=[]
  def invoke(identity,before_http,on_blocked):
   before_http();saved=json.loads((self.state/'results/manifest-000001.json').read_text())
   self.assertEqual(saved['attempts'][-1]['status'],'started');calls.append(1)
   return {'status':'deferred','reason':'no_candidates_observed','search_observed':True}
  self.assertEqual(m.work(queue,invoke),'queue_exhausted');self.assertEqual(calls,[1])
  self.assertEqual(json.loads((self.state/'results/manifest-000001.json').read_text())['attempts'][0]['status'],'deferred')
 def test_crash_after_claim_requires_reconciliation_without_more_calls(self):
  queue=self.queue()
  def crash(identity,before_http,on_blocked):before_http();raise KeyboardInterrupt()
  with self.assertRaises(KeyboardInterrupt):m.work(queue,crash)
  self.assertEqual(m.work(queue,lambda *a,**k:self.fail('must not send')),'interrupted_requires_reconciliation')
  self.assertEqual(m.work(queue,lambda *a,**k:self.fail('must not send')),'interrupted_requires_reconciliation')
  attempts=json.loads((self.state/'results/manifest-000001.json').read_text())['attempts']
  self.assertEqual([x['status'] for x in attempts],['started'])
 def test_rate_deferral_before_send_does_not_consume_claim(self):
  queue=self.queue();result=m.work(queue,lambda identity,before_http,on_blocked:{'status':'deferred','reason':'rate_deferred'})
  self.assertEqual(result,'queue_exhausted');self.assertFalse((self.state/'results/manifest-000001.json').exists())
  self.assertEqual(json.loads((self.state/'provider-circuit.json').read_text())['consecutive'],1)
 def test_provider_circuit_is_durable_and_stops_retry(self):
  queue=self.queue();calls=[]
  def fail(identity,before_http,on_blocked):before_http();calls.append(1);return {'status':'deferred','reason':'http_429'}
  self.assertEqual(m.work(queue,fail),'provider_circuit_open')
  self.assertEqual(m.work(queue,lambda *a,**k:self.fail('circuit bypass')),'provider_circuit_open')
  self.assertEqual(calls,[1]);self.assertEqual(json.loads((self.state/'provider-circuit.json').read_text())['consecutive'],3)
 def test_held_result_is_not_opened(self):
  queue=self.queue();path=self.state/'results/manifest-000001.json';path.parent.mkdir();path.write_bytes(b'OPAQUE_HELD')
  self.gate['statuses'][self.identity['record_id']]='held';original=m.read
  def read(path_arg,limit):
   if path_arg==path:self.fail('held result opened')
   return original(path_arg,limit)
  with mock.patch.object(m,'read',side_effect=read):self.assertEqual(m.work(queue,lambda *a,**k:self.fail('provider called')),'queue_exhausted')
  self.assertEqual(path.read_bytes(),b'OPAQUE_HELD')
 def test_candidate_without_first_send_claim_is_refused(self):
  queue=self.queue()
  with self.assertRaisesRegex(ValueError,'provider_result_without_claim'):
   m.work(queue,lambda identity,before_http,on_blocked:{'status':'candidate_only','candidates':[]})
 def test_stop_prevents_calls(self):
  queue=self.queue();m.STOP.write_text('{}')
  self.assertEqual(m.work(queue,lambda *a,**k:self.fail('provider called')),'stopped')
 def test_search_never_accepts_user_query_syntax(self):
  self.assertEqual(m.query_for(dict(self.identity,name='Foo repo:evil/held is:private')),'Foo repo evil held is private in:name')
 def test_fake_http_full_candidate_keeps_held_search_bodies_out(self):
  queue=self.queue();sent=[]
  search={'items':[{'full_name':'Held/Repo','id':4,'html_url':'https://github.com/Held/Repo','description':'HELD_SECRET_SENTINEL'},
                   {'full_name':'Owner/Repo','id':7,'html_url':'https://github.com/Owner/Repo'}]}
  metadata={'id':7,'full_name':'Owner/Repo','html_url':'https://github.com/Owner/Repo'}
  class Reply(io.BytesIO):
   def __init__(self,url,data):super().__init__(data);self.url=url
   def geturl(self):return self.url
  class FakeOpener:
   def open(inner,request,timeout):
    self.assertEqual(json.loads((self.state/'results/manifest-000001.json').read_text())['attempts'][-1]['status'],'started')
    sent.append(request.full_url);value=search if '/search/' in request.full_url else [] if '/releases?' in request.full_url else metadata
    return Reply(request.full_url,json.dumps(value).encode())
  def check_repo(gate,rid,key):
   if key=='github:held/repo':raise ValueError('rights_held')
  with mock.patch.object(m.triage,'check_repo',side_effect=check_repo),mock.patch.object(socket,'socket',side_effect=AssertionError('network forbidden')):
   self.assertEqual(m.work(queue,lambda identity,before_http,on_blocked:m.discover(identity,FakeOpener(),before_http,on_blocked)),'queue_exhausted')
  result=json.loads((self.state/'results/manifest-000001.json').read_text());self.assertEqual(result['attempts'][-1]['status'],'candidate_only')
  self.assertEqual(len(sent),3)
  for path in self.state.rglob('*'):
   if path.is_file():self.assertNotIn(b'HELD_SECRET_SENTINEL',path.read_bytes())
 def test_http_429_is_not_retried_within_request(self):
  class FakeOpener:
   calls=0
   def open(inner,request,timeout):inner.calls+=1;raise HTTPError(request.full_url,429,'fixture',{},None)
  opener=FakeOpener();claim=[]
  with mock.patch.object(socket,'socket',side_effect=AssertionError('network forbidden')):
   data,status=m.request('https://api.github.com/search/repositories?q=x',self.identity,opener=opener,before_http=lambda:claim.append(1))
  self.assertIsNone(data);self.assertEqual(status,'http_429');self.assertEqual(opener.calls,1);self.assertEqual(claim,[1])
 def exercise_blocked_candidate_endpoint(self,blocked,code,crash=False):
  queue=self.queue();calls=[]
  search={'items':[{'full_name':'One/Repo','id':7,'html_url':'https://github.com/One/Repo'},
                   {'full_name':'Two/Repo','id':8,'html_url':'https://github.com/Two/Repo'}]}
  metadata={'id':7,'full_name':'One/Repo','html_url':'https://github.com/One/Repo'}
  class Reply(io.BytesIO):
   def __init__(self,url,data):super().__init__(data);self.url=url
   def geturl(self):return self.url
  class FakeOpener:
   def open(inner,request,timeout):
    url=request.full_url;calls.append(url)
    if (blocked=='project' and url.endswith('/repos/One/Repo')) or (blocked=='releases' and '/repos/One/Repo/releases?' in url):raise HTTPError(url,code,'fixture',{},None)
    return Reply(url,json.dumps(search if '/search/' in url else metadata).encode())
  invoke=lambda identity,before_http,on_blocked:m.discover(identity,FakeOpener(),before_http,on_blocked)
  original=m.commit_receipt
  def receipt(*args,**kwargs):
   if crash and args[3]=='http_'+str(code):raise KeyboardInterrupt()
   return original(*args,**kwargs)
  with mock.patch.object(m.triage,'check_repo'),mock.patch.object(m,'commit_receipt',side_effect=receipt),mock.patch.object(socket,'socket',side_effect=AssertionError('network forbidden')):
   if crash:
    with self.assertRaises(KeyboardInterrupt):m.work(queue,invoke)
   else:self.assertEqual(m.work(queue,invoke),'provider_circuit_open')
  self.assertEqual(len(calls),2 if blocked=='project' else 3)
  self.assertEqual(json.loads((self.state/'provider-circuit.json').read_text())['consecutive'],3)
  self.assertEqual(m.work(queue,lambda *a,**k:self.fail('circuit bypass')),'provider_circuit_open')
  if not crash:
   attempt=json.loads((self.state/'results/manifest-000001.json').read_text())['attempts'][-1]
   self.assertEqual(attempt['reason'],'http_'+str(code));self.assertEqual(len(attempt['candidates']),1)
   self.assertTrue(attempt['candidates'][0].get('project_receipt_sha256'))
   if blocked=='releases':self.assertTrue(attempt['candidates'][0].get('release_receipt_sha256'))
 def test_project_429_opens_circuit_and_preserves_prior_receipts(self):self.exercise_blocked_candidate_endpoint('project',429)
 def test_release_403_opens_circuit_and_preserves_prior_receipts(self):self.exercise_blocked_candidate_endpoint('releases',403)
 def test_crash_after_429_before_receipt_still_leaves_circuit_open(self):self.exercise_blocked_candidate_endpoint('project',429,True)
 def test_circuit_write_failure_blocks_restart_after_429(self):
  queue=self.queue();calls=[];original=m.atomic
  class FakeOpener:
   def open(inner,request,timeout):calls.append(request.full_url);raise HTTPError(request.full_url,429,'fixture',{},None)
  def atomic(path,value):
   if path==self.state/'provider-circuit.json':raise OSError('synthetic disk failure')
   return original(path,value)
  invoke=lambda identity,before_http,on_blocked:m.discover(identity,FakeOpener(),before_http,on_blocked)
  with mock.patch.object(m,'atomic',side_effect=atomic),mock.patch.object(socket,'socket',side_effect=AssertionError('network forbidden')):
   self.assertEqual(m.work(queue,invoke),'circuit_persist_failed_requires_reconciliation')
  self.assertEqual(len(calls),1);self.assertFalse((self.state/'provider-circuit.json').exists())
  self.assertEqual(json.loads((self.state/'results/manifest-000001.json').read_text())['attempts'],[{'status':'started'}])
  self.assertEqual(m.work(queue,lambda *a,**k:self.fail('must not send')),'interrupted_requires_reconciliation')
  self.assertEqual(len(calls),1)
 @unittest.skipUnless(os.name=='nt','Windows process lock fixture')
 def test_real_lock_contention_does_not_claim_or_send(self):
  queue=self.queue();path=self.state/'fixture.lock';ready=self.state/'ready'
  code="import msvcrt,pathlib,sys,time; f=open(sys.argv[1],'a+b'); f.write(b'0'); f.flush(); f.seek(0); msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1); pathlib.Path(sys.argv[2]).write_text('ready'); time.sleep(20)"
  proc=subprocess.Popen([sys._base_executable,'-I','-S','-c',code,str(path),str(ready)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  @contextlib.contextmanager
  def locked():
   with m.nvidia_mcp.file_lock(path,wait=0):yield
  try:
   deadline=time.monotonic()+5
   while not ready.exists() and proc.poll() is None and time.monotonic()<deadline:threading.Event().wait(.05)
   self.assertTrue(ready.exists())
   with mock.patch.object(m,'concurrent_phase',side_effect=locked):
    self.assertEqual(m.work(queue,lambda *a,**k:self.fail('must not send')),'queue_exhausted')
   self.assertFalse((self.state/'results/manifest-000001.json').exists())
  finally:proc.terminate();proc.wait(timeout=5)

if __name__=='__main__':unittest.main()
