import os, contextlib, hashlib, importlib.util, json, sys, unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
stage=Path(os.environ.get('EOG_TEST_NVIDIA_DIR',str(ROOT/'tools/agent')))
fixture_dir=Path(os.environ.get('EOG_TEST_FIXTURE_DIR',str(ROOT/'tests/agent')))
sys.path.insert(0,str(stage))
bridge_dir=Path(os.environ.get('EOG_TEST_BRIDGE_DIR',str(ROOT/'tools/agent')))
assert hashlib.sha256((stage/'nvidia_source_bound_child.py').read_bytes()).hexdigest()=='159143228865c0e8b5d5ef7efc3a561f4b01e6be75920911833554e056f91467'
assert hashlib.sha256((stage/'nvidia_source_bound_scheduler.py').read_bytes()).hexdigest()=='2e420087d49b2c8ef234c9b7e5a08679d8d0741a47dbddc69a4b74d8ed228872'
spec=importlib.util.spec_from_file_location('source_fixtures',fixture_dir/'test_nvidia_source_bound_child.py');fixtures=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixtures)
child=fixtures.m;bridge=fixtures.bridge;REAL_FILE_LOCK=bridge.file_lock
sys.modules['nvidia_source_bound_child']=child
spec=importlib.util.spec_from_file_location('source_e2e_scheduler',stage/'nvidia_source_bound_scheduler.py');scheduler=importlib.util.module_from_spec(spec);spec.loader.exec_module(scheduler)

class OfflineEndToEnd(unittest.TestCase):
 def exercise(self,scenario):
  fx=fixtures.SourceBoundTests('runTest');fx.setUp();self.addCleanup(fx.doCleanups)
  worker=fx.root/'offline_child_wrapper.py';(fx.root/'scenario.txt').write_text(scenario)
  worker.write_text('''import argparse,contextlib,importlib.util,io,json,os,socket,sys
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError
root=Path('''+repr(str(fx.root))+''');cache=root/'source';work=root/'work'
sys.path.insert(0,str(Path('''+repr(str(stage))+''')))
sys.path.append(str(Path('''+repr(str(bridge_dir))+''')))
sys.path.append(str(Path('''+repr(str(ROOT/'tools/agent'))+''')))
spec=importlib.util.spec_from_file_location('nvidia_mcp',Path('''+repr(str(bridge_dir/'nvidia_mcp.py'))+'''));bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge);sys.modules['nvidia_mcp']=bridge;bridge.STATE=root/'limiter';bridge.meter.ROOT=root;bridge.meter.STATE=root/'limiter'
spec=importlib.util.spec_from_file_location('child',Path('''+repr(str(stage/'nvidia_source_bound_child.py'))+'''));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.ROOT=root;m.WORK=work;m.builder.capture.CACHE=cache
parser=argparse.ArgumentParser();parser.add_argument('--record-id');parser.add_argument('--receipt-sha256');parser.add_argument('--run-id');args=parser.parse_args();token=sys.stdin.buffer.read(65).decode('ascii').strip()
m.coordinator.COORD=root/'jar';m.coordinator.SCHEDULER_LOCK=root/'limits/research-scheduler.lock'
identity=json.loads('''+repr(json.dumps(fx.identity))+''');receipt=json.loads('''+repr(json.dumps(fx.receipt))+''');body=json.loads('''+repr(json.dumps(fx.body))+''');rsha='''+repr(fx.receipt_sha)+'''
mode=(root/'scenario.txt').read_text()
class Transport:
 def open(self,request,timeout):
  with bridge.file_lock(work/'source-guard-admission.lock',wait=0):pass
  path=root/'transport-keys';prior=path.read_text().splitlines() if path.exists() else []
  prior.append(request.get_header('Authorization'));path.write_text('\\n'.join(prior))
  if mode=='lease_revoked':
   (work/'jobs'/args.run_id/'leases'/(m.sha(token.encode('ascii'))+'.json')).unlink()
   raise HTTPError(bridge.URL,503,'fixture',{},None)
  if mode=='failover' and len(prior)==1:raise HTTPError(bridge.URL,503,'fixture',{},None)
  return io.BytesIO(json.dumps({'choices':[{'message':{'content':'offline fixture draft'},'finish_reason':'stop'}]}).encode())
def stage(name,state,ident,rid,pid,vid):return receipt,rsha,body
def before_transport_wait():
 if mode=='stale_wait':(cache/'receipts'/rsha[:2]/(rsha+'.json')).write_bytes(b'corrupt')
 if mode=='held_wait':(root/'held').write_text('yes')
@contextlib.contextmanager
def guarded(rid):
 if (root/'held').exists():raise ValueError('rights_held')
 yield 'modrinth:abcd1234'
def fake_metered_open(request,key,before_send,timeout=90):
 before_transport_wait()
 return bridge.meter.send(key,before_send,lambda:Transport().open(request,timeout),wait=10)
socket.socket=lambda *a,**kw:(_ for _ in ()).throw(AssertionError('network forbidden'))
with mock.patch.object(m.builder.capture,'identity',return_value=identity),mock.patch.object(m.builder,'verified_stage',side_effect=stage),mock.patch.object(m.builder,'guarded_record',side_effect=guarded,create=True),mock.patch.object(bridge,'metered_open',side_effect=fake_metered_open):
 try:print(json.dumps(m.run(args.record_id,args.receipt_sha256,run_id=args.run_id,lease_token=token,keys=['synthetic1','synthetic2'])))
 except Exception as exc:
  path=work/'jobs'/args.run_id/'leases'/(m.sha(token.encode('ascii'))+'.json');data=json.loads(path.read_bytes()) if path.exists() else {}
  detail={'type':type(exc).__name__,'error':str(exc),'ppid':os.getppid(),'lease_parent':data.get('parent_pid'),'parent_live':m.parent_process_live(data.get('parent_pid'),data.get('parent_created')),'token_length':len(token)}
  (root/'fixture-error').write_text(json.dumps(detail));raise
''')
  job=fx.work/'jobs'/fx.runid;job.mkdir(parents=True,exist_ok=True)
  (job/'canary-mode.json').write_text(json.dumps({'schema':'eog-nvidia-batch/v1','mode':'concurrent_batch_v1','run_id':fx.runid,'after':'','limit':1}))
  patches=[mock.patch.object(scheduler,'ROOT',fx.root),mock.patch.object(scheduler,'STATE',fx.work/'jobs'),mock.patch.object(scheduler,'CHILD',worker),mock.patch.object(scheduler,'LIVE_ENABLED',True),mock.patch.object(child,'LIVE_ENABLED',True),mock.patch.object(scheduler.coordinator,'COORD',fx.root/'jar'),mock.patch.object(scheduler.coordinator,'SCHEDULER_LOCK',fx.root/'limits/research-scheduler.lock'),mock.patch.object(scheduler,'source_complete',return_value=True),mock.patch.object(scheduler,'jar_safe',return_value=True),mock.patch.object(bridge,'STATE',fx.root/'limiter'),mock.patch.object(bridge,'file_lock',side_effect=REAL_FILE_LOCK)]
  with contextlib.ExitStack() as stack:
   for p in patches:stack.enter_context(p)
   self.assertEqual(scheduler.work(fx.runid,batch=(str(),1)),'queue_processed')
   ledger=json.loads((fx.work/'jobs'/fx.runid/'checkpoint.json').read_bytes());row=ledger['records'][fx.rid]
   self.assertEqual(row['launches'],1)
   budget_path=fx.work/'attempts'/(child.sha(('eog-nvidia-record-budget/v1\n'+fx.rid).encode())+'.json')
   if scenario=='lease_revoked':
    self.assertEqual(row['status'],'deferred');self.assertEqual((fx.root/'transport-keys').read_text().splitlines(),['Bearer synthetic1']);self.assertEqual(json.loads(budget_path.read_bytes())['attempts'],1)
   elif scenario in ('stale_wait','held_wait'):
    self.assertEqual(row['status'],'deferred');self.assertFalse((fx.root/'transport-keys').exists());self.assertFalse(budget_path.exists())
    self.assertEqual(json.loads((fx.work/'runs'/(fx.runid+'.json')).read_bytes())['attempts'],0)
   else:
    self.assertEqual(row['status'],'candidate_unverified', (fx.root/'fixture-error').read_text() if (fx.root/'fixture-error').exists() else 'no fixture error')
    result=json.loads((fx.root/row['candidate']).read_bytes());self.assertEqual(result['content'],'offline fixture draft')
    expected=2 if scenario=='failover' else 1
    self.assertEqual(json.loads(budget_path.read_bytes())['attempts'],expected)
    self.assertEqual((fx.root/'transport-keys').read_text().splitlines(),['Bearer synthetic1','Bearer synthetic2'][:expected])
    with mock.patch.object(scheduler.subprocess,'Popen',side_effect=AssertionError('repeated child')):
     self.assertEqual(scheduler.work(fx.runid,batch=(str(),1)),'queue_processed')
    self.assertEqual(json.loads(budget_path.read_bytes())['attempts'],expected)
 def test_success_and_resume(self):self.exercise('success')
 def test_first_key_failure_reserves_again_before_next_send(self):self.exercise('failover')
 def test_source_changes_during_rate_wait_never_send(self):self.exercise('stale_wait')
 def test_rights_change_during_rate_wait_never_send(self):self.exercise('held_wait')
 def test_lease_revoked_after_first_failure_prevents_failover(self):self.exercise('lease_revoked')

if __name__=='__main__':unittest.main()















