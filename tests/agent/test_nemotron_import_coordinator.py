import contextlib, hashlib, importlib.util, json, os, subprocess, sys, tempfile, time, types, unittest
from pathlib import Path
from unittest import mock

ROOT=Path('C:/EoG')
spec=importlib.util.spec_from_file_location('nemotron_import_coordinator',ROOT/'tools/agent/nemotron_import_coordinator.py')
c=importlib.util.module_from_spec(spec); spec.loader.exec_module(c)

class CoordinatorTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp'); self.addCleanup(self.temp.cleanup); self.base=Path(self.temp.name)
  self.patches=[]
  for name,value in [('RUN',self.base),('RESULTS',self.base/'results'),('COORD',self.base/'coordinator'),('PROGRESS',self.base/'coordinator/progress.json'),('LEDGER',self.base/'coordinator/processed.json'),('SCHEDULER_LOCK',self.base/'scheduler.lock'),('STOP',self.base/'stop.requested')]:
   patcher=mock.patch.object(c,name,value); patcher.start(); self.patches.append(patcher)
  self.addCleanup(lambda:[x.stop() for x in reversed(self.patches)])
 def test_snapshot_prerequisite_and_expected_baseline_interface_fail_closed(self):
  fake=types.SimpleNamespace()
  with mock.patch.dict(sys.modules,{'nemotron_import':fake}):
   with self.assertRaisesRegex(RuntimeError,'snapshot_audit_not_ready'): c.worker('snapshot',[])
   fake.IMMUTABLE_SNAPSHOT_ENFORCED=True; fake.snapshot_safety_self_check=lambda:False
   with self.assertRaisesRegex(RuntimeError,'snapshot_self_check_failed'): c.worker('snapshot',[])
   fake.snapshot_safety_self_check=lambda:True; fake.merge_verified=lambda ids:None
   with self.assertRaisesRegex(RuntimeError,'expected_baseline_interface_missing'): c.worker('snapshot',[])
   fake.merge_verified=lambda ids,expected_sha256=None:{'status':'verified_merge','baseline_sha256':expected_sha256}
   self.assertEqual(c.worker('merge',['manifest:000001'],'a'*64)['baseline_sha256'],'a'*64)
 def test_live_scheduler_byte_lock_not_stale_status(self):
  c.SCHEDULER_LOCK.write_bytes(b'0'); self.assertFalse(c.scheduler_active())
  ready=self.base/'ready'
  code=('import os,sys,time,pathlib; f=open(sys.argv[1],"r+b"); f.seek(0); '
        'exec("if os.name == \\\"nt\\\":\\n import msvcrt; msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)\\nelse:\\n import fcntl; fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)"); '
        'pathlib.Path(sys.argv[2]).write_text("ready"); time.sleep(30)')
  proc=subprocess.Popen([sys.executable,'-c',code,str(c.SCHEDULER_LOCK),str(ready)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=os.name!='nt',creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0)
  try:
   deadline=time.monotonic()+8
   while not ready.exists() and proc.poll() is None and time.monotonic()<deadline: time.sleep(.05)
   self.assertTrue(ready.exists(),'lock fixture did not start'); self.assertTrue(c.scheduler_active())
  finally:
   if proc.poll() is None: c.run_bounded.stop_tree(proc)
  self.assertFalse(c.scheduler_active())
 def test_pending_transaction_blocks_restart_and_error_preserves_details(self):
  old={'state':'refreshing','pending_transaction':True,'baseline_sha256':'a'*64,'post_merge_sha256':'b'*64,'record_ids':['manifest:000001']}
  c.atomic(c.PROGRESS,old)
  with mock.patch.object(c,'coordinator_lock',return_value=contextlib.nullcontext()),mock.patch.object(c,'scheduler_active') as active:
   with self.assertRaisesRegex(RuntimeError,'pending_transaction_requires_reconciliation'): c.main()
   active.assert_not_called()
  c.record_error(RuntimeError('operation_failed')); saved=json.loads(c.PROGRESS.read_text(encoding='utf-8'))
  self.assertTrue(saved['pending_transaction']); self.assertEqual(saved['baseline_sha256'],'a'*64); self.assertEqual(saved['post_merge_sha256'],'b'*64); self.assertEqual(saved['record_ids'],['manifest:000001'])
 def test_duplicate_coordinator_never_changes_active_checkpoint(self):
  c.atomic(c.PROGRESS,{'state':'merging','pending_transaction':True,'record_ids':['manifest:000001']}); before=c.PROGRESS.read_bytes()
  c.record_error(RuntimeError('coordinator_already_running')); self.assertEqual(c.PROGRESS.read_bytes(),before)
 def test_failed_merge_leaves_pending_journal_and_refuses_restart(self):
  rid='manifest:000001'; baseline='a'*64
  def call(mode,ids=(),expected=None):
   if mode=='snapshot': return {'status':'snapshot_ready'}
   raise RuntimeError('operation_failed')
  with mock.patch.object(c,'coordinator_lock',return_value=contextlib.nullcontext()),mock.patch.object(c,'scheduler_active',return_value=True),mock.patch.object(c,'scan_bounded',return_value=([(rid,'f'*64)],{})),mock.patch.object(c,'call_worker',side_effect=call),mock.patch.object(c,'check_index'),mock.patch.object(c,'eligible_ids',return_value=([rid],baseline,{})),mock.patch.object(c,'overlay_sha',return_value=baseline):
   with self.assertRaisesRegex(RuntimeError,'operation_failed'): c.main()
   c.record_error(RuntimeError('operation_failed'))
   saved=json.loads(c.PROGRESS.read_text(encoding='utf-8'))
   self.assertTrue(saved['pending_transaction']); self.assertEqual(saved['record_ids'],[rid]); self.assertEqual(saved['baseline_sha256'],baseline)
   with self.assertRaisesRegex(RuntimeError,'pending_transaction_requires_reconciliation'): c.main()
 def test_failure_checkpoint_preserves_pending_and_safe_operation_label(self):
  c.atomic(c.PROGRESS,{'state':'refreshing','pending_transaction':True,'baseline_sha256':'a'*64,'record_ids':['manifest:000001']})
  with mock.patch.object(c,'bounded',side_effect=RuntimeError('secret-raw-child-output')):
   try: c.check_index()
   except c.OperationError as exc: c.record_error(exc)
   else: self.fail('expected operation failure')
  text=c.PROGRESS.read_text(encoding='utf-8'); value=json.loads(text)
  self.assertEqual(value['operation'],'index_check'); self.assertEqual(value['reason'],'operation_failed')
  self.assertTrue(value['pending_transaction']); self.assertEqual(value['record_ids'],['manifest:000001'])
  self.assertEqual(value['baseline_sha256'],'a'*64); self.assertNotIn('secret-raw-child-output',text)
 def test_worker_exception_type_is_allowlisted_and_persisted_without_message(self):
  c.atomic(c.PROGRESS,{'state':'merging','pending_transaction':True,'baseline_sha256':'a'*64,'record_ids':['manifest:000001']})
  code='import json,sys; print(json.dumps({"status":"error","error_code":"worker_error","category":"PermissionError","message":"SECRET_SENTINEL"})); sys.exit(1)'
  try:c.operation('import_merge',c.bounded,[sys.executable,'-c',code],10,True)
  except c.OperationError as exc:c.record_error(exc)
  else:self.fail('expected worker failure')
  text=c.PROGRESS.read_text(encoding='utf-8');saved=json.loads(text)
  self.assertEqual(saved['operation'],'import_merge');self.assertEqual(saved['worker_exception_type'],'PermissionError')
  self.assertTrue(saved['pending_transaction']);self.assertNotIn('SECRET_SENTINEL',text)
 def test_malformed_worker_error_code_is_sanitized_with_operation_label(self):
  for malformed in ([],{},['SECRET_SENTINEL'],{'SECRET_SENTINEL':1}):
   with self.subTest(malformed=malformed):
    response=json.dumps({'status':'error','error_code':malformed,'category':'PermissionError'})
    code='import sys; print('+repr(response)+'); sys.exit(1)'
    try:c.operation('import_merge',c.bounded,[sys.executable,'-c',code],10,True)
    except c.OperationError as exc:c.record_error(exc)
    else:self.fail('expected worker failure')
    text=c.PROGRESS.read_text(encoding='utf-8');saved=json.loads(text)
    self.assertEqual(saved['operation'],'import_merge');self.assertEqual(saved['reason'],'operation_failed')
    self.assertNotIn('SECRET_SENTINEL',text)
 def test_worker_permission_stage_is_allowlisted_without_leaking_values(self):
  for stage,expected in (('merge_replace','merge_replace'),('SECRET_SENTINEL',None),(['SECRET_SENTINEL'],None)):
   with self.subTest(stage=stage):
    response=json.dumps({'status':'error','error_code':'worker_error','category':'PermissionError','stage':stage})
    code='import sys; print('+repr(response)+'); sys.exit(1)'
    try:c.operation('import_merge',c.bounded,[sys.executable,'-c',code],10,True)
    except c.OperationError as exc:c.record_error(exc)
    else:self.fail('expected worker failure')
    text=c.PROGRESS.read_text(encoding='utf-8');saved=json.loads(text)
    self.assertEqual(saved.get('worker_exception_stage'),expected);self.assertNotIn('SECRET_SENTINEL',text)
 def test_unknown_worker_exception_type_is_not_persisted(self):
  code='import json,sys; print(json.dumps({"status":"error","error_code":"worker_error","category":"SECRET_SENTINEL"})); sys.exit(1)'
  try:c.operation('import_merge',c.bounded,[sys.executable,'-c',code],10,True)
  except c.OperationError as exc:c.record_error(exc)
  else:self.fail('expected worker failure')
  text=c.PROGRESS.read_text(encoding='utf-8');self.assertNotIn('SECRET_SENTINEL',text)
  self.assertNotIn('worker_exception_type',json.loads(text))
 def test_snapshot_failure_label_retains_safe_gate_reason(self):
  with mock.patch.object(c,'bounded',side_effect=RuntimeError('snapshot_audit_not_ready')):
   try: c.call_worker('snapshot')
   except c.OperationError as exc: c.record_error(exc)
   else: self.fail('expected prerequisite failure')
  value=json.loads(c.PROGRESS.read_text(encoding='utf-8'))
  self.assertEqual(value['operation'],'import_snapshot'); self.assertEqual(value['reason'],'snapshot_audit_not_ready')
 def test_streaming_output_limit_terminates_noisy_child(self):
  code='import sys,time; sys.stdout.buffer.write(b\"x\"*2000000); sys.stdout.flush(); time.sleep(30)'
  with self.assertRaisesRegex(RuntimeError,'operation_output_oversized'): c.bounded([sys.executable,'-c',code],10)
 def test_result_scan_checks_identity_and_ignores_unverified_model_text(self):
  c.RESULTS.mkdir(); path=c.RESULTS/'manifest-000001.json'
  path.write_text(json.dumps({'record_id':'manifest:000001','model_output':'ignored','evidence':{'artifacts':[{'status':'audited_static_only'}]}}),encoding='utf-8')
  batch,skipped=c.scan({}); self.assertEqual(batch[0][0],'manifest:000001'); self.assertEqual(skipped,{})
  self.assertEqual(c.scan({'manifest:000001':batch[0][1]})[0],[])
  path.write_text('{"record_id":"manifest:000001","record_id":"manifest:000002"}',encoding='utf-8')
  with self.assertRaises(ValueError): c.scan({})
 def test_explicit_rights_hold_is_recorded_without_audit(self):
  c.RESULTS.mkdir(); path=c.RESULTS/'manifest-000001.json'
  path.write_text(json.dumps({'record_id':'manifest:000001','status':'rights_held'}),encoding='utf-8')
  batch,skipped=c.scan({}); self.assertEqual(batch[0][0],'manifest:000001'); self.assertEqual(skipped,{})
 def test_changed_queue_identity_stops_before_any_import(self):
  c.RESULTS.mkdir(); path=c.RESULTS/'manifest-000001.json'
  path.write_text(json.dumps({'record_id':'manifest:000001','status':'queue_identity_changed'}),encoding='utf-8')
  with self.assertRaisesRegex(RuntimeError,'queue_identity_changed'): c.scan({})
 def test_rights_held_is_quarantined_with_exact_result_digest(self):
  result={'status':'prepared','manifest':{'canonical_research_sha256':'a'*64,'records':0,'provenance':[],'skipped':[{'record_id':'manifest:000001','reason':'invalid_or_unavailable_evidence','categories':['rights_held'],'result_sha256':'x'}]}}
  with mock.patch.object(c,'call_worker',return_value=result):
   ids,_,outcomes=c.eligible_ids([('manifest:000001','x')])
  self.assertEqual(ids,[]);self.assertEqual(outcomes['manifest:000001']['categories'],['rights_held']);self.assertEqual(outcomes['manifest:000001']['outcome'],'quarantined_evidence')
 def test_scan_is_a_bounded_child_and_does_not_pass_ledger_in_argv(self):
  with mock.patch.object(c,'bounded',return_value={'batch':[],'skipped':{}}) as call:
   self.assertEqual(c.scan_bounded(),([],{}))
  args=call.call_args.args
  self.assertEqual(args[1],120); self.assertIn('--scan-worker',args[0]); self.assertEqual(len(args[0]),3)
 def test_scan_child_rejects_invalid_output_identity(self):
  with mock.patch.object(c,'bounded',return_value={'batch':[['../unsafe','a'*64]],'skipped':{}}):
   with self.assertRaisesRegex(RuntimeError,'invalid_scan_result'): c.scan_bounded()
 def test_overlay_fingerprint_runs_in_bounded_child(self):
  expected=hashlib.sha256((ROOT/'docs/research/research-findings.jsonl').read_bytes()).hexdigest()
  self.assertEqual(c.overlay_sha(),expected)
 def test_stale_overlay_stops_before_derived_writes(self):
  with mock.patch.object(c,'overlay_sha',return_value='a'*64),mock.patch.object(c,'bounded') as calls:
   with self.assertRaisesRegex(RuntimeError,'overlay_changed_before_rebuild'): c.refresh_index('b'*64)
   calls.assert_not_called()
 def test_successful_pass_does_final_scan_after_scheduler_exits(self):
  rid='manifest:000001'; old='a'*64; new='b'*64
  def call(mode,ids=(),expected=None):
   if mode=='snapshot': return {'status':'snapshot_ready'}
   if mode=='merge': return {'status':'verified_merge','baseline_sha256':old}
   raise AssertionError(mode)
  with mock.patch.object(c,'coordinator_lock',return_value=contextlib.nullcontext()),mock.patch.object(c,'scheduler_active',side_effect=[True,True,False]),mock.patch.object(c,'scan_bounded',side_effect=[([(rid,'f'*64)],{}),([],{}),([],{})]),mock.patch.object(c,'call_worker',side_effect=call),mock.patch.object(c,'check_index') as check,mock.patch.object(c,'eligible_ids',return_value=([rid],old,{})),mock.patch.object(c,'overlay_sha',side_effect=[old,new]),mock.patch.object(c,'refresh_index') as refresh:
   self.assertEqual(c.main(),0); self.assertEqual(check.call_count,2); refresh.assert_called_once_with(new)
  self.assertEqual(json.loads(c.PROGRESS.read_text())['state'],'finished'); self.assertEqual(json.loads(c.LEDGER.read_text())[rid],{'sha256':'f'*64,'outcome':'merged_verified_static'})
 def test_mixed_valid_and_invalid_audit_prepare_separately(self):
  good,bad='manifest:000001','manifest:000002';one,two='1'*64,'2'*64
  manifest={'canonical_research_sha256':'a'*64,'records':1,'provenance':[{'record_id':good,'result_sha256':one}],'skipped':[{'record_id':bad,'reason':'invalid_or_unavailable_evidence','categories':['audit_contains_errors'],'result_sha256':two}]}
  with mock.patch.object(c,'call_worker',return_value={'status':'prepared','manifest':manifest}):
   ids,_,outcomes=c.eligible_ids([(good,one),(bad,two)])
  self.assertEqual(ids,[good]);self.assertEqual(outcomes[bad]['categories'],['audit_contains_errors'])
 def test_changed_valid_provenance_digest_fails_closed(self):
  rid='manifest:000001';manifest={'canonical_research_sha256':'a'*64,'records':1,'provenance':[{'record_id':rid,'result_sha256':'b'*64}],'skipped':[]}
  with mock.patch.object(c,'call_worker',return_value={'status':'prepared','manifest':manifest}):
   with self.assertRaisesRegex(RuntimeError,'invalid_snapshot_provenance'):c.eligible_ids([(rid,'c'*64)])
 def test_changed_result_digest_fails_closed(self):
  rid='manifest:000001';manifest={'canonical_research_sha256':'a'*64,'records':0,'provenance':[],'skipped':[{'record_id':rid,'reason':'invalid_or_unavailable_evidence','categories':['rights_held'],'result_sha256':'b'*64}]}
  with mock.patch.object(c,'call_worker',return_value={'status':'prepared','manifest':manifest}):
   with self.assertRaisesRegex(RuntimeError,'invalid_snapshot_provenance'):c.eligible_ids([(rid,'c'*64)])
 def test_unknown_quarantine_category_fails_closed(self):
  with self.assertRaisesRegex(RuntimeError,'audit_rights_or_integrity_error'):c.quarantine_outcome(['SECRET_SENTINEL'])
 def test_mixed_batch_journals_quarantine_before_merge_and_commits_only_after_checks(self):
  good,bad='manifest:000001','manifest:000002';baseline='a'*64;after='b'*64;batch=[(good,'1'*64),(bad,'2'*64)]
  quarantine={'outcome':'quarantined_evidence','categories':['audit_contains_errors'],'observed_at':'2026-12-15T00:00:00+00:00'}
  def call(mode,ids=(),expected=None):
   if mode=='snapshot':return {'status':'snapshot_ready'}
   journal=json.loads(c.PROGRESS.read_text());self.assertEqual(journal['batch'],[list(x) for x in batch]);self.assertEqual(journal['deferred_outcomes'][bad],quarantine)
   self.assertFalse(c.LEDGER.exists());return {'status':'verified_merge','baseline_sha256':baseline}
  def refresh(sha):self.assertEqual(sha,after);self.assertFalse(c.LEDGER.exists())
  with mock.patch.object(c,'coordinator_lock',return_value=contextlib.nullcontext()),mock.patch.object(c,'scheduler_active',side_effect=[True,True,False]),mock.patch.object(c,'scan_bounded',side_effect=[(batch,{}),([],{}),([],{})]),mock.patch.object(c,'call_worker',side_effect=call),mock.patch.object(c,'check_index'),mock.patch.object(c,'eligible_ids',return_value=([good],baseline,{bad:quarantine})),mock.patch.object(c,'overlay_sha',side_effect=[baseline,after]),mock.patch.object(c,'refresh_index',side_effect=refresh):
   self.assertEqual(c.main(),0)
  ledger=json.loads(c.LEDGER.read_text());self.assertEqual(ledger[bad]['sha256'],'2'*64);self.assertEqual(ledger[bad]['outcome'],'quarantined_evidence');self.assertEqual(ledger[c.CONTROL]['consecutive'],0)
  self.assertEqual(json.loads(c.PROGRESS.read_text())['quarantine_total'],1)
 def test_mixed_batch_failed_merge_preserves_journal_and_no_ledger(self):
  good,bad='manifest:000001','manifest:000002';baseline='a'*64;batch=[(good,'1'*64),(bad,'2'*64)];quarantine={'outcome':'quarantined_evidence','categories':['rights_held'],'observed_at':'2026-12-15T00:00:00+00:00'}
  def call(mode,ids=(),expected=None):
   if mode=='snapshot':return {'status':'snapshot_ready'}
   raise RuntimeError('operation_failed')
  with mock.patch.object(c,'coordinator_lock',return_value=contextlib.nullcontext()),mock.patch.object(c,'scheduler_active',return_value=True),mock.patch.object(c,'scan_bounded',return_value=(batch,{})),mock.patch.object(c,'call_worker',side_effect=call),mock.patch.object(c,'check_index'),mock.patch.object(c,'eligible_ids',return_value=([good],baseline,{bad:quarantine})),mock.patch.object(c,'overlay_sha',return_value=baseline):
   with self.assertRaisesRegex(RuntimeError,'operation_failed'):c.main()
  saved=json.loads(c.PROGRESS.read_text());self.assertTrue(saved['pending_transaction']);self.assertEqual(saved['deferred_outcomes'][bad],quarantine);self.assertFalse(c.LEDGER.exists())
 def test_three_consecutive_quarantines_open_persistent_circuit(self):
  bad='manifest:000003';batch=[(bad,'3'*64)];quarantine={'outcome':'quarantined_evidence','categories':['audit_contains_errors'],'observed_at':'2026-12-15T00:00:00+00:00'}
  c.atomic(c.LEDGER,{c.CONTROL:{'consecutive':2}})
  with mock.patch.object(c,'coordinator_lock',return_value=contextlib.nullcontext()),mock.patch.object(c,'scheduler_active',return_value=True),mock.patch.object(c,'scan_bounded',return_value=(batch,{})),mock.patch.object(c,'call_worker',return_value={'status':'snapshot_ready'}) as call,mock.patch.object(c,'check_index'),mock.patch.object(c,'eligible_ids',return_value=([],'a'*64,{bad:quarantine})):
   with self.assertRaisesRegex(RuntimeError,'quarantine_circuit_open'):c.main()
   self.assertEqual(call.call_count,1)
   saved=json.loads(c.LEDGER.read_text());self.assertEqual(saved[c.CONTROL]['consecutive'],3);self.assertEqual(saved[bad]['sha256'],'3'*64)
   with self.assertRaisesRegex(RuntimeError,'quarantine_circuit_open'):c.main()
 def test_benign_no_audit_deferral_does_not_become_a_failure(self):
  result={'status':'prepared','manifest':{'canonical_research_sha256':'a'*64,'records':0,'provenance':[],'skipped':[{'record_id':'manifest:000001','reason':'invalid_or_unavailable_evidence','categories':['no_static_audit'],'result_sha256':'x'}]}}
  with mock.patch.object(c,'call_worker',return_value=result):
   ids,_,outcomes=c.eligible_ids([('manifest:000001','x')])
  self.assertEqual(ids,[]); self.assertEqual(outcomes['manifest:000001'],'deferred_no_eligible_static_audit')

if __name__=='__main__': unittest.main()
