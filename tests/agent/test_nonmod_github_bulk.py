import contextlib,importlib.util,json,os,pathlib,subprocess,tempfile,unittest
from unittest import mock

ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
MODULE=pathlib.Path(os.environ.get('EOG_TEST_BULK',str(ROOT/'tools/agent/nonmod_github_bulk.py')))
spec=importlib.util.spec_from_file_location('bulk_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
REAL_FINISHED_CHILD_DEAD=m.finished_child_dead

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name)
  self.state=self.root/'bulk';self.state.mkdir();self.research=self.root/'research.jsonl'
  self.rows=[{'record_id':'excluded:000001','name':'Excluded','research_list':'excluded','source_link':''},
   {'record_id':'manifest:000001','name':'Manifest','research_list':'manifest','source_link':''},
   {'record_id':'reserve:000001','name':'Reserve','research_list':'reserve','source_link':'https://example.com/x'},
   {'record_id':'manifest:000002','name':'Held','research_list':'manifest','source_link':''},
   {'record_id':'manifest:000003','name':'Modrinth','research_list':'manifest','source_link':'https://modrinth.com/mod/x'}]
  self.research.write_text(''.join(json.dumps(row)+'\n' for row in self.rows))
  patches=[mock.patch.object(m,'ROOT',self.root),mock.patch.object(m,'STATE',self.state),mock.patch.object(m,'QUEUE',self.state/'queue.json'),
   mock.patch.object(m,'STOP',self.state/'stop.requested'),mock.patch.object(m,'PROGRESS',self.state/'progress.json'),mock.patch.object(m,'LEASE',self.state/'active-child.json'),
   mock.patch.object(m.core,'RESEARCH',self.research),mock.patch.object(m.core.state,'hold',side_effect=lambda **kw:contextlib.nullcontext()),
   mock.patch.object(m.core.rights,'guarded_metadata',side_effect=lambda root:contextlib.nullcontext({'statuses':{'manifest:000002':'held'}})),
   mock.patch.object(m.core.rights,'check_unchanged'),mock.patch.object(m,'prior_child_dead',return_value=True),mock.patch.object(m,'finished_child_dead',return_value=True),
   mock.patch.object(m,'CANARY_STATE',self.root/'canary')]
  for patch in patches:patch.start();self.addCleanup(patch.stop)
 def prepared(self):
  queue=m.prepare();m.atomic(m.QUEUE,queue);return queue
 def child(self,item,qhash,status='queue_exhausted'):
  counts={'total':1,'candidate_only':0,'deferred':0 if status=='interrupted_requires_reconciliation' else 1,'interrupted':1 if status=='interrupted_requires_reconciliation' else 0}
  m.atomic(self.state/'child-result.json',{'schema':'eog-nonmod-bulk-child-result/v1','record_id':item['record_id'],'state':status,'queue_sha256':qhash,'counts':counts})
  return 'finished'
 def test_priority_all_rows_and_held_record_preserved(self):
  queue=self.prepared()
  self.assertEqual([row['record_id'] for row in queue['items']],['manifest:000001','manifest:000002','reserve:000001','excluded:000001'])
  self.assertEqual(queue['total'],4)
 def test_duplicate_or_reordered_or_modrinth_rows_rejected(self):
  queue=self.prepared()
  for items in ([queue['items'][0],queue['items'][0]],list(reversed(queue['items'])),[self.rows[-1]]):
   bad=dict(queue,items=items,total=len(items))
   with self.assertRaises(ValueError):m.validate_queue(bad)
 def test_finite_checkpoint_and_resume_do_not_repeat_completed(self):
  queue=self.prepared();called=[]
  def launch(item,qhash):called.append(item['record_id']);return self.child(item,qhash)
  self.assertEqual(m.work(queue,launch),'queue_exhausted');self.assertEqual(len(called),4)
  self.assertEqual(m.work(queue,lambda *a:self.fail('completed repeated')),'queue_exhausted')
  ledger=json.loads((self.state/'ledger.json').read_text());self.assertEqual(len(ledger['completed']),4)
 def test_circuit_or_interrupted_claim_stops_before_other_rows(self):
  queue=self.prepared();called=[]
  def launch(item,qhash):called.append(item['record_id']);return self.child(item,qhash,'provider_circuit_open')
  self.assertEqual(m.work(queue,launch),'provider_circuit_open');self.assertEqual(called,['manifest:000001'])
  self.assertFalse((self.state/'ledger.json').exists())
 def test_interrupted_row_is_preserved_and_resume_skips_it(self):
  queue=self.prepared();called=[];claim=self.state/'results/manifest-000001.json';claim.parent.mkdir();claim.write_bytes(b'opaque started claim')
  def launch(item,qhash):
   called.append(item['record_id'])
   if len(called)==1:return self.child(item,qhash,'interrupted_requires_reconciliation')
   raise KeyboardInterrupt()
  with self.assertRaises(KeyboardInterrupt):m.work(queue,launch)
  ledger=json.loads((self.state/'ledger.json').read_text())
  self.assertEqual(ledger['completed']['manifest:000001']['state'],'interrupted_requires_reconciliation')
  self.assertEqual(claim.read_bytes(),b'opaque started claim');resumed=[]
  def finish(item,qhash):resumed.append(item['record_id']);return self.child(item,qhash)
  self.assertEqual(m.work(queue,finish),'queue_exhausted')
  self.assertEqual(resumed,['manifest:000002','reserve:000001','excluded:000001']);self.assertEqual(claim.read_bytes(),b'opaque started claim')
 def test_interrupted_row_with_provider_circuit_stops_before_other_rows(self):
  queue=self.prepared();calls=[]
  def launch(item,qhash):
   calls.append(item['record_id']);m.atomic(self.state/'provider-circuit.json',{'schema':'eog-github-search-circuit/v1','queue_sha256':qhash,'consecutive':m.core.MAX_PROVIDER_ERRORS})
   return self.child(item,qhash,'interrupted_requires_reconciliation')
  self.assertEqual(m.work(queue,launch),'provider_circuit_open');self.assertEqual(calls,['manifest:000001']);self.assertFalse((self.state/'ledger.json').exists())
 def test_explicit_standalone_denial_and_ambiguous_claim_are_distinct(self):
  queue=self.prepared();canary=m.CANARY_STATE;canary.mkdir();item=self.rows[0]
  old={'schema':'eog-nonmod-github-canary/v1','record_limit':1,'items':[item]};m.atomic(canary/'queue.json',old)
  qhash=m.digest((canary/'queue.json').read_bytes());circuit={'schema':'eog-github-search-circuit/v1','queue_sha256':qhash,'consecutive':3};m.atomic(canary/'provider-circuit.json',circuit)
  self.assertEqual(m.work(queue,lambda *a:self.fail('denial bypass')),'standalone_provider_circuit_open')
  circuit['consecutive']=0;m.atomic(canary/'provider-circuit.json',circuit)
  calls=[]
  with mock.patch.object(m.core,'saved_result',return_value={'identity':item,'attempts':[{'status':'started'}]}):
   def launch(row,qhash):calls.append(row['record_id']);return self.child(row,qhash)
   self.assertEqual(m.work(queue,launch),'queue_exhausted')
  self.assertEqual(calls,['manifest:000001','manifest:000002','reserve:000001'])
  ledger=json.loads((self.state/'ledger.json').read_text());self.assertEqual(ledger['completed'][item['record_id']]['state'],'standalone_interrupted_unverified')
  with mock.patch.object(m.core,'saved_result',side_effect=ValueError('rights_held')):
   self.assertEqual(m.standalone_gate(),('standalone_evidence_unverified',item['record_id']))
 def test_wrong_child_checkpoint_cannot_advance_queue(self):
  queue=self.prepared()
  def launch(item,qhash):return self.child(item,'0'*64)
  with self.assertRaisesRegex(ValueError,'child_checkpoint_mismatch'):m.work(queue,launch)
  self.assertFalse((self.state/'ledger.json').exists())
 def test_invalid_child_counts_and_nonprefix_ledger_fail_closed(self):
  queue=self.prepared()
  def launch(item,qhash):
   m.atomic(self.state/'child-result.json',{'schema':'eog-nonmod-bulk-child-result/v1','record_id':item['record_id'],'state':'queue_exhausted','queue_sha256':qhash,'counts':{'total':1,'candidate_only':0,'deferred':0,'interrupted':0}})
   return 'finished'
  with self.assertRaisesRegex(ValueError,'invalid_child_counts'):m.work(queue,launch)
  qhash=m.current_queue()[1]
  m.atomic(self.state/'ledger.json',{'schema':'eog-nonmod-bulk-ledger/v1','queue_sha256':qhash,'completed':{'excluded:000001':{'state':'observed_or_deferred','counts':{'total':1,'candidate_only':0,'deferred':1,'interrupted':0}}}})
  with self.assertRaisesRegex(ValueError,'invalid_ledger'):m.work(queue,lambda *a:self.fail('must not send'))
 def test_unknown_orphan_or_stop_does_not_launch(self):
  queue=self.prepared()
  with mock.patch.object(m,'prior_child_dead',return_value=False):
   self.assertEqual(m.work(queue,lambda *a:self.fail('orphan bypass')),'child_live_or_unknown')
  m.STOP.write_text('{}');self.assertEqual(m.work(queue,lambda *a:self.fail('stop bypass')),'stopped')
 def test_changed_queue_or_ledger_fails_closed(self):
  queue=self.prepared();m.QUEUE.write_text('{}')
  with self.assertRaises(ValueError):m.work(queue,lambda *a:self.fail('queue bypass'))
 @unittest.skipUnless(os.name=='nt','Windows sharing-error fixture')
 def test_checkpoint_sharing_retry_preserves_baseline_and_is_bounded(self):
  path=self.state/'sample.json';path.write_text('{"old":true}');calls=[];original=m.core.atomic
  def transient(target,value):
   calls.append(1)
   if len(calls)==1:
    exc=PermissionError('fixture');exc.winerror=5;raise exc
   return original(target,value)
  with mock.patch.object(m.core,'atomic',side_effect=transient),mock.patch.object(m.time,'sleep'):
   m.atomic(path,{'new':True})
  self.assertEqual(len(calls),2);self.assertEqual(json.loads(path.read_text()),{'new':True})
  path.write_text('{"old":true}');calls.clear()
  def changed(target,value):
   calls.append(1);path.write_text('{"other":true}');exc=PermissionError('fixture');exc.winerror=5;raise exc
  with mock.patch.object(m.core,'atomic',side_effect=changed),mock.patch.object(m.time,'sleep'):
   with self.assertRaisesRegex(ValueError,'checkpoint_changed_during_retry'):m.atomic(path,{'new':True})
  self.assertEqual(len(calls),1);self.assertEqual(json.loads(path.read_text()),{'other':True})
  path.write_text('{"old":true}');calls.clear()
  def denied(target,value):calls.append(1);exc=PermissionError('fixture');exc.winerror=5;raise exc
  def mutate_during_sleep(_):path.write_text('{"during_sleep":true}')
  with mock.patch.object(m.core,'atomic',side_effect=denied),mock.patch.object(m.time,'sleep',side_effect=mutate_during_sleep):
   with self.assertRaisesRegex(ValueError,'checkpoint_changed_during_retry'):m.atomic(path,{'new':True})
  self.assertEqual(len(calls),1);self.assertEqual(json.loads(path.read_text()),{'during_sleep':True})
 def test_child_lease_requires_exact_record_and_process(self):
  queue=self.prepared();qhash=m.current_queue()[1]
  m.atomic(m.LEASE,{'schema':'eog-nonmod-bulk-child/v1','pid':3,'created':4,'parent_pid':5,'parent_created':6,
   'record_id':queue['items'][0]['record_id'],'queue_sha256':qhash,'token_sha256':m.digest(b'token')})
  with mock.patch.object(m.scheduler,'current_process_identity',return_value=(3,4)),mock.patch.object(m.scheduler,'original_process_dead',return_value=False):
   with self.assertRaisesRegex(ValueError,'child_identity_invalid'):m.run_child_record(queue['items'][0]['record_id'],qhash,'bad')
 def test_authorized_child_uses_canary_for_exact_record_and_full_queue_hash(self):
  queue=self.prepared();qhash=m.current_queue()[1];token='a'*64;rid=queue['items'][0]['record_id']
  m.atomic(m.LEASE,{'schema':'eog-nonmod-bulk-child/v1','pid':3,'created':4,'parent_pid':5,'parent_created':6,
   'record_id':rid,'queue_sha256':qhash,'token_sha256':m.digest(token.encode())})
  @contextlib.contextmanager
  def held(*args,**kwargs):raise TimeoutError('parent owns lock');yield
  def work(subset):
   self.assertEqual(subset['items'],[queue['items'][0]]);self.assertEqual(m.core.QUEUE,m.QUEUE)
   m.atomic(self.state/'child-progress.json',{'state':'queue_exhausted','queue_sha256':qhash,'counts':{'total':1,'candidate_only':0,'deferred':1,'interrupted':0}})
   return 'queue_exhausted'
  with mock.patch.object(m.scheduler,'current_process_identity',return_value=(3,4)),mock.patch.object(m.scheduler.child,'parent_process_live',return_value=True),mock.patch.object(m.core.nvidia_mcp,'file_lock',side_effect=held),mock.patch.object(m.core,'work',side_effect=work),mock.patch.object(m.core,'STATE'),mock.patch.object(m.core,'QUEUE'),mock.patch.object(m.core,'STOP'),mock.patch.object(m.core,'PROGRESS'):
   self.assertEqual(m.run_child_record(rid,qhash,token),'queue_exhausted')
 def test_invalid_parent_identity_never_starts_canary_work(self):
  queue=self.prepared();qhash=m.current_queue()[1];token='a'*64;rid=queue['items'][0]['record_id']
  m.atomic(m.LEASE,{'schema':'eog-nonmod-bulk-child/v1','pid':3,'created':4,'parent_pid':0,'parent_created':6,
   'record_id':rid,'queue_sha256':qhash,'token_sha256':m.digest(token.encode())})
  with mock.patch.object(m.scheduler,'current_process_identity',return_value=(3,4)),mock.patch.object(m.core,'work',side_effect=AssertionError('must not work')):
   with self.assertRaisesRegex(ValueError,'child_lease_invalid'):m.run_child_record(rid,qhash,token)
 @unittest.skipUnless(os.name=='nt','Windows parent liveness')
 def test_parent_access_denied_is_not_treated_as_live(self):
  import ctypes,types
  queue=self.prepared();qhash=m.current_queue()[1];token='a'*64;rid=queue['items'][0]['record_id']
  m.atomic(m.LEASE,{'schema':'eog-nonmod-bulk-child/v1','pid':3,'created':4,'parent_pid':123,'parent_created':456,
   'record_id':rid,'queue_sha256':qhash,'token_sha256':m.digest(token.encode())})
  kernel=types.SimpleNamespace(OpenProcess=mock.Mock(return_value=0),CloseHandle=mock.Mock(),WaitForSingleObject=mock.Mock(),GetProcessTimes=mock.Mock())
  with mock.patch.object(os,'getppid',return_value=123),mock.patch.object(ctypes,'WinDLL',return_value=kernel),mock.patch.object(m.scheduler,'current_process_identity',return_value=(3,4)),mock.patch.object(m.core,'work',side_effect=AssertionError('must not work')):
   self.assertFalse(m.scheduler.child.parent_process_live(123,456))
   with self.assertRaisesRegex(ValueError,'child_lease_invalid'):m.run_child_record(rid,qhash,token)
 @unittest.skipUnless(os.name=='nt','Windows job object fixture')
 def test_real_bounded_child_receives_lease_and_exits(self):
  queue=self.prepared();qhash=m.current_queue()[1];dummy=self.root/'dummy.py';marker=self.root/'ran'
  dummy.write_text("from pathlib import Path\nimport sys\nPath(__file__).with_name('ran').write_text(' '.join(sys.argv))\n")
  popen=subprocess.Popen;commands=[]
  def capture(args,*a,**kw):commands.append(args);return popen(args,*a,**kw)
  with mock.patch.object(m,'__file__',str(dummy)),mock.patch.object(m.secrets,'token_hex',return_value='a'*64),mock.patch.object(m.subprocess,'Popen',side_effect=capture):
   self.assertEqual(m.start_child(queue['items'][0],qhash),'finished')
  args=marker.read_text();self.assertNotIn('a'*64,args);self.assertNotIn('--token',args)
  self.assertTrue(commands);self.assertNotIn('a'*64,' '.join(map(str,commands[0])))
  lease=json.loads(m.LEASE.read_text());self.assertEqual(lease['token_sha256'],m.digest(('a'*64).encode()))
  self.assertTrue(m.scheduler.original_process_dead(lease['pid'],lease['created']))
 @unittest.skipUnless(os.name=='nt','Windows parent-child fixture')
 def test_real_parent_child_handoff_with_fake_canary(self):
  tools=self.root/'tools/agent';tools.mkdir(parents=True)
  (tools/'nonmod_github_bulk.py').write_bytes(MODULE.read_bytes())
  (tools/'nemotron_import_coordinator.py').write_text('def require_project_path(path): return None\n')
  (tools/'nvidia_review_process.py').write_text('')
  (tools/'nvidia_source_bound_scheduler.py').write_text("""import ctypes,os
from ctypes import wintypes as w
def current_process_identity():
 k=ctypes.WinDLL('kernel32',use_last_error=True);k.GetCurrentProcess.restype=w.HANDLE
 k.GetProcessTimes.argtypes=[w.HANDLE,ctypes.POINTER(w.FILETIME),ctypes.POINTER(w.FILETIME),ctypes.POINTER(w.FILETIME),ctypes.POINTER(w.FILETIME)]
 a=w.FILETIME();b=w.FILETIME();c=w.FILETIME();d=w.FILETIME()
 if not k.GetProcessTimes(k.GetCurrentProcess(),ctypes.byref(a),ctypes.byref(b),ctypes.byref(c),ctypes.byref(d)):raise OSError('fixture')
 return os.getpid(),(a.dwHighDateTime<<32)|a.dwLowDateTime
def original_process_dead(pid,created):return False
class child:
 @staticmethod
 def parent_process_live(pid,created):return type(pid) is int and pid>0 and type(created) is int and created>0 and os.getppid()==pid
""")
  (tools/'nonmod_github_canary.py').write_text("""import contextlib,hashlib,json,msvcrt,re,socket
from pathlib import Path
socket.socket=lambda *a,**k:(_ for _ in ()).throw(AssertionError('network forbidden'))
RID=re.compile(r'^(manifest|reserve|excluded):[0-9]{6}$')
class importer:
 @staticmethod
 def strict_json(data):return json.loads(data)
class nvidia_mcp:
 @staticmethod
 @contextlib.contextmanager
 def file_lock(path,wait=0):
  f=open(path,'a+b');f.seek(0)
  try:
   try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
   except OSError:raise TimeoutError('held')
   try:yield
   finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
  finally:f.close()
def atomic(path,value):
 path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value))
def work(subset):
 assert len(subset['items'])==1
 interrupted=subset['items'][0]['record_id']=='manifest:000001'
 status='interrupted_requires_reconciliation' if interrupted else 'queue_exhausted'
 atomic(PROGRESS,{'state':status,'queue_sha256':hashlib.sha256(QUEUE.read_bytes()).hexdigest(),'counts':{'total':1,'candidate_only':0,'deferred':0 if interrupted else 1,'interrupted':1 if interrupted else 0}})
 return status
""")
  state=self.root/'.cache/agent/nonmod-github-discovery-bulk';state.mkdir(parents=True)
  patches=[mock.patch.object(m,'__file__',str(tools/'nonmod_github_bulk.py')),mock.patch.object(m,'STATE',state),
   mock.patch.object(m,'QUEUE',state/'queue.json'),mock.patch.object(m,'STOP',state/'stop.requested'),
   mock.patch.object(m,'PROGRESS',state/'progress.json'),mock.patch.object(m,'LEASE',state/'active-child.json')]
  claim=state/'results/manifest-000001.json';claim.parent.mkdir();claim.write_bytes(b'opaque started claim')
  with contextlib.ExitStack() as stack:
   for patch in patches:stack.enter_context(patch)
   stack.enter_context(mock.patch.object(m,'finished_child_dead',side_effect=REAL_FINISHED_CHILD_DEAD))
   queue=self.prepared()
   with m.core.nvidia_mcp.file_lock(state/'worker.lock',wait=0):self.assertEqual(m.work(queue),'queue_exhausted')
  ledger=json.loads((state/'ledger.json').read_text());self.assertEqual(len(ledger['completed']),4)
  self.assertEqual(ledger['completed']['manifest:000001']['state'],'interrupted_requires_reconciliation');self.assertEqual(claim.read_bytes(),b'opaque started claim')

if __name__=='__main__':unittest.main()
