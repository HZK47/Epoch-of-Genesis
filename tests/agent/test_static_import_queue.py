import contextlib,hashlib,importlib.util,io,json,os,subprocess,sys,tempfile,threading,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));MODULE=Path(os.environ.get('EOG_TEST_STATIC_QUEUE',str(ROOT/'tools/agent/static_import_queue.py')))
spec=importlib.util.spec_from_file_location('static_import_queue',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
REAL_RIGHTS_SNAPSHOT=m.rights_snapshot_fingerprint
rid='manifest:000001'
def value():return [{'record_id':rid,'artifact_sha256':'a'*64,'report_sha256':'b'*64,'receipt_sha256':'c'*64,'artifact_source_url':'https://example.org/mod.jar','report_project_path':'.cache/agent/static-jar-evidence-pass/reports/manifest-000001--'+'a'*64+'--'+'b'*64+'.json'}]
class Tests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.t.cleanup);self.root=Path(self.t.name);self.state=self.root/'state';self.state.mkdir();research=self.root/'research.jsonl';research.write_bytes(b'original');self.research=research
  for name,path in {'STATE':self.state,'LEDGER':self.state/'ledger.json','PROGRESS':self.state/'progress.json','STOP':self.state/'stop.requested','LEASE':self.state/'active-child.json','RESEARCH':research}.items():
   p=mock.patch.object(m,name,path);p.start();self.addCleanup(p.stop)
  p=mock.patch.object(m,'candidates',return_value=[rid]);p.start();self.addCleanup(p.stop)
  p=mock.patch.object(m,'discovery_fingerprint',return_value='f'*64);p.start();self.addCleanup(p.stop)
  p=mock.patch.object(m,'rights_snapshot_fingerprint',return_value='e'*64);p.start();self.addCleanup(p.stop)
  p=mock.patch.object(m,'imported_finding_hash',return_value='c'*64);p.start();self.addCleanup(p.stop)
 def test_progress_is_bound_to_supervisor_token(self):
  with mock.patch.object(m,'RUN_TOKEN','a'*32):
   self.assertEqual(m.run_once(resolve=lambda r:[],launch=lambda *a:self.fail('must not launch')),'pass_finished')
  self.assertEqual(json.loads(m.PROGRESS.read_text())['run_token'],'a'*32)
 def test_rights_owner_receipt_and_capture_changes_change_snapshot(self):
  root=self.root;owner=root/'docs/spec/csv';owner.mkdir(parents=True);artifact=root/'.cache/mod-research/artifacts';artifact.mkdir(parents=True)
  for name in ('mod_manifest.csv','mods_excluded.csv','mods_reserve.csv'):(owner/name).write_text('Mod,Link\n',encoding='utf8')
  receipt=artifact/('manifest-000001--'+'a'*64+'.json');receipt.write_text('first')
  gate={'binding':{'policy_sha256':'a'*64},'content_sha256':{'research':'b'*64},'artifact_names_sha256':'c'*64,'capture_names_sha256':'d'*64,'capture_state_versions':{},'receipt_files':{},'capture_files':{}}
  with mock.patch.object(m,'rights_snapshot_fingerprint',new=REAL_RIGHTS_SNAPSHOT),mock.patch.object(m,'ROOT',root),mock.patch.object(m.state_gate,'hold',side_effect=lambda **kw:contextlib.nullcontext()),mock.patch.object(m.rights,'guarded_metadata',side_effect=lambda **kw:contextlib.nullcontext(gate)),mock.patch.object(m.rights,'check_unchanged'):
   first=m.rights_snapshot_fingerprint();(owner/'mod_manifest.csv').write_text('Mod,Link\nNew,https://example.org\n');second=m.rights_snapshot_fingerprint();self.assertNotEqual(first,second)
   receipt.write_text('changed receipt');third=m.rights_snapshot_fingerprint();self.assertNotEqual(second,third)
   gate['capture_files']={'synthetic-receipt':'e'*64};fourth=m.rights_snapshot_fingerprint();self.assertNotEqual(third,fourth)
 def test_checkpoint_retry_refuses_changed_baseline(self):
  path=self.state/'progress.json';path.write_bytes(b'old');calls=[]
  def fail(*args):calls.append(1);e=PermissionError('fixture');e.winerror=5;raise e
  def mutate(_):path.write_bytes(b'other')
  with mock.patch.object(m.batch,'atomic',side_effect=fail),mock.patch.object(m.time,'sleep',side_effect=mutate):
   with self.assertRaisesRegex(ValueError,'checkpoint_changed_during_retry'):m.atomic(path,{'new':1})
  self.assertEqual(len(calls),1);self.assertEqual(path.read_bytes(),b'other')
 def test_verified_merge_is_journaled_and_not_repeated(self):
  calls=[]
  def launch(r,b):calls.append((r,b));return 0,{'status':'verified_merge','changed':True,'baseline_sha256':b,'records':1}
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=launch),'pass_finished')
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=launch),'pass_finished');self.assertEqual(len(calls),1)
  state=m.ledger_read();self.assertIsNone(state['pending']);self.assertEqual(next(iter(state['records'].values()))['state'],'imported')
  self.assertEqual(calls[0][1],hashlib.sha256(b'original').hexdigest())
 def test_only_explicit_transient_retry_is_bounded(self):
  calls=[]
  def launch(r,b):calls.append(1);return 2,{'state':'deferred','reason':'resource_busy_before_merge','retryable':True}
  for _ in range(3):m.run_once(resolve=lambda r:value(),launch=launch)
  self.assertEqual(len(calls),2);row=next(iter(m.ledger_read()['records'].values()));self.assertEqual((row['attempts'],row['state']),(2,'deferred'))
 def test_ambiguous_premerge_open_failure_is_bounded_to_two(self):
  calls=[]
  def launch(r,b):calls.append(1);return 2,{'state':'deferred','reason':'resource_open_unavailable_before_merge','retryable':True}
  for _ in range(3):m.run_once(resolve=lambda r:value(),launch=launch)
  self.assertEqual(len(calls),2);self.assertEqual(next(iter(m.ledger_read()['records'].values()))['state'],'deferred')
 def test_locked_prepublication_timeout_retry_budget_is_bounded(self):
  calls=[]
  def launch(r,b):calls.append(1);return 2,{'state':'deferred','reason':'locked_prepare_timeout_before_publication','retryable':True,'diagnostic':{'stage':'import_prepare_locked','exception_class':'TimeoutError','errno':110}}
  for _ in range(3):m.run_once(resolve=lambda r:value(),launch=launch)
  self.assertEqual(len(calls),2);row=next(iter(m.ledger_read()['records'].values()));self.assertEqual((row['attempts'],row['state']),(2,'deferred'))
 def test_locked_timeout_without_exact_stage_fails_closed(self):
  outcome={'state':'deferred','reason':'locked_prepare_timeout_before_publication','retryable':True,'diagnostic':{'stage':'merge_replace','exception_class':'TimeoutError'}}
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=lambda *a:(2,outcome)),'reconciliation_required');self.assertIsNotNone(m.ledger_read()['pending'])
 def test_baseline_retry_uses_new_current_hash(self):
  calls=[]
  def launch(r,b):
   calls.append(b)
   if len(calls)==1:self.research.write_bytes(b'changed');return 2,{'state':'deferred','reason':'overlay_baseline_changed','retryable':True}
   return 0,{'status':'verified_merge','changed':True,'baseline_sha256':b,'records':1}
  m.run_once(resolve=lambda r:value(),launch=launch);m.run_once(resolve=lambda r:value(),launch=launch)
  self.assertEqual(calls,[hashlib.sha256(b'original').hexdigest(),hashlib.sha256(b'changed').hexdigest()])
 def test_busy_rights_snapshot_is_retryable_and_claims_nothing(self):
  with mock.patch.object(m,'rights_snapshot_fingerprint',side_effect=TimeoutError('fixture')):
   self.assertEqual(m.run_once(resolve=lambda r:self.fail('resolve must not run')),'snapshot_retryable')
  self.assertFalse(m.LEDGER.exists());self.assertEqual(json.loads(m.PROGRESS.read_text())['reason'],'rights_gate_busy')
 def test_unrelated_rights_snapshot_error_fails_closed(self):
  with mock.patch.object(m,'rights_snapshot_fingerprint',side_effect=ValueError('invalid_policy')):
   with self.assertRaisesRegex(ValueError,'invalid_policy'):m.run_once(resolve=lambda r:self.fail('resolve must not run'))
  self.assertFalse(m.LEDGER.exists())
 def test_held_and_missing_evidence_never_launch(self):
  def held(r):raise ValueError('rights held')
  self.assertEqual(m.run_once(resolve=held,launch=lambda *a:self.fail('must not launch')),'pass_finished')
  self.assertEqual(json.loads(m.PROGRESS.read_text())['unavailable'],1);self.assertEqual(m.ledger_read()['discovery'][rid]['state'],'deferred');self.assertIsNone(m.ledger_read()['pending'])
 def test_imported_candidates_not_reaudited_after_unrelated_overlay_changes(self):
  ids=['manifest:000001','manifest:000002','manifest:000003'];round_key=['d'*64];calls=[]
  def resolve(r):
   v=value()[0];v['record_id']=r;v['report_project_path']=v['report_project_path'].replace('manifest-000001',r.replace(':','-'));return [v]
  def launch(r,b):
   calls.append(r);self.research.write_text('overlay-'+str(len(calls)))
   return 0,{'status':'verified_merge','changed':True,'baseline_sha256':b,'records':1}
  with mock.patch.object(m,'candidates',return_value=ids),mock.patch.object(m,'discovery_fingerprint',side_effect=lambda *a:round_key[0]):
   for marker in ('d','e','f','a'):
    round_key[0]=marker*64;m.run_once(max_records=1,resolve=resolve,launch=launch)
  self.assertEqual(calls,ids);state=m.ledger_read();self.assertEqual(sum(x['state']=='imported' for x in state['records'].values()),3);self.assertEqual(len(state['records']),3)
 def test_removed_or_changed_import_requires_reconciliation_and_no_reimport(self):
  launches=[]
  def launch(r,b):launches.append(r);return 0,{'status':'verified_merge','changed':True,'baseline_sha256':b,'records':1}
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=launch),'pass_finished')
  with mock.patch.object(m,'imported_finding_hash',return_value='d'*64):
   self.assertEqual(m.run_once(resolve=lambda r:value(),launch=launch),'reconciliation_required')
  self.assertEqual(launches,[rid]);self.assertEqual(json.loads(m.PROGRESS.read_text())['reason'],'imported_finding_unverified')
 def test_finding_presence_guard_detects_removal_and_full_content_change(self):
  source=value()[0];finding={'field':'validated_static_jar_declarations','source_url':source['artifact_source_url'],'summary':'Literal SHA-256 '+source['report_sha256']+'. Audit','scope':'one'}
  spec2=importlib.util.spec_from_file_location('static_import_queue_unpatched',MODULE);unpatched=importlib.util.module_from_spec(spec2);spec2.loader.exec_module(unpatched)
  with mock.patch.object(unpatched.importer,'_guard_evidence_read',side_effect=lambda r:contextlib.nullcontext()),mock.patch.object(unpatched.batch,'read_rows',return_value=[{'record_id':rid,'findings':[finding]}]):
   original=unpatched.imported_finding_hash(rid,value());finding['scope']='changed';self.assertNotEqual(original,unpatched.imported_finding_hash(rid,value()))
   finding.clear()
   with self.assertRaisesRegex(ValueError,'imported_finding_unavailable'):unpatched.imported_finding_hash(rid,value())
 def test_existing_findings_are_stably_reused_without_claiming_import(self):
  calls=[];round_key=['d'*64]
  def launch(r,b):calls.append(r);return 0,{'status':'empty','skipped':[{'reason':'audit_already_in_canonical_findings'}]}
  with mock.patch.object(m,'discovery_fingerprint',side_effect=lambda *a:round_key[0]):
   for marker in ('d','e','f'):
    round_key[0]=marker*64;self.assertEqual(m.run_once(resolve=lambda r:value(),launch=launch),'pass_finished')
  rows=list(m.ledger_read()['records'].values());self.assertEqual(calls,[rid]);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['state'],'already_present')
 def test_imported_candidate_is_rechecked_for_rights_after_snapshot_change(self):
  m.run_once(resolve=lambda r:value(),launch=lambda r,b:(0,{'status':'verified_merge','changed':True,'baseline_sha256':b,'records':1}))
  with mock.patch.object(m,'discovery_fingerprint',return_value='d'*64):
   m.run_once(resolve=lambda r:(_ for _ in ()).throw(ValueError('rights held')),launch=lambda *a:self.fail('held candidate relaunched'))
  self.assertEqual(m.ledger_read()['discovery'][rid]['state'],'deferred')
 def test_repaired_inputs_reenable_deferred_candidate_with_same_artifact(self):
  calls=[]
  def fail(r,b):calls.append(1);return 2,{'state':'deferred','reason':'rights_or_evidence_unavailable','retryable':False}
  m.run_once(resolve=lambda r:value(),launch=fail);m.run_once(resolve=lambda r:value(),launch=fail);self.assertEqual(len(calls),1)
  with mock.patch.object(m,'discovery_fingerprint',return_value='d'*64):m.run_once(resolve=lambda r:value(),launch=fail)
  self.assertEqual(len(calls),2)
 def test_process_exit_during_discovery_has_bounded_resume(self):
  script=self.root/'crash.py'
  script.write_text("import importlib.util,os\nfrom pathlib import Path\ns=importlib.util.spec_from_file_location('q',"+repr(str(MODULE))+");m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\nstate=Path("+repr(str(self.state))+");m.STATE=state;m.LEDGER=state/'ledger.json';m.PROGRESS=state/'progress.json';m.STOP=state/'stop.requested';m.LEASE=state/'active-child.json';m.RESEARCH=Path("+repr(str(self.research))+");m.candidates=lambda:["+repr(rid)+"];m.rights_snapshot_fingerprint=lambda:'e'*64;m.discovery_fingerprint=lambda *a:'f'*64\nm.run_once(resolve=lambda r:os._exit(17))\n",encoding='utf8')
  proc=subprocess.run([sys.executable,'-I','-B',str(script)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=15)
  self.assertEqual(proc.returncode,17,proc.stderr.decode(errors='replace'));self.assertEqual(m.ledger_read()['discovery'][rid]['state'],'started')
  called=[]
  def launch(r,b):called.append(1);return 0,{'status':'verified_merge','changed':True,'baseline_sha256':b,'records':1}
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=launch),'pass_finished');self.assertEqual(called,[1])
 @unittest.skipUnless(os.name=='nt','Windows lock serialization')
 def test_stop_request_during_resume_is_not_lost(self):
  self.state.mkdir(exist_ok=True);m.STOP.write_text('{}');entered=threading.Event();release=threading.Event();stopped=threading.Event();failures=[]
  def slow_clear():
   entered.set()
   if not release.wait(5):raise TimeoutError('fixture')
   m.STOP.unlink(missing_ok=True)
  def resume():
   try:
    with m.worker_control(True):stopped.wait(5)
   except Exception as exc:failures.append(str(exc))
  def stop():
   try:m.request_stop()
   except Exception as exc:failures.append(str(exc))
   finally:stopped.set()
  with mock.patch.object(m,'clear_stop',side_effect=slow_clear):
   first=threading.Thread(target=resume);first.start();self.assertTrue(entered.wait(3))
   second=threading.Thread(target=stop);second.start();self.assertFalse(stopped.wait(.3));release.set()
   second.join(5);first.join(5)
  self.assertFalse(first.is_alive());self.assertFalse(second.is_alive());self.assertEqual(failures,[]);self.assertTrue(m.STOP.exists())
 def test_held_discovery_not_retried_without_changed_input(self):
  calls=[]
  def held(r):calls.append(r);raise ValueError('rights held')
  m.run_once(resolve=held,launch=lambda *a:self.fail('must not launch'));m.run_once(resolve=held,launch=lambda *a:self.fail('must not launch'))
  self.assertEqual(calls,[rid])
  with mock.patch.object(m,'discovery_fingerprint',return_value='e'*64):m.run_once(resolve=held,launch=lambda *a:self.fail('must not launch'))
  self.assertEqual(calls,[rid,rid])
 def test_transient_discovery_has_bounded_retry_budget(self):
  calls=[]
  def busy(r):calls.append(r);raise TimeoutError('fixture')
  for _ in range(3):m.run_once(resolve=busy,launch=lambda *a:self.fail('must not launch'))
  self.assertEqual(calls,[rid,rid]);self.assertEqual(m.ledger_read()['discovery'][rid]['state'],'deferred')
 def test_quarantine_never_relaunches_after_unrelated_snapshot_changes(self):
  state=m.ledger_read();state['records']['a'*64]={'record_id':rid,'attempts':1,'state':'quarantined','diagnostic':{'stage':'import_prepare_locked','exception_class':'TimeoutError'}};m.atomic(m.LEDGER,state)
  for marker in ('a','b','c'):
   with mock.patch.object(m,'discovery_fingerprint',return_value=marker*64):
    self.assertEqual(m.run_once(resolve=lambda r:self.fail('quarantine must not inspect'),launch=lambda *a:self.fail('quarantine must not launch')),'pass_finished')
  self.assertEqual(m.ledger_read()['records']['a'*64]['attempts'],1)
 def test_ambiguous_failure_preserves_pending_and_never_retries(self):
  def launch(r,b):raise TimeoutError('unknown outcome')
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=launch),'reconciliation_required')
  self.assertIsNotNone(m.ledger_read()['pending'])
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=lambda *a:self.fail('must not retry')),'reconciliation_required')
 def test_ambiguous_merge_keeps_only_bounded_sanitized_diagnostic(self):
  def launch(r,b):return 2,{'state':'deferred','reason':'merge_outcome_unverified','retryable':False,'diagnostic':{'stage':'merge_replace','exception_class':'PermissionError','winerror':32,'private':'sensitive'}}
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=launch),'reconciliation_required')
  self.assertIsNotNone(m.ledger_read()['pending']);progress=json.loads(m.PROGRESS.read_text());self.assertEqual(progress['diagnostic'],{'stage':'merge_replace','exception_class':'PermissionError','winerror':32});self.assertNotIn('sensitive',json.dumps(progress))
  self.assertEqual(m.run_once(resolve=lambda r:self.fail('must not retry'),launch=lambda *a:self.fail('must not retry')),'reconciliation_required')
  self.assertEqual(json.loads(m.PROGRESS.read_text())['diagnostic'],{'stage':'merge_replace','exception_class':'PermissionError','winerror':32});self.assertIsNotNone(m.ledger_read()['pending'])
  self.assertIsNone(m.safe_child_diagnostic({'stage':'private','exception_class':'PermissionError'}));self.assertIsNone(m.safe_child_diagnostic({'stage':[],'exception_class':'PermissionError'}))
  diag=m.safe_child_diagnostic({'stage':'import_prepare_compare','exception_class':'ValueError','detail':'locked_audit_unavailable','sensitive':'hidden'});self.assertEqual(diag,{'stage':'import_prepare_compare','exception_class':'ValueError','detail':'locked_audit_unavailable'})
  self.assertNotIn('detail',m.safe_child_diagnostic({'stage':'import_prepare_compare','exception_class':'ValueError','detail':'private'}))
 def test_candidate_changed_after_merge_requires_reconciliation(self):
  calls=[]
  def resolve(r):
   calls.append(1);v=value()
   if len(calls)>1:v[0]['receipt_sha256']='d'*64
   return v
  def launch(r,b):return 0,{'status':'verified_merge','changed':True,'baseline_sha256':b,'records':1}
  self.assertEqual(m.run_once(resolve=resolve,launch=launch),'reconciliation_required')
  self.assertIsNotNone(m.ledger_read()['pending'])
 def test_child_baseline_mismatch_requires_reconciliation(self):
  def launch(r,b):return 0,{'status':'verified_merge','changed':True,'baseline_sha256':'f'*64,'records':1}
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=launch),'reconciliation_required')
  self.assertIsNotNone(m.ledger_read()['pending'])
 def test_deferred_preparation_diagnostic_survives_pass_in_ledger(self):
  def launch(r,b):return 2,{'state':'deferred','reason':'rights_or_evidence_unavailable','retryable':False,'diagnostic':{'stage':'prep_candidate_lookup','exception_class':'ValueError','detail':'rights_inputs_open_failed','secret':'private'}}
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=launch),'pass_finished');record=next(iter(m.ledger_read()['records'].values()))
  self.assertEqual(record['state'],'deferred');self.assertEqual(record['diagnostic'],{'stage':'prep_candidate_lookup','exception_class':'ValueError','detail':'rights_inputs_open_failed'});self.assertNotIn('private',json.dumps(record))
 def test_empty_with_nonduplicate_skips_stays_deferred(self):
  m.run_once(resolve=lambda r:value(),launch=lambda *a:(0,{'status':'empty','skipped':[{'reason':'rights_held'}]}))
  self.assertEqual(next(iter(m.ledger_read()['records'].values()))['state'],'deferred')
 def test_empty_duplicate_is_not_claimed_as_import(self):
  m.run_once(resolve=lambda r:value(),launch=lambda *a:(0,{'status':'empty','skipped':[{'reason':'audit_already_in_canonical_findings'}]}))
  self.assertEqual(next(iter(m.ledger_read()['records'].values()))['state'],'already_present')
 @unittest.skipUnless(os.name=='nt','Windows Job child')
 def test_real_job_handoff_runs_fake_adapter_and_records_dead_child(self):
  script=self.root/'fake_adapter.py'
  script.write_text('import json,sys\nprint(json.dumps({"status":"verified_merge","changed":True,"argv":sys.argv[1:]}))\n')
  with mock.patch.object(m,'ADAPTER',script):
   code,out=m.invoke(rid,'d'*64)
  self.assertEqual(code,0);self.assertEqual(out['status'],'verified_merge');self.assertEqual(out['argv'],[rid,'--merge','--expected-sha256','d'*64]);self.assertTrue(m.prior_child_dead())
 @unittest.skipUnless(os.name=='nt','Windows Job child')
 def test_timed_out_fake_adapter_is_terminated(self):
  script=self.root/'fake_sleep.py';script.write_text('import time\ntime.sleep(60)\n')
  with mock.patch.object(m,'ADAPTER',script),mock.patch.object(m,'CHILD_SECONDS',.3):
   with self.assertRaises(TimeoutError):m.invoke(rid,'d'*64)
  self.assertTrue(m.prior_child_dead())
 def test_deadline_and_stop_prevent_launch(self):
  self.assertEqual(m.run_once(resolve=lambda r:value(),launch=lambda *a:self.fail('must not run'),deadline=0),'watch_deadline')
  m.STOP.write_text('{}');self.assertEqual(m.run_once(resolve=lambda r:value(),launch=lambda *a:self.fail('must not run')),'stopped')
if __name__=='__main__':unittest.main(verbosity=2)