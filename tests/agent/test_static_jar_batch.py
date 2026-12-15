import contextlib,ctypes,hashlib,importlib.util,json,os,pathlib,subprocess,sys,tempfile,time,types,unittest
from unittest import mock

ROOT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
MODULE=pathlib.Path(os.environ.get('EOG_TEST_STATIC_PASS',str(ROOT/'tools/agent/static_jar_batch.py')))
spec=importlib.util.spec_from_file_location('static_pass_test',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name)
  self.state=self.root/'.cache/agent/static-jar-evidence-pass';self.state.mkdir(parents=True)
  self.queue=self.state/'queue.json';self.stop=self.state/'stop.requested';self.progress=self.state/'progress.json'
  self.rid='manifest:000001';self.sha='a'*64;self.item={'record_id':self.rid,'name':'Sample','sha256':self.sha,'source_url':'https://example.org/a.jar','size_bytes':3,'path':'.cache/mod-research/artifacts/manifest-000001--'+self.sha+'.jar'}
  for key,value in [('ROOT',self.root),('STATE',self.state),('QUEUE',self.queue),('STOP',self.stop),('PROGRESS',self.progress),('CIRCUIT',self.state/'circuit.json'),('CATALOG',self.root/'catalog.jsonl'),('RESEARCH',self.root/'research.jsonl'),('ARTIFACTS',self.root/'.cache/mod-research/artifacts')]:
   patch=mock.patch.object(m,key,value);patch.start();self.addCleanup(patch.stop)
  def atomic(path,value):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value),encoding='utf8')
  patches=[mock.patch.object(m,'safe',side_effect=lambda p:p),mock.patch.object(m,'atomic',side_effect=atomic),mock.patch.object(m,'guarded',side_effect=lambda item:contextlib.nullcontext()),mock.patch.object(m,'startup_probe')]
  for patch in patches:patch.start();self.addCleanup(patch.stop)
 def test_queue_keeps_distinct_candidate_hashes_and_defers_duplicates(self):
  second=dict(self.item,sha256='b'*64,path=self.item['path'].replace(self.sha,'b'*64))
  q=m.prepare_rows([self.item,self.item,second,dict(self.item,source_url='https://example.org/a?secret=x')])
  self.assertEqual(q['items'],[second]);self.assertEqual({d['reason'] for d in q['predeferred']},{'ambiguous_catalog_candidate','unsupported_catalog_entry'})
 def test_manifest_candidates_precede_reserve_and_excluded(self):
  def item(rid):return dict(self.item,record_id=rid,path=self.item['path'].replace('manifest-000001',rid.replace(':','-')))
  values=[item('excluded:000001'),item('reserve:000001'),item('manifest:000002'),item('manifest:000001')]
  self.assertEqual([i['record_id'] for i in m.prepare_rows(values)['items']],['manifest:000001','manifest:000002','reserve:000001','excluded:000001'])
 def test_finite_batches_resume_without_revisiting_completed_candidates(self):
  items=[dict(self.item,record_id='manifest:%06d'%i,path=self.item['path'].replace('manifest-000001','manifest-%06d'%i)) for i in range(1,4)]
  queue={'schema':'eog-static-evidence-queue/v1','items':items,'predeferred':[]};self.queue.write_text(json.dumps(queue));calls=[]
  def inspect(item):calls.append(item['record_id']);return {'status':'audited_static_candidate','receipt_sha256':'c'*64}
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m,'evidence_binding',return_value='c'*64):
   self.assertEqual(m.run_batch(queue,2,inspect),'batch_complete');self.assertEqual(len(calls),2)
   self.assertEqual(m.run_batch(queue,2,inspect),'queue_exhausted');self.assertEqual(len(calls),3)
   self.assertEqual(m.run_batch(queue,2,inspect),'queue_exhausted');self.assertEqual(len(calls),3)
  self.assertEqual(json.loads((self.state/'batch-checkpoint.json').read_text())['next_index'],3)
 def test_held_record_has_explicit_deferral_without_result_read(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  @contextlib.contextmanager
  def denied(item):raise ValueError('rights_held');yield
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m,'guarded',side_effect=denied):
   self.assertEqual(m.run_batch(queue,1,lambda item:self.fail('must not inspect')),'queue_exhausted')
  path=self.state/'deferrals'/(m.item_key(self.item)+'.json');self.assertEqual(json.loads(path.read_text())['reason'],'rights_held')
  self.assertFalse((self.state/'results').exists())
 def test_batch_stop_and_invalid_checkpoint_do_not_inspect(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue));self.stop.write_text('{}')
  self.assertEqual(m.run_batch(queue,1,lambda item:self.fail('must not inspect')),'stopped');self.stop.unlink()
  (self.state/'batch-checkpoint.json').write_text('{}')
  with self.assertRaisesRegex(ValueError,'invalid_batch_checkpoint'):m.run_batch(queue,1,lambda item:self.fail('must not inspect'))
 def test_batch_refuses_queue_change_before_checkpoint(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  def inspect(item):self.queue.write_text('{}');return {'status':'audited_static_candidate','receipt_sha256':'c'*64}
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m,'evidence_binding',return_value='c'*64):
   with self.assertRaisesRegex(ValueError,'batch_result_invalid'):m.run_batch(queue,1,inspect)
  self.assertFalse((self.state/'batch-checkpoint.json').exists())
 def test_interrupted_batch_reuses_prior_result_before_advancing(self):
  items=[dict(self.item,record_id='manifest:%06d'%i,path=self.item['path'].replace('manifest-000001','manifest-%06d'%i)) for i in (1,2)]
  queue={'schema':'eog-static-evidence-queue/v1','items':items,'predeferred':[]};self.queue.write_text(json.dumps(queue));calls=[]
  def interrupt(item):
   calls.append(item['record_id'])
   if item['record_id']=='manifest:000002':raise KeyboardInterrupt()
   return {'status':'audited_static_candidate','receipt_sha256':'c'*64}
  def finish(item):calls.append(item['record_id']);return {'status':'audited_static_candidate','receipt_sha256':'c'*64}
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m,'evidence_binding',return_value='c'*64),mock.patch.object(m,'revalidate_cached'):
   with self.assertRaises(KeyboardInterrupt):m.run_batch(queue,2,interrupt)
   self.assertFalse((self.state/'batch-checkpoint.json').exists())
   self.assertEqual(m.run_batch(queue,2,finish),'queue_exhausted')
  self.assertEqual(calls,['manifest:000001','manifest:000002','manifest:000002'])
 def test_held_identity_prevents_any_receipt_or_jar_read(self):
  snap={'statuses':{self.rid:'held'}}
  real_guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(real_guard)
  with mock.patch.object(real_guard.state,'hold',return_value=contextlib.nullcontext()),mock.patch.object(real_guard.rights,'guarded_metadata',return_value=contextlib.nullcontext(snap)),mock.patch.object(real_guard,'raw',side_effect=AssertionError('held body read')):
   with self.assertRaisesRegex(ValueError,'rights_held'):
    with real_guard.guarded(self.item):real_guard.evidence_binding(self.item)
 def test_source_link_and_exact_receipt_are_required(self):
  path=self.root/self.item['path'];path.parent.mkdir(parents=True);path.write_bytes(b'abc')
  path.with_suffix('.json').write_text(json.dumps(self.item))
  row={'record_id':self.rid,'name':'Sample','findings':[{'source_url':self.item['source_url'],'summary':'verified candidate '+self.sha}]}
  with mock.patch.object(m.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(m.artifact_rights,'assert_allowed'),mock.patch.object(m.artifact_rights,'assert_named_path_allowed'),mock.patch.object(m,'read_rows',side_effect=lambda p:[self.item] if p==m.CATALOG else [row]):
   self.assertRegex(m.evidence_binding(self.item),r'^[a-f0-9]{64}$')
   row['findings']=[]
   with self.assertRaisesRegex(ValueError,'source_linked_finding_missing'):m.evidence_binding(self.item)
   row['findings']=[{'source_url':self.item['source_url'],'summary':self.sha}];path.with_suffix('.json').write_text(json.dumps(dict(self.item,name='Other')))
   with self.assertRaisesRegex(ValueError,'receipt_identity_mismatch'):m.evidence_binding(self.item)
 def test_report_identity_and_receipt_change_defer_before_publication(self):
  report={'schema':'eog-static-jar-audit/v1','errors':[],'artifact':{'record_id_supplied':self.rid,'sha256':self.sha,'source_url_supplied':self.item['source_url'],'size_bytes':3,'path':self.item['path']}}
  content=json.dumps(report).encode()
  with mock.patch.object(m,'guarded',side_effect=lambda item:contextlib.nullcontext()),mock.patch.object(m,'evidence_binding',side_effect=['first','changed']),mock.patch.object(m.importer,'literal_metadata',return_value={}),mock.patch.object(m.importer,'write_immutable') as write:
   with self.assertRaisesRegex(ValueError,'receipt_changed_during_audit'):m.inspect_one(self.item,lambda i:content)
   write.assert_not_called()
 def test_cached_success_rechecks_rights_before_opening_report(self):
  report_sha='b'*64;outcome={'report_sha256':report_sha,'receipt_sha256':'c'*64,'report':(m.STATE/'reports'/(m.item_key(self.item)+'--'+report_sha+'.json')).relative_to(m.ROOT).as_posix()}
  @contextlib.contextmanager
  def deny(_item):raise ValueError('rights_held');yield
  with mock.patch.object(m,'guarded',side_effect=deny),mock.patch.object(m,'raw',side_effect=AssertionError('held report opened')):
   with self.assertRaisesRegex(ValueError,'rights_held'):m.revalidate_cached(self.item,outcome)
 def test_same_size_artifact_swap_is_not_current_cached_audit(self):
  import snapshot_jar_audit as snapshot
  sha=hashlib.sha256(b'aaa').hexdigest();item=dict(self.item,sha256=sha,path=self.item['path'].replace(self.sha,sha))
  artifact=self.root/item['path'];artifact.parent.mkdir(parents=True);artifact.write_bytes(b'aaa')
  report={'schema':'eog-static-jar-audit/v1','errors':[],'artifact':{'record_id_supplied':self.rid,'sha256':sha,'source_url_supplied':item['source_url'],'size_bytes':3,'path':item['path']}}
  content=json.dumps(report).encode();report_sha=m.digest(content);saved=self.state/'reports'/(m.item_key(item)+'--'+report_sha+'.json');saved.parent.mkdir();saved.write_bytes(content)
  outcome={'report_sha256':report_sha,'receipt_sha256':'c'*64,'report':saved.relative_to(self.root).as_posix(),'projection':{}}
  snap={'statuses':{self.rid:'allowed'}}
  def recheck(_):snapshot.snapshot(str(artifact),self.rid,sha);return content
  with mock.patch.object(m,'evidence_binding',return_value='c'*64),mock.patch.object(m.importer,'literal_metadata',return_value={}),mock.patch.object(snapshot,'ROOT',self.root),mock.patch.object(snapshot,'CACHE',artifact.parent),mock.patch.object(m.state,'hold',side_effect=lambda **kw:contextlib.nullcontext()),mock.patch.object(m.rights,'guarded_metadata',side_effect=lambda **kw:contextlib.nullcontext(snap)),mock.patch.object(m.rights,'check_unchanged'),mock.patch.object(snapshot.artifact_rights,'load_current_policy',return_value={}),mock.patch.object(snapshot.artifact_rights,'assert_allowed'),mock.patch.object(snapshot.artifact_rights,'assert_named_path_allowed'):
   m.revalidate_cached(item,outcome,recheck)
   artifact.write_bytes(b'bbb')
   with self.assertRaisesRegex(ValueError,'Snapshot hash mismatch'):m.revalidate_cached(item,outcome,recheck)
 def test_interrupted_claim_has_only_one_remaining_retry(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()):
   with self.assertRaises(KeyboardInterrupt):m.work(queue,lambda i:(_ for _ in ()).throw(KeyboardInterrupt()))
   path=self.state/'results'/(m.item_key(self.item)+'.json');self.assertEqual(json.loads(path.read_text())['attempts'][0]['status'],'started')
   with mock.patch.object(m,'evidence_binding',return_value='c'*64):self.assertEqual(m.work(queue,lambda i:{'status':'audited_static_candidate','receipt_sha256':'c'*64}),'queue_exhausted')
   attempts=json.loads(path.read_text())['attempts'];self.assertEqual([x['status'] for x in attempts],['started','audited_static_candidate'])
   self.assertEqual(m.work(queue,lambda i:(_ for _ in ()).throw(AssertionError('repeated'))),'queue_exhausted')
 def test_busy_phase_never_claims_or_reads_candidate(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  def sleep(_):self.stop.write_text('{}')
  with mock.patch.object(m,'phase_locks',side_effect=m.PhaseBusy),mock.patch.object(m.time,'sleep',side_effect=sleep),mock.patch.object(m,'inspect_one',side_effect=AssertionError('must not read')):
   self.assertEqual(m.work(queue),'stopped')
  self.assertFalse((self.state/'results').exists())
 def test_stop_precedes_any_claim(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue));self.stop.write_text('{}')
  with mock.patch.object(m,'phase_locks',side_effect=AssertionError('lock acquired')):self.assertEqual(m.work(queue),'stopped')
 def test_deferred_explicit_resume_bounded_to_two(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue));calls=[]
  def fail(i):calls.append(1);raise ValueError('rights_held')
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()):
   m.work(queue,fail);m.work(queue,fail);m.work(queue,fail,retry_deferred=True);m.work(queue,fail,retry_deferred=True)
  self.assertEqual(len(calls),2)
 def test_phase_locks_use_shared_nonblocking_order_and_reject_orphan(self):
  held=[]
  @contextlib.contextmanager
  def lock(path,wait=0):
   self.assertEqual(wait,0);held.append(path)
   try:yield
   finally:held.pop()
  @contextlib.contextmanager
  def coordinator():
   held.append('jar')
   try:yield
   finally:held.pop()
  jobs=self.root/'.cache/agent/nvidia-source-bound/jobs'
  module=types.SimpleNamespace(STATE=jobs,STATIC_AUDIT_LEASE_CHECK='eog-static-audit-child/v1',global_orphan_exists=lambda:False)
  with mock.patch.object(m,'JOBS',jobs),mock.patch.object(m.jar,'SCHEDULER_LOCK',self.root/'scheduler.lock'),mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m.jar,'coordinator_lock',side_effect=coordinator),mock.patch.dict(sys.modules,{'nvidia_source_bound_scheduler':module}):
   with m.phase_locks():
    self.assertEqual([str(x) if x!='jar' else x for x in held],[str(self.root/'.cache/agent/modrinth-source-queue/supervisor.lock'),str(self.root/'.cache/agent/modrinth-candidate-queue/worker.lock'),str(self.root/'.cache/agent/modrinth-source-queue/worker.lock'),'jar',str(self.root/'scheduler.lock'),str(jobs/'global-scheduler.lock')])
   module.global_orphan_exists=lambda:True
   with self.assertRaises(m.PhaseBusy):
    with m.phase_locks():self.fail('orphan allowed')
  self.assertFalse(held)
 def test_child_output_is_capped_without_opening_a_real_jar(self):
  original=subprocess.Popen
  class FakeJob:
   def close(self):pass
  def fake(args):
   self.assertEqual(args[args.index('--max-classes')+1],'4096')
   return original([sys.executable,'-c','import sys;sys.stdout.write("x"*1000);sys.stdout.flush()'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL),FakeJob()
  with mock.patch.object(m,'MAX_REPORT',100),mock.patch.object(m,'TIMEOUT',10),mock.patch.object(m,'start_audit_process',side_effect=fake):
   with self.assertRaisesRegex(m.AuditInfrastructureError,'audit_child_failed|audit_timeout_or_output_limit'):m.audit_child(self.item)
 def test_work_never_opens_opaque_held_result(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  path=self.state/'results'/(m.item_key(self.item)+'.json');path.parent.mkdir();path.write_bytes(b'opaque held bytes')
  original=m.raw
  def raw(p,*args):
   if p==path:raise AssertionError('held result opened')
   return original(p,*args)
  @contextlib.contextmanager
  def deny(_item):raise ValueError('rights_held');yield
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m,'guarded',side_effect=deny),mock.patch.object(m,'raw',side_effect=raw):
   self.assertEqual(m.work(queue),'queue_exhausted')
  self.assertEqual(json.loads(self.progress.read_text())['counts']['deferred'],1)
 def test_rights_change_before_projection_publication_preserves_only_claim(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue));calls=[]
  @contextlib.contextmanager
  def guard(_):
   calls.append(1)
   if len(calls)==2:raise ValueError('rights_held')
   yield
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m,'guarded',side_effect=guard):
   self.assertEqual(m.work(queue,lambda i:{'status':'audited_static_candidate','receipt_sha256':'c'*64,'projection':{'private':'fixture'}}),'queue_exhausted')
  path=self.state/'results'/(m.item_key(self.item)+'.json');data=json.loads(path.read_text())
  self.assertEqual(data['attempts'],[{'status':'started'}]);self.assertNotIn('projection',path.read_text())
 def test_initial_read_and_claim_remain_under_one_guard(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue));events=[];inside=[False];original=m.atomic
  @contextlib.contextmanager
  def guard(_):
   self.assertFalse(inside[0]);inside[0]=True;events.append('enter')
   try:yield
   finally:inside[0]=False;events.append('exit')
  def atomic(path,value):
   if path.parent.name=='results':self.assertTrue(inside[0]);events.append('result_write')
   return original(path,value)
  def invoke(item):
   self.assertFalse(inside[0]);self.assertEqual(events,['enter','result_write','exit']);return {'status':'deferred','reason':'fixture'}
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m,'guarded',side_effect=guard),mock.patch.object(m,'atomic',side_effect=atomic):
   self.assertEqual(m.work(queue,invoke),'queue_exhausted')
  self.assertEqual(events,['enter','result_write','exit','enter','result_write','exit'])
 @unittest.skipUnless(os.name=='nt','Windows read-only file-sharing guard')
 def test_concurrent_policy_writer_blocked_until_claim_guard_releases(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  policy=self.root/'synthetic-policy.json';policy.write_text('allowed');events=[];original=m.atomic
  @contextlib.contextmanager
  def guard(_):
   locked=m.rights._WindowsGuard();locked.add(policy)
   try:yield
   finally:locked.close()
  def atomic(path,value):
   if path.parent.name=='results' and not events:
    try:policy.write_text('held');events.append('writer_succeeded')
    except PermissionError:events.append('writer_blocked')
   return original(path,value)
  def invoke(_):
   self.assertEqual(events,['writer_blocked']);policy.write_text('held');return {'status':'deferred','reason':'fixture'}
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m,'guarded',side_effect=guard),mock.patch.object(m,'atomic',side_effect=atomic):
   self.assertEqual(m.work(queue,invoke),'queue_exhausted')
  self.assertEqual(policy.read_text(),'held')
 def test_rights_change_during_claim_aborts_before_audit(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  @contextlib.contextmanager
  def changed(_):
   yield
   raise ValueError('rights_inputs_changed')
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()),mock.patch.object(m,'guarded',side_effect=changed):
   with self.assertRaisesRegex(ValueError,'rights_inputs_changed'):m.work(queue,lambda _:self.fail('audit must not start'))
  path=self.state/'results'/(m.item_key(self.item)+'.json')
  self.assertEqual(json.loads(path.read_text())['attempts'],[{'status':'started'}])
 def test_invalid_previous_result_fails_closed_before_overwrite(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  path=self.state/'results'/(m.item_key(self.item)+'.json');path.parent.mkdir(parents=True);original=b'{"item":{},"attempts":[]}';path.write_bytes(original)
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()):
   with self.assertRaisesRegex(ValueError,'result_identity_changed'):m.work(queue,lambda _:self.fail('audit must not start'))
  self.assertEqual(path.read_bytes(),original)
 @unittest.skipUnless(os.name=='nt','Windows kill-on-close job')
 def test_generic_job_hard_parent_crash_kills_child_and_descendant(self):
  target=self.root/'sleeper.py';pids=self.root/'pids.txt';parent=self.root/'parent.py'
  target.write_text("import os,pathlib,subprocess,sys,time\nc=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])\npathlib.Path(sys.argv[1]).write_text(str(os.getpid())+' '+str(c.pid))\ntime.sleep(60)\n")
  parent.write_text("import os,pathlib,sys,time\nsys.path.insert(0,sys.argv[1]);import nvidia_review_process as m\np,j=m.start(sys._base_executable,sys.argv[2],[sys.argv[3]],sys.argv[4],sys.argv[4])\ndeadline=time.monotonic()+8\nwhile not pathlib.Path(sys.argv[3]).exists() and time.monotonic()<deadline:time.sleep(.05)\nif not pathlib.Path(sys.argv[3]).exists():sys.exit(3)\nos._exit(0)\n")
  env=os.environ.copy();env['PYTHONPATH']=str(ROOT/'tools/agent')
  result=subprocess.run([sys.executable,str(parent),str(ROOT/'tools/agent'),str(target),str(pids),str(self.root)],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=20)
  self.assertEqual(result.returncode,0,result.stderr.decode(errors='replace'));self.assertTrue(pids.exists())
  kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];kernel.OpenProcess.restype=ctypes.c_void_p
  kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32];kernel.WaitForSingleObject.restype=ctypes.c_uint32;kernel.CloseHandle.argtypes=[ctypes.c_void_p]
  for pid in map(int,pids.read_text().split()):
   handle=kernel.OpenProcess(0x00100000,False,pid)
   if handle:
    try:self.assertEqual(kernel.WaitForSingleObject(handle,5000),0)
    finally:kernel.CloseHandle(handle)
 @unittest.skipUnless(os.name=='nt','Windows kill-on-close job')
 def test_hostile_sitecustomize_never_runs_in_audit_child(self):
  marker=self.root/'injected.txt';site=self.root/'hostile';site.mkdir();(site/'sitecustomize.py').write_text('from pathlib import Path; Path('+repr(str(marker))+').write_text("bad")')
  target=self.root/'benign.py';target.write_text('print("benign")')
  with mock.patch.dict(os.environ,{'PYTHONPATH':str(site),'PYTHONHOME':str(self.root/'bad-home'),'PYTHONPYCACHEPREFIX':str(self.root/'bad-cache')}):
   proc,job=m.start_audit_process([str(target)])
   try:
    output=proc.stdout.read();proc.stdout.close();self.assertEqual(proc.wait(timeout=10),0);self.assertIn(b'benign',output)
   finally:job.close()
  self.assertFalse(marker.exists());self.assertFalse((self.root/'bad-cache').exists())
 def test_unsafe_phase_and_internal_runtime_errors_are_not_contention(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  with mock.patch.object(m,'phase_locks',side_effect=RuntimeError('unsafe_reparse_path')):
   with self.assertRaisesRegex(RuntimeError,'unsafe_reparse_path'):m.work(queue)
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()):
   with self.assertRaisesRegex(RuntimeError,'internal_error'):m.work(queue,lambda i:(_ for _ in ()).throw(RuntimeError('internal_error')))
  with mock.patch.object(m,'safe',side_effect=RuntimeError('unsafe_reparse_path')):
   with self.assertRaisesRegex(RuntimeError,'unsafe_reparse_path'):
    with m.phase_locks():self.fail('unsafe lock accepted')
 def test_main_checkpoints_systemic_failure_as_blocked(self):
  self.queue.write_text('{}')
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lambda *a,**k:contextlib.nullcontext()),mock.patch.object(m,'work',side_effect=RuntimeError('unsafe')),mock.patch.object(sys,'argv',['static-pass','--work']):
   self.assertEqual(m.main(),2)
  self.assertEqual(json.loads(self.progress.read_text()),{'state':'blocked','error_category':'RuntimeError'})
 def test_malformed_attempt_is_rejected_without_being_counted(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  path=self.state/'results'/(m.item_key(self.item)+'.json');path.parent.mkdir();path.write_text(json.dumps({'item':self.item,'attempts':['malformed']}))
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()):
   with self.assertRaisesRegex(ValueError,'result_identity_changed'):m.work(queue)
 def test_startup_failure_happens_before_any_claim(self):
  queue={'schema':'eog-static-evidence-queue/v1','items':[self.item],'predeferred':[]};self.queue.write_text(json.dumps(queue))
  def fail():raise RuntimeError('startup_probe_failed')
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()):
   with self.assertRaisesRegex(RuntimeError,'startup_probe_failed'):m.work(queue,probe=fail)
  self.assertFalse((self.state/'results').exists())
 def test_repeated_infrastructure_failures_open_persistent_circuit(self):
  items=[dict(self.item,record_id='manifest:%06d'%i,path=self.item['path'].replace('manifest-000001','manifest-%06d'%i)) for i in range(1,4)]
  queue={'schema':'eog-static-evidence-queue/v1','items':items,'predeferred':[]};self.queue.write_text(json.dumps(queue));calls=[]
  def fail(item):calls.append(item['record_id']);raise m.AuditInfrastructureError('fixture')
  with mock.patch.object(m,'phase_locks',side_effect=lambda:contextlib.nullcontext()):
   self.assertEqual(m.work(queue,fail),'systemic_circuit_open');self.assertEqual(len(calls),2)
   self.assertEqual(m.work(queue,fail,retry_deferred=True),'systemic_circuit_open');self.assertEqual(len(calls),2)
 @unittest.skipUnless(os.name=='nt','Windows kill-on-close job')
 def test_actual_startup_probe_creates_durable_dead_child_lease(self):
  import nvidia_source_bound_scheduler as scheduler
  actual=importlib.util.module_from_spec(spec);spec.loader.exec_module(actual);actual.STATE=self.state
  actual.startup_probe()
  lease=json.loads((self.state/'active-child.json').read_text())
  self.assertEqual(lease['schema'],'eog-static-audit-child/v1')
  self.assertTrue(scheduler.original_process_dead(lease['pid'],lease['process_created']))
 @unittest.skipUnless(os.name=='nt','Windows child lease')
 def test_staged_scheduler_blocks_live_then_clears_crashed_parent_lease(self):
  scheduler_path=pathlib.Path(os.environ.get('EOG_TEST_SCHEDULER',str(ROOT/'tools/agent/nvidia_source_bound_scheduler.py'))) 
  self.assertTrue(scheduler_path.is_file(),'shared scheduler checker unavailable')
  target=self.root/'audit-fixture.py';ready=self.root/'ready';parent=self.root/'parent-lease.py'
  target.write_text("import pathlib,sys,time\npathlib.Path(sys.argv[1]).write_text('running')\ntime.sleep(60)\n")
  parent.write_text("import importlib.util,pathlib,sys,time\ns=importlib.util.spec_from_file_location('nvidia_source_bound_scheduler',sys.argv[2]);n=importlib.util.module_from_spec(s);sys.modules[s.name]=n;s.loader.exec_module(n)\ns=importlib.util.spec_from_file_location('fixture_static',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\nm.STATE=pathlib.Path(sys.argv[4])/'.cache/agent/static-jar-evidence-pass';m.STATE.mkdir(parents=True,exist_ok=True)\np,j=m.start_audit_process([sys.argv[3],sys.argv[5]])\ntime.sleep(60)\n")
  env=os.environ.copy();env['PYTHONPATH']=str(ROOT/'tools/agent')
  proc=subprocess.Popen([sys._base_executable,str(parent),str(MODULE),str(scheduler_path),str(target),str(self.root),str(ready)],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
  try:
   end=time.monotonic()+10
   while not ready.exists() and proc.poll() is None and time.monotonic()<end:time.sleep(.05)
   if not ready.exists():self.fail('fixture parent failed: '+(proc.stderr.read().decode(errors='replace') if proc.poll() is not None else 'timeout'))
   s=importlib.util.spec_from_file_location('fixture_scheduler',scheduler_path);scheduler=importlib.util.module_from_spec(s);s.loader.exec_module(scheduler)
   scheduler.ROOT=self.root;scheduler.STATE=self.root/'jobs';scheduler.STATE.mkdir()
   self.assertTrue(scheduler.global_orphan_exists())
   proc.kill();proc.wait(timeout=5)
   end=time.monotonic()+10
   while scheduler.global_orphan_exists() and time.monotonic()<end:time.sleep(.05)
   self.assertFalse(scheduler.global_orphan_exists())
  finally:
   if proc.poll() is None:proc.kill();proc.wait(timeout=5)
   proc.stderr.close()

if __name__=='__main__':unittest.main()
