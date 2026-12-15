import contextlib,hashlib,importlib.util,io,json,os,pathlib,subprocess,sys,tempfile,time,unittest,urllib.error,urllib.request
from unittest import mock
ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
DIR=pathlib.Path(os.environ.get('EOG_TEST_NVIDIA_DIR',str(ROOT/'tools/agent')))
sys.path.insert(0,str(DIR))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);sys.modules[name]=mod;return mod
meter=load('nvidia_meter',DIR/'nvidia_meter.py');bridge=load('nvidia_mcp',DIR/'nvidia_mcp.py')
class LimitsTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.root=pathlib.Path(self.temp.name);self.state=self.root/'limits';self.state.mkdir()
  self.stack=contextlib.ExitStack();self.addCleanup(self.stack.close)
  for obj,name,value in ((meter,'ROOT',self.root),(meter,'STATE',self.state),(bridge,'STATE',self.state)):
   self.stack.enter_context(mock.patch.object(obj,name,value))
 def test_global_and_per_key_actual_send_limits_and_no_secrets(self):
  sent=[]
  for i in range(40):meter.send('synthetic-key-one',lambda:None,lambda:sent.append(1),wait=0)
  with self.assertRaises(meter.KeyUnavailable):meter.send('synthetic-key-one',lambda:None,lambda:self.fail('over key cap'),wait=0)
  for i in range(40):meter.send('synthetic-key-two',lambda:None,lambda:sent.append(2),wait=0)
  with self.assertRaises(meter.LimitUnavailable):meter.send('synthetic-key-three',lambda:None,lambda:self.fail('over global cap'),wait=0)
  self.assertEqual(len(sent),80);raw=(self.state/'actual-starts-v2.json').read_bytes()
  self.assertNotIn(b'synthetic-key-one',raw);self.assertNotIn(b'synthetic-key-two',raw)
 def test_pre_send_guard_failure_neither_sends_nor_counts(self):
  with self.assertRaises(ValueError):meter.send('synthetic',lambda:(_ for _ in ()).throw(ValueError('deny')),lambda:self.fail('sent'),wait=0)
  state=json.loads((self.state/'actual-starts-v2.json').read_bytes());self.assertEqual(state['events'],[]);self.assertIsNone(state['pending'])
 def test_429_cooldown_and_failover(self):
  requests=[]
  class Response:
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,n):return json.dumps({'choices':[{'message':{'content':'fixture'},'finish_reason':'stop'}]}).encode()
  def fake_open(request,key,before_send,timeout=90):
   def operation():
    requests.append(key)
    if key=='one':raise urllib.error.HTTPError('https://example.test',429,'rate',{'Retry-After':'120'},None)
    return Response()
   return meter.send(key,before_send,operation,wait=0)
  with mock.patch.object(bridge,'metered_open',side_effect=fake_open):
   result=bridge.query({'id':'x','prompt':'fixture'},['one','two']);self.assertTrue(result['ok'])
   self.assertTrue(bridge.query({'id':'y','prompt':'fixture'},['one','two'])['ok'])
  self.assertEqual(requests,['one','two','two'])
 def test_transport_meter_wraps_first_send_not_early_open(self):
  calls=[]
  class FakeResponse:
   code=200;msg='OK'
   def info(self):return {}
  def fake_do_open(connection_class,request,**kwargs):
   conn=connection_class('example.test',**kwargs);conn.send(b'header fixture');return FakeResponse()
  request=urllib.request.Request(bridge.URL,data=b'fixture')
  with mock.patch('urllib.request.HTTPSHandler.do_open',side_effect=fake_do_open),mock.patch('http.client.HTTPSConnection.connect',lambda conn:(calls.append(b'connect'),setattr(conn,'sock',object()))),mock.patch('http.client.HTTPSConnection.send',side_effect=lambda data:calls.append(data)):
   bridge.metered_open(request,'synthetic',lambda:calls.append(b'guard'))
  self.assertEqual(calls,[b'connect',b'guard',b'header fixture']);state=json.loads((self.state/'actual-starts-v2.json').read_bytes());self.assertEqual(len(state['events']),1)
 def test_non_nvidia_or_http_endpoint_is_rejected_before_transport(self):
  for url in ('http://example.test/','https://example.test/','http://integrate.api.nvidia.com/v1/chat/completions'):
   with mock.patch('urllib.request.build_opener',side_effect=AssertionError('transport opened')):
    with self.assertRaises(ValueError):bridge.metered_open(urllib.request.Request(url),'synthetic')
 def test_hung_connect_times_out_before_rate_gate_or_send(self):
  import threading
  release=threading.Event();done=threading.Event();sent=[]
  def blocked(conn):
   try:release.wait(timeout=3)
   finally:done.set()
  def fake_do_open(connection_class,request,**kwargs):
   conn=connection_class('example.test',**kwargs);conn.send(b'header fixture');return object()
  try:
   with mock.patch('urllib.request.HTTPSHandler.do_open',side_effect=fake_do_open),mock.patch('http.client.HTTPSConnection.connect',new=blocked),mock.patch('http.client.HTTPSConnection.send',side_effect=lambda data:sent.append(data)),mock.patch('http.client.HTTPSConnection.close'):
    with self.assertRaises(TimeoutError):bridge.metered_open(urllib.request.Request(bridge.URL,data=b'fixture'),'synthetic',timeout=.1)
   self.assertFalse(sent);self.assertFalse((self.state/'actual-starts-v2.json').exists())
  finally:release.set();self.assertTrue(done.wait(timeout=3))
 def test_crash_mid_send_forces_fresh_window(self):
  script=self.root/'crash.py';script.write_text("import sys,os,pathlib\nsys.path.insert(0,sys.argv[1])\nimport nvidia_meter as m\nm.ROOT=pathlib.Path(sys.argv[2]);m.STATE=m.ROOT/'limits'\nm.send('synthetic',lambda:None,lambda:os._exit(0),wait=0)\n")
  p=subprocess.run([sys.executable,str(script),str(DIR),str(self.root)],timeout=15,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
  self.assertEqual(p.returncode,0,p.stderr.decode(errors='replace'))
  with self.assertRaises(meter.LimitUnavailable):meter.send('synthetic',lambda:None,lambda:self.fail('unrecovered send'),wait=0)
  state=json.loads((self.state/'actual-starts-v2.json').read_bytes());self.assertIsNotNone(state['pending']);self.assertGreater(state['recovery_until'],time.monotonic())
 def test_http_date_retry_after_sets_future_cooldown(self):
  import datetime,email.utils
  date=email.utils.format_datetime(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(seconds=120),usegmt=True)
  before=time.monotonic();meter.defer_key('synthetic-date',date)
  state=json.loads((self.state/'actual-starts-v2.json').read_bytes());until=next(iter(state['cooldowns'].values()))
  self.assertGreater(until,before+115);self.assertLess(until,before+121)
  with self.assertRaises(meter.KeyUnavailable):meter.send('synthetic-date',lambda:None,lambda:self.fail('date cooldown ignored'),wait=0)
 def test_very_long_retry_after_never_gets_shortened(self):
  meter.defer_key('synthetic','999999999999999999999999999999999')
  state=json.loads((self.state/'actual-starts-v2.json').read_bytes());self.assertIn(None,state['cooldowns'].values())
  with self.assertRaises(meter.KeyUnavailable):meter.send('synthetic',lambda:None,lambda:self.fail('cooldown ignored'),wait=0)
 def test_atomic_retry_only_recovers_bounded_windows_sharing_errors(self):
  denied=PermissionError('fixture');denied.winerror=5;original=os.replace;calls=[]
  def transient(src,dst):
   calls.append(1)
   if len(calls)<3:raise denied
   return original(src,dst)
  with mock.patch.object(meter.os,'replace',side_effect=transient),mock.patch.object(meter.time,'sleep'):
   meter.atomic(self.state/'fixture.json',b'{}')
  self.assertEqual(len(calls),3)
  with mock.patch.object(meter.os,'replace',side_effect=denied) as failed,mock.patch.object(meter.time,'sleep'):
   with self.assertRaises(PermissionError):meter.atomic(self.state/'fixture.json',b'{}')
  self.assertEqual(failed.call_count,6)
  other=PermissionError('fixture');other.winerror=99
  with mock.patch.object(meter.os,'replace',side_effect=other) as failed:
   with self.assertRaises(PermissionError):meter.atomic(self.state/'fixture.json',b'{}')
  self.assertEqual(failed.call_count,1)
 def test_reentrant_agent_lease(self):
  with meter.agent_lease(wait=0):
   with meter.agent_lease(wait=0):self.assertEqual(meter._local.agent_depth,2)
  self.assertEqual(meter._local.agent_depth,0)
 def test_borrowed_handler_keeps_role_slot_after_owner_returns(self):
  import threading
  started=threading.Event();done=threading.Event();procs=[]
  def handler(lease):
   with lease.borrow():started.set();done.wait(timeout=5)
  with mock.patch.object(meter,'AGENTS',1):
   with meter.agent_lease(wait=0) as lease:
    t=threading.Thread(target=handler,args=(lease,));t.start();self.assertTrue(started.wait(timeout=3))
   try:
    with self.assertRaises(TimeoutError):
     with meter.agent_lease(wait=0):self.fail('borrowed slot released too early')
   finally:done.set();t.join(timeout=5)
   self.assertFalse(t.is_alive())
   with meter.agent_lease(wait=0):pass
 @unittest.skipUnless(os.name=='nt','Windows interprocess agent slots')
 def test_sixteen_lifetime_agent_leases_and_seventeenth_denied(self):
  script=self.root/'agent.py'
  script.write_text("""import pathlib,sys,time
sys.path.insert(0,sys.argv[1]);import nvidia_meter as m
m.ROOT=pathlib.Path(sys.argv[2]);m.STATE=m.ROOT/'limits'
with m.agent_lease(wait=10):
 pathlib.Path(sys.argv[3]).write_text('ready')
 deadline=time.monotonic()+20
 while not pathlib.Path(sys.argv[4]).exists() and time.monotonic()<deadline:time.sleep(.05)
""")
  stop=self.root/'stop';procs=[]
  try:
   for i in range(16):
    ready=self.root/('ready-%d'%i)
    proc=subprocess.Popen([sys.executable,str(script),str(DIR),str(self.root),str(ready),str(stop)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
    procs.append((proc,ready))
   end=time.monotonic()+15
   while not all(path.exists() for _,path in procs) and time.monotonic()<end:time.sleep(.05)
   self.assertTrue(all(path.exists() for _,path in procs))
   with self.assertRaises(TimeoutError):
    with meter.agent_lease(wait=0):self.fail('seventeenth slot acquired')
  finally:
   stop.write_text('stop')
   for proc,_ in procs:
    try:proc.wait(timeout=5)
    except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
 def test_opencode_mcp_dispatch_is_bounded_and_parent_reads_no_keys(self):
  with mock.patch.object(bridge,'settings',side_effect=AssertionError('parent key read')),mock.patch.object(bridge,'bounded_role',return_value={'ok':True,'content':'fixture'}) as bounded:
   out=bridge.dispatch({'method':'tools/call','params':{'name':'delegate_opencode','arguments':{'prompt':'fixture','files':[]}}})
  self.assertFalse(out['isError']);self.assertEqual(bounded.call_args.args,({'kind':'opencode','prompt':'fixture','files':[]},360))
 def test_opencode_handler_uses_same_meter_and_429_cooldown_without_socket(self):
  import types
  agent=load('opencode_fixture',DIR/'opencode_agent.py');requests=[];errors=[]
  body=json.dumps({'model':bridge.MODEL,'messages':[{'role':'user','content':'fixture'}]}).encode()
  class Response:
   status=200;headers={'Content-Type':'application/json'}
   def __enter__(self):return self
   def __exit__(self,*args):pass
   def read(self,n):return b'{"choices":[]}'
  def fake_open(request,key,before_send=lambda:None,timeout=90):
   def operation():
    requests.append(key)
    if key=='one':raise urllib.error.HTTPError('https://example.test',429,'rate',{'Retry-After':'120'},None)
    return Response()
   try:return meter.send(key,before_send,operation,wait=0)
   except Exception as exc:
    if not isinstance(exc,urllib.error.HTTPError):errors.append((type(exc).__name__,getattr(exc,'winerror',None)))
    raise
  lease_context=meter.agent_lease();lease=lease_context.__enter__();self.addCleanup(lambda:lease_context.__exit__(None,None,None))
  handler=object.__new__(agent.make_handler(bridge,['one','two'],'fixture-token',lease))
  handler.path='/v1/chat/completions';handler.headers={'Authorization':'Bearer fixture-token','Content-Length':str(len(body))};handler.rfile=io.BytesIO(body);handler.wfile=io.BytesIO();handler.server=types.SimpleNamespace()
  handler.send_response=lambda status:None;handler.send_header=lambda *args:None;handler.end_headers=lambda:None
  with mock.patch.object(bridge,'metered_open',side_effect=fake_open):handler.do_POST()
  self.assertEqual(requests,['one','two']);self.assertEqual(handler.wfile.getvalue(),b'{"choices":[]}',errors)
  state=json.loads((self.state/'actual-starts-v2.json').read_bytes());self.assertEqual(len(state['events']),2);self.assertEqual(len(state['cooldowns']),1)
 @unittest.skipUnless(os.name=='nt','Windows interprocess meter')
 def test_concurrent_processes_share_eighty_starts_and_per_key_forty(self):
  script=self.root/'sender.py'
  script.write_text("""import json,pathlib,sys
sys.path.insert(0,sys.argv[1]);import nvidia_meter as m
m.ROOT=pathlib.Path(sys.argv[2]);m.STATE=m.ROOT/'limits';key=sys.argv[3];count=0
for _ in range(12):
 try:m.send(key,lambda:None,lambda:None,wait=10);count+=1
 except (m.KeyUnavailable,m.LimitUnavailable):pass
pathlib.Path(sys.argv[4]).write_text(json.dumps({'count':count}))
""")
  processes=[]
  try:
   for i in range(8):
    out=self.root/('sender-%d.json'%i);key='synthetic-one' if i<4 else 'synthetic-two'
    proc=subprocess.Popen([sys.executable,str(script),str(DIR),str(self.root),key,str(out)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW);processes.append((proc,out))
   for proc,_ in processes:self.assertEqual(proc.wait(timeout=25),0)
   self.assertEqual(sum(json.loads(out.read_text())['count'] for _,out in processes),80)
   state=json.loads((self.state/'actual-starts-v2.json').read_bytes());self.assertEqual(len(state['events']),80)
  finally:
   for proc,_ in processes:
    if proc.poll() is None:proc.kill();proc.wait(timeout=5)
if __name__=='__main__':unittest.main(verbosity=2)










