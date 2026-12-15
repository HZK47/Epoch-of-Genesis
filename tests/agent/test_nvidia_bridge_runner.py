import contextlib,hashlib,importlib.util,json,os,pathlib,subprocess,sys,tempfile,time,unittest
from unittest import mock
ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])));DIR=pathlib.Path(os.environ.get('EOG_TEST_NVIDIA_DIR',str(ROOT/'tools/agent')))
sys.path.insert(0,str(DIR))
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);sys.modules[name]=mod;return mod
runner=load('nvidia_bridge_runner',DIR/'nvidia_bridge_runner.py');bridge=load('nvidia_mcp',DIR/'nvidia_mcp.py')
class JobTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.root=pathlib.Path(self.temp.name);self.worker=self.root/'fake_worker.py'
 def use_worker(self,source):
  self.worker.write_text(source);raw=self.worker.read_bytes();digest=hashlib.sha256(raw).hexdigest();original=runner.pinned
  def pinned(name,expected):
   if name=='nvidia_bridge_worker':return self.worker,raw
   return original(name,expected)
  return contextlib.ExitStack(),mock.patch.object(runner,'pinned',side_effect=pinned),mock.patch.object(runner,'WORKER_SHA',digest)
 def test_private_stdin_not_argv_and_bounded_success(self):
  source="import json,sys\nx=json.load(sys.stdin);print(json.dumps({'ok':True,'payload':x,'argv_has_secret':any('private-synthetic' in p for p in sys.argv)}))\n"
  stack,pin,sha=self.use_worker(source)
  with stack, pin, sha:
   out=runner.run({'kind':'generic','task':{'prompt':'private-synthetic'}},seconds=5,expected_bridge_sha=bridge.BRIDGE_LOADED_SHA256)
  self.assertTrue(out['ok']);self.assertFalse(out['argv_has_secret']);self.assertEqual(out['payload']['task']['prompt'],'private-synthetic')
 def test_timeout_kills_child_and_descendant(self):
  pids=self.root/'pids.txt';source="import os,pathlib,subprocess,sys,time\njsondata=sys.stdin.buffer.read()\nc=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'])\npathlib.Path("+repr(str(pids))+").write_text(str(os.getpid())+' '+str(c.pid))\ntime.sleep(30)\n"
  stack,pin,sha=self.use_worker(source)
  with stack,pin,sha:out=runner.run({'kind':'generic','task':{}},seconds=2,expected_bridge_sha=bridge.BRIDGE_LOADED_SHA256)
  self.assertEqual(out['error_code'],'NVIDIA_ROLE_TIMEOUT');self.assertTrue(pids.exists())
  import ctypes
  k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];k.OpenProcess.restype=ctypes.c_void_p;k.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32];k.WaitForSingleObject.restype=ctypes.c_uint32;k.CloseHandle.argtypes=[ctypes.c_void_p]
  for pid in map(int,pids.read_text().split()):
   h=k.OpenProcess(0x00100000,False,pid)
   if h:
    try:self.assertEqual(k.WaitForSingleObject(h,5000),0)
    finally:k.CloseHandle(h)
 def test_parent_hard_crash_kills_worker_and_descendant(self):
  pids=self.root/'crash-pids.txt';source="import os,pathlib,subprocess,sys,time\nsys.stdin.buffer.read()\nc=subprocess.Popen([sys.executable,'-c','import time;time.sleep(30)'])\npathlib.Path("+repr(str(pids))+").write_text(str(os.getpid())+' '+str(c.pid))\ntime.sleep(30)\n"
  self.worker.write_text(source);parent=self.root/'parent.py'
  parent.write_text("""import hashlib,importlib.util,pathlib,sys
from unittest import mock
stage=pathlib.Path(sys.argv[1]);worker=pathlib.Path(sys.argv[2]);sys.path.insert(0,str(stage))
s=importlib.util.spec_from_file_location('nvidia_bridge_runner',stage/'nvidia_bridge_runner.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
raw=worker.read_bytes();digest=hashlib.sha256(raw).hexdigest();old=m.pinned
def pin(name,expected):return (worker,raw) if name=='nvidia_bridge_worker' else old(name,expected)
with mock.patch.object(m,'pinned',side_effect=pin),mock.patch.object(m,'WORKER_SHA',digest):m.run({'kind':'generic','task':{}},seconds=25,expected_bridge_sha=hashlib.sha256((stage/'nvidia_mcp.py').read_bytes()).hexdigest())
""")
  proc=subprocess.Popen([sys._base_executable,str(parent),str(DIR),str(self.worker)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  try:
   end=time.monotonic()+10
   while not pids.exists() and proc.poll() is None and time.monotonic()<end:time.sleep(.05)
   self.assertTrue(pids.exists());proc.kill();proc.wait(timeout=5)
   import ctypes
   k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];k.OpenProcess.restype=ctypes.c_void_p;k.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32];k.WaitForSingleObject.restype=ctypes.c_uint32;k.CloseHandle.argtypes=[ctypes.c_void_p]
   for pid in map(int,pids.read_text().split()):
    h=k.OpenProcess(0x00100000,False,pid)
    if h:
     try:self.assertEqual(k.WaitForSingleObject(h,5000),0)
     finally:k.CloseHandle(h)
  finally:
   if proc.poll() is None:proc.kill();proc.wait(timeout=5)
 def test_output_cap_kills_worker(self):
  source="import sys,time\nsys.stdin.buffer.read()\nsys.stdout.write('x'*10000);sys.stdout.flush();time.sleep(30)\n"
  stack,pin,sha=self.use_worker(source)
  with stack,pin,sha,mock.patch.object(runner,'MAX_OUTPUT',128):out=runner.run({'kind':'generic','task':{}},seconds=5,expected_bridge_sha=bridge.BRIDGE_LOADED_SHA256)
  self.assertIn(out['error_code'],('NVIDIA_ROLE_OUTPUT_LIMIT','NVIDIA_ROLE_IO_ERROR'))
 def test_real_hash_bound_worker_dispatches_only_synthetic_modules(self):
  mods=self.root/'mods';mods.mkdir()
  for name in ('nvidia_bridge_worker.py','nvidia_bridge_process.py'):(mods/name).write_bytes((DIR/name).read_bytes())
  (mods/'nvidia_meter.py').write_text('synthetic=True\n')
  (mods/'nvidia_mcp.py').write_text("import socket\nsocket.socket=lambda *a,**k:(_ for _ in ()).throw(AssertionError('network forbidden'))\ndef settings():return ['synthetic-key']\ndef query(task,keys):return {'ok':True,'id':task['id'],'content':'offline fixture'}\n")
  (mods/'opencode_agent.py').write_text("def run(bridge,prompt,files):return {'ok':True,'content':'offline opencode'}\n")
  digest=lambda name:hashlib.sha256((mods/name).read_bytes()).hexdigest()
  with mock.patch.object(runner,'DIR',mods),mock.patch.object(runner,'HELPER_SHA',digest('nvidia_bridge_process.py')),mock.patch.object(runner,'WORKER_SHA',digest('nvidia_bridge_worker.py')),mock.patch.object(runner,'METER_SHA',digest('nvidia_meter.py')),mock.patch.object(runner,'OPENCODE_SHA',digest('opencode_agent.py')):
   generic=runner.run({'kind':'generic','task':{'id':'one','prompt':'fixture'}},seconds=5,expected_bridge_sha=digest('nvidia_mcp.py'))
   opencode=runner.run({'kind':'opencode','prompt':'fixture','files':[]},seconds=5,expected_bridge_sha=digest('nvidia_mcp.py'))
  self.assertEqual((generic['ok'],generic['content']),(True,'offline fixture'));self.assertEqual((opencode['ok'],opencode['content']),(True,'offline opencode'))
 def test_blocked_opencode_proxy_body_dies_with_job_and_releases_agent(self):
  ready=self.root/'handler-ready';state=self.root/'handler-state';state.mkdir()
  source="""import io,json,pathlib,sys,threading,time,types
from unittest import mock
stage=pathlib.Path("""+repr(str(DIR))+""");sys.path.insert(0,str(stage))
import nvidia_mcp as bridge, nvidia_meter as meter, opencode_agent as agent
meter.ROOT=pathlib.Path("""+repr(str(self.root))+""");meter.STATE=pathlib.Path("""+repr(str(state))+""");bridge.STATE=meter.STATE
payload=json.dumps({'model':bridge.MODEL,'messages':[{'role':'user','content':'fixture'}]}).encode()
class Response:
 status=200;headers={'Content-Type':'application/json'}
 def __enter__(self):return self
 def __exit__(self,*a):pass
 def read(self,n):
  pathlib.Path("""+repr(str(ready))+""").write_text('blocked')
  while True:time.sleep(.02)
with meter.agent_lease(wait=1) as lease:
 handler=object.__new__(agent.make_handler(bridge,['synthetic'],'token',lease));handler.path='/v1/chat/completions';handler.headers={'Authorization':'Bearer token','Content-Length':str(len(payload))};handler.rfile=io.BytesIO(payload);handler.wfile=io.BytesIO();handler.server=types.SimpleNamespace();handler.send_response=lambda *a:None;handler.send_header=lambda *a:None;handler.end_headers=lambda:None
 with mock.patch.object(bridge,'metered_open',return_value=Response()),mock.patch.object(bridge,'request_slot',side_effect=lambda:__import__('contextlib').nullcontext()):
  thread=threading.Thread(target=handler.do_POST,daemon=True);thread.start()
  while True:time.sleep(.1)
"""
  stack,pin,sha=self.use_worker(source)
  with stack,pin,sha:out=runner.run({'kind':'opencode','prompt':'fixture','files':[]},seconds=2,expected_bridge_sha=bridge.BRIDGE_LOADED_SHA256)
  self.assertEqual(out['error_code'],'NVIDIA_ROLE_TIMEOUT');self.assertTrue(ready.exists())
  with mock.patch.object(bridge.meter,'ROOT',self.root),mock.patch.object(bridge.meter,'STATE',state),mock.patch.object(bridge.meter,'AGENTS',1):
   with bridge.meter.agent_lease(wait=0):pass
 def test_success_json_from_nonzero_worker_is_rejected(self):
  source="import json,sys\nsys.stdin.buffer.read()\nprint(json.dumps({'ok':True,'content':'forged success'}));sys.exit(9)\n"
  stack,pin,sha=self.use_worker(source)
  with stack,pin,sha:out=runner.run({'kind':'generic','task':{}},seconds=5,expected_bridge_sha=bridge.BRIDGE_LOADED_SHA256)
  self.assertFalse(out['ok']);self.assertEqual(out['error_code'],'NVIDIA_ROLE_WORKER_FAILED')
 def test_loaded_bridge_disk_drift_rejected_before_worker_spawn(self):
  with mock.patch('subprocess.Popen',side_effect=AssertionError('worker launched')):
   with self.assertRaisesRegex(ValueError,'bridge_revision_changed'):
    runner.run({'kind':'generic','task':{}},seconds=5,expected_bridge_sha='0'*64)
 def test_actual_loaded_parent_detects_disk_revision_change(self):
  import shutil
  mods=self.root/'drift-mods';mods.mkdir()
  for name in ('nvidia_meter.py','nvidia_mcp.py','nvidia_bridge_runner.py','nvidia_bridge_process.py','nvidia_bridge_worker.py','opencode_agent.py'):
   shutil.copy2(DIR/name,mods/name)
  script=self.root/'drift-test.py'
  script.write_text("""import pathlib,sys
from unittest import mock
mods=pathlib.Path(sys.argv[1]);sys.path.insert(0,str(mods));import nvidia_mcp as b
with (mods/'nvidia_mcp.py').open('ab') as out:out.write(b'\\n# synthetic drift\\n')
with mock.patch('subprocess.Popen',side_effect=AssertionError('worker launched')):
 try:b.bounded_role({'kind':'generic','task':{}},30)
 except ValueError as exc:
  if str(exc)!='bridge_revision_changed':raise
 else:raise AssertionError('stale parent accepted')
""")
  proc=subprocess.run([sys.executable,str(script),str(mods)],capture_output=True,timeout=10)
  self.assertEqual(proc.returncode,0,proc.stderr.decode(errors='replace'))
 def test_delegate_orders_results_and_parent_never_reads_keys(self):
  tasks=[{'id':str(i),'prompt':'fixture','reasoning_effort':'none','max_tokens':8192,'timeout_seconds':60} for i in range(16)]
  def fake(payload,seconds):self.assertEqual(seconds,60);return {'ok':True,'id':payload['task']['id']}
  with mock.patch.object(bridge,'bounded_role',side_effect=fake),mock.patch.object(bridge,'settings',side_effect=AssertionError('parent read keys')):
   self.assertEqual([x['id'] for x in bridge.delegate({'tasks':tasks})],[str(i) for i in range(16)])
   with self.assertRaises(ValueError):bridge.delegate({'tasks':tasks+[{'id':'extra','prompt':'fixture'}]})
 def test_review_team_mcp_discovery_and_all_actions_are_routed_without_live_work(self):
  import types
  seen=[]
  adapter=types.SimpleNamespace(TOOL={'name':'nvidia_bug_review_team'},handle=lambda args:(seen.append(args.copy()) or {'state':'fixture'}))
  with mock.patch.dict(sys.modules,{'nvidia_bug_review_mcp':adapter}),mock.patch('subprocess.Popen',side_effect=AssertionError('live process started')):
   tools=bridge.dispatch({'method':'tools/list'})['tools'];self.assertEqual([x['name'] for x in tools],['delegate_nvidia','delegate_opencode','nvidia_bug_review_team'])
   for action in ('start','status','stop','resume','advisories','mark_patched'):
    args={'action':action};out=bridge.dispatch({'method':'tools/call','params':{'name':'nvidia_bug_review_team','arguments':args}})
    self.assertFalse(out['isError']);self.assertEqual(json.loads(out['content'][0]['text'])['state'],'fixture')
  self.assertEqual([x['action'] for x in seen],['start','status','stop','resume','advisories','mark_patched'])
  adapter.handle=lambda args:(_ for _ in ()).throw(ValueError('synthetic-secret'))
  with mock.patch.dict(sys.modules,{'nvidia_bug_review_mcp':adapter}):
   out=bridge.dispatch({'method':'tools/call','params':{'name':'nvidia_bug_review_team','arguments':{'action':'status'}}})
  self.assertTrue(out['isError']);self.assertNotIn('synthetic-secret',out['content'][0]['text'])
 def test_real_review_adapter_routes_actions_with_all_effects_mocked(self):
  sys.path.insert(0,str(ROOT/'tools/agent'))
  import nvidia_bug_review_mcp as adapter
  fake={'state':'fixture'}
  with mock.patch.object(adapter.review,'start',return_value=fake) as start,mock.patch.object(adapter.review,'status',return_value=fake),mock.patch.object(adapter.review,'advisories',return_value=fake),mock.patch.object(adapter.review,'atomic') as atomic,mock.patch.object(adapter.review,'mark_patched',return_value=fake) as mark,mock.patch('subprocess.Popen',side_effect=AssertionError('live process started')):
   listed=bridge.dispatch({'method':'tools/list'})['tools'];self.assertIn('nvidia_bug_review_team',[x['name'] for x in listed])
   for args in ({'action':'start','files':['tools/agent/example.py']},{'action':'status'},{'action':'stop'},{'action':'resume'},{'action':'advisories'},{'action':'mark_patched','bug_id':'fixture'}):
    out=bridge.dispatch({'method':'tools/call','params':{'name':'nvidia_bug_review_team','arguments':args}});self.assertFalse(out['isError'])
   self.assertEqual(start.call_count,2);atomic.assert_called_once();mark.assert_called_once_with('fixture')
 def test_opencode_dispatch_uses_bounded_child(self):
  with mock.patch.object(bridge,'bounded_role',return_value={'ok':True,'content':'fixture'}) as call,mock.patch.object(bridge,'settings',side_effect=AssertionError('parent read keys')):
   out=bridge.dispatch({'method':'tools/call','params':{'name':'delegate_opencode','arguments':{'prompt':'fixture','files':[]}}})
  self.assertFalse(out['isError']);self.assertEqual(call.call_args.args[0],{'kind':'opencode','prompt':'fixture','files':[]})
if __name__=='__main__':unittest.main(verbosity=2)







