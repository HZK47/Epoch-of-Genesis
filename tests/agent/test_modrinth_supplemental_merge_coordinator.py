import contextlib, importlib.util, json, os, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT=Path('C:/EoG')
spec=importlib.util.spec_from_file_location('modrinth_supplemental_merge_coordinator',ROOT/'tools/agent/modrinth_supplemental_merge_coordinator.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);e=m.engine
REAL_SUPP_COMPLETED=m.supplemental_completed
REAL_REQUIRE_CODE=m.require_code

class SupplementalMergeTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name)
  self.state=self.base/'state';self.progress=self.state/'progress.json';self.ledger=self.state/'processed.json';self.stop=self.state/'stop.requested'
  self.supp=self.base/'supp';self.watch=self.base/'watch';self.primary=self.base/'primary';self.supp.mkdir();self.watch.mkdir();self.primary.mkdir()
  self.pp=self.primary/'progress.json';self.pl=self.primary/'processed.json';self.inspections=self.base/'inspections'
  self.item={'record_id':'manifest:000001','name':'Sample','research_list':'manifest','source_link':'https://modrinth.com/mod/sample-mod','project_id':None,'version_id':None,'lead_origin':'explicit_slug_lookup'}
  self.pid='AbCd1234';self.vid='Vrsn1234';self.lead={'record_id':self.item['record_id'],'project_id':self.pid,'version_id':self.vid}
  self.queue={'schema':'eog-modrinth-supplemental/v1','items':[self.item]};(self.supp/'queue.json').write_text(json.dumps(self.queue))
  self.binding={'schema':'eog-supplemental-candidate-binding/v1','queue_sha256':'a'*64,'queue_mtime_ns':1};(self.watch/'binding.json').write_text(json.dumps(self.binding))
  source=self.supp/'results'/'manifest-000001.json';source.parent.mkdir();source.write_text(json.dumps({'item':self.item,'attempts':[dict(status='captured',**self.lead)]}));self.source=source
  result={'status':'candidate_only','candidate_sha256':'b'*64,'manifest_sha256':'c'*64,'research_baseline_sha256':'d'*64}
  base='.cache/agent/modrinth-source-findings/candidates/manifest-000001--'+result['candidate_sha256'];result.update(candidate=base+'.jsonl',manifest=base+'--'+result['manifest_sha256']+'.json')
  self.result=result;watch_result=self.watch/'results'/'manifest-000001.json';watch_result.parent.mkdir();watch_result.write_text(json.dumps({'item':self.item,'capture':self.lead,'attempts':[result]}));self.watch_result=watch_result
  self.snapshot={'progress_sha256':'e'*64,'ledger_sha256':'f'*64,'queue_sha256':'1'*64,'module_sha256':{'fixture':'0'*64}}
  self.patches=[mock.patch.object(m,'STATE',self.state),mock.patch.object(m,'PROGRESS',self.progress),mock.patch.object(m,'LEDGER',self.ledger),mock.patch.object(m,'STOP',self.stop),
   mock.patch.object(m,'PRIMARY_STATE',self.primary),mock.patch.object(m,'PRIMARY_PROGRESS',self.pp),mock.patch.object(m,'PRIMARY_LEDGER',self.pl),
   mock.patch.object(m.supp_watch,'STATE',self.watch),mock.patch.object(m.supp_watch,'SOURCE',self.supp),mock.patch.object(m.supp_watch,'binding',return_value=self.binding),mock.patch.object(m,'require_code'),
   mock.patch.object(e,'INSPECTIONS',self.inspections),mock.patch.object(e.jar_coord,'COORD',self.base/'jar-coord'),mock.patch.object(e.jar_coord,'SCHEDULER_LOCK',self.base/'scheduler.lock')]
  # configure() changes these only in this test process; restore after each test.
  for name in ('STATE','PROGRESS','LEDGER','STOP','check_result_binding','producers_completed','call_worker'):
   self.patches.append(mock.patch.object(e,name,getattr(e,name)))
  for p in self.patches:p.start();self.addCleanup(p.stop)
 def test_freeze_binds_discovered_ids_and_both_receipt_hashes(self):
  frozen,_=m.frozen_candidates();entry=frozen['candidates'][0]
  self.assertEqual((entry['item']['project_id'],entry['item']['version_id']),(self.pid,self.vid))
  self.assertEqual(entry['item']['capture_receipt_sha256'],m.digest(self.source.read_bytes()));self.assertEqual(entry['result_sha256'],m.digest(self.watch_result.read_bytes()))
  m.check_supplemental_result(entry)
 def test_changed_capture_or_watcher_or_queue_binding_rejected(self):
  entry=m.frozen_candidates()[0]['candidates'][0]
  old=self.source.read_bytes();self.source.write_bytes(old+b' ')
  with self.assertRaisesRegex(ValueError,'watcher_result_changed'):m.check_supplemental_result(entry)
  self.source.write_bytes(old);old=self.watch_result.read_bytes();self.watch_result.write_bytes(old+b' ')
  with self.assertRaisesRegex(ValueError,'watcher_result_changed'):m.check_supplemental_result(entry)
  self.watch_result.write_bytes(old)
  with mock.patch.object(m.supp_watch,'binding',return_value={'queue_sha256':'other'}):
   with self.assertRaisesRegex(ValueError,'watcher_result_changed'):m.check_supplemental_result(entry)
 def test_mismatched_captured_ids_are_quarantined(self):
  data=json.loads(self.watch_result.read_text());data['capture']['version_id']='BADx1234';self.watch_result.write_text(json.dumps(data))
  frozen,_=m.frozen_candidates();self.assertEqual(frozen['candidates'],[]);self.assertEqual(frozen['prequarantined'][self.item['record_id']]['reason_code'],'watcher_result_changed')
 def test_stopped_circuit_or_stale_supplemental_producer_not_complete(self):
  a=self.supp/'progress.json';b=self.watch/'progress.json';b.write_text(json.dumps({'status':'producer_exited_final_scan_complete'}))
  for status in ('stopped','circuit_breaker','running'):
   a.write_text(json.dumps({'status':status}));os.utime(a,ns=(100,100));os.utime(b,ns=(200,200));self.assertFalse(REAL_SUPP_COMPLETED())
  a.write_text(json.dumps({'status':'queue_exhausted'}));os.utime(a,ns=(300,300));os.utime(b,ns=(200,200));self.assertFalse(REAL_SUPP_COMPLETED());os.utime(b,ns=(400,400));self.assertTrue(REAL_SUPP_COMPLETED())
 def test_primary_must_finish_and_account_for_exact_frozen_queue(self):
  frozen={'candidates':[{'item':{'record_id':'manifest:000001'},'result':{'candidate_sha256':'b'*64},'result_sha256':'c'*64}],'prequarantined':{}}
  self.pp.write_text(json.dumps({'state':'finished','pending_transaction':False,'queue_sha256':'a'*64}))
  self.pl.write_text(json.dumps({'queue_sha256':'a'*64,'completed':{},'quarantined':{}}))
  with mock.patch.object(e,'frozen_candidates',return_value=(frozen,'a'*64)):
   self.assertIsNone(m.primary_snapshot());self.pl.write_text(json.dumps({'queue_sha256':'a'*64,'completed':{'manifest:000001':'b'*64},'quarantined':{}}));self.assertIsNotNone(m.primary_snapshot())
   self.pp.write_text(json.dumps({'state':'error','pending_transaction':False,'queue_sha256':'a'*64}));self.assertIsNone(m.primary_snapshot())
 def test_supplemental_provenance_written_only_after_successful_merge(self):
  entry=m.frozen_candidates()[0]['candidates'][0];request={'mode':'merge','entries':[entry],'upstream_snapshot':self.snapshot}
  result={'status':'merged_batch','batch_sha256':'1'*64,'baseline_sha256':'2'*64,'post_merge_sha256':'3'*64}
  with mock.patch.object(e,'run_worker',return_value=result),mock.patch.object(m,'producer_snapshot_ok',return_value=True):out=m.run_worker(request)
  files=list(self.inspections.glob('verified-supplemental-*.json'));self.assertEqual(len(files),1);body=json.loads(files[0].read_bytes())
  self.assertEqual(body['batch_sha256'],'1'*64);self.assertEqual(body['records'][0]['capture_receipt_sha256'],m.digest(self.source.read_bytes()));self.assertEqual(body['records'][0]['watcher_result_sha256'],m.digest(self.watch_result.read_bytes()));self.assertEqual(out['supplemental_provenance_sha256'],m.digest(files[0].read_bytes()))
 def test_failed_postmerge_binding_does_not_write_sidecar(self):
  request={'mode':'merge','entries':[],'upstream_snapshot':self.snapshot};result={'status':'merged_batch','batch_sha256':'1'*64,'baseline_sha256':'2'*64,'post_merge_sha256':'3'*64}
  with mock.patch.object(e,'run_worker',return_value=result),mock.patch.object(m,'producer_snapshot_ok',return_value=False):
   with self.assertRaisesRegex(ValueError,'producer_completion_changed'):m.run_worker(request)
  self.assertFalse(self.inspections.exists())
 def test_code_change_after_child_merge_never_acknowledges_success(self):
  m.configure(self.snapshot)
  with mock.patch.object(m,'require_code',side_effect=[None,ValueError('validation_code_changed')]),mock.patch.object(e.jar_coord,'bounded',return_value={'status':'merged_batch','batch_sha256':'1'*64}):
   with self.assertRaisesRegex(ValueError,'validation_code_changed'):m.call_worker('merge',[],'2'*64,'3'*64)
  self.assertFalse(list(self.state.glob('.supp-worker-*.json')))
 def test_parent_worker_refuses_merge_success_without_supplemental_provenance(self):
  m.configure(self.snapshot)
  with mock.patch.object(e.jar_coord,'bounded',return_value={'status':'merged_batch','batch_sha256':'1'*64}):
   with self.assertRaisesRegex(ValueError,'supplemental_provenance_missing'):m.call_worker('merge',[],'2'*64,'3'*64)
  self.assertFalse(list(self.state.glob('.supp-worker-*.json')))
 def test_changed_validation_code_stops_waiter_before_producer_locks(self):
  @contextlib.contextmanager
  def lock(path,wait=0):yield
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m,'module_manifest',side_effect=[{'engine':'a'},{'engine':'b'}]):
   with self.assertRaisesRegex(ValueError,'validation_code_changed'):m.run()
  state=json.loads(self.progress.read_text());self.assertEqual(state['state'],'error');self.assertEqual(state['reason'],'validation_code_changed')
 def test_child_producer_check_rejects_changed_code(self):
  with mock.patch.object(m,'supplemental_completed',return_value=True),mock.patch.object(e,'capture_completed',return_value=True),mock.patch.object(e,'jar_completed',return_value=True),mock.patch.object(m,'module_manifest',return_value={'fixture':'changed'}),mock.patch.object(m,'require_code',side_effect=REAL_REQUIRE_CODE):
   with self.assertRaisesRegex(ValueError,'validation_code_changed'):m.producer_snapshot_ok(self.snapshot)
 def test_module_contract_covers_merge_builder_capture_rights_and_index(self):
  names={p.name for p in m.MODULE_PATHS}
  self.assertTrue({'modrinth_source_merge_coordinator.py','modrinth_source_candidates.py','modrinth_source_capture.py','artifact_rights.py','mod_index.py','release_signal_index.py','excluded_project_discovery.py'}.issubset(names))
 def test_waiting_releases_upstream_locks_and_holds_all_for_merge(self):
  held=[];sleeps=[]
  @contextlib.contextmanager
  def lock(path,wait=0):
   held.append(str(path))
   try:yield
   finally:held.remove(str(path))
  @contextlib.contextmanager
  def jarlock():
   held.append('jar')
   try:yield
   finally:held.remove('jar')
  def process(frozen,qsha):self.assertEqual(len(held),8);return 'finished'
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m,'supplemental_completed',side_effect=[False,True]),mock.patch.object(e,'capture_completed',return_value=True),mock.patch.object(e,'jar_completed',return_value=True),mock.patch.object(e.jar_coord,'coordinator_lock',side_effect=jarlock),mock.patch.object(e.jar_coord,'scheduler_active',return_value=False),mock.patch.object(e.jar_coord,'scan_bounded',return_value=([],{})),mock.patch.object(m,'primary_snapshot',return_value=self.snapshot),mock.patch.object(m,'frozen_candidates',return_value=({'candidates':[]},'a'*64)),mock.patch.object(e,'process',side_effect=process),mock.patch.object(m.time,'sleep',side_effect=lambda n:sleeps.append(list(held))):
   self.assertEqual(m.run(),'finished')
  self.assertEqual(len(sleeps),1);self.assertEqual(len(sleeps[0]),1);self.assertEqual(held,[])
 def test_user_stop_while_waiting(self):
  @contextlib.contextmanager
  def lock(path,wait=0):yield
  def stop(_):m.atomic(self.stop,{'stop':True})
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m,'supplemental_completed',return_value=False),mock.patch.object(m.time,'sleep',side_effect=stop):self.assertEqual(m.run(),'stopped')
  self.assertEqual(json.loads(self.progress.read_text())['state'],'stopped')
 def test_unfinished_primary_releases_locks_and_waits(self):
  held=[];sleeps=[]
  @contextlib.contextmanager
  def lock(path,wait=0):
   held.append(str(path))
   try:yield
   finally:held.remove(str(path))
  @contextlib.contextmanager
  def jarlock():
   held.append('jar')
   try:yield
   finally:held.remove('jar')
  with mock.patch.object(m.nvidia_mcp,'file_lock',side_effect=lock),mock.patch.object(m,'supplemental_completed',return_value=True),mock.patch.object(e,'capture_completed',return_value=True),mock.patch.object(e,'jar_completed',return_value=True),mock.patch.object(e.jar_coord,'coordinator_lock',side_effect=jarlock),mock.patch.object(e.jar_coord,'scheduler_active',return_value=False),mock.patch.object(e.jar_coord,'scan_bounded',return_value=([],{})),mock.patch.object(m,'primary_snapshot',side_effect=[None,self.snapshot]),mock.patch.object(m,'frozen_candidates',return_value=({'candidates':[]},'a'*64)),mock.patch.object(e,'process',return_value='finished') as work,mock.patch.object(m.time,'sleep',side_effect=lambda n:sleeps.append(list(held))):
   self.assertEqual(m.run(),'finished')
  self.assertEqual(len(sleeps),1);self.assertEqual(len(sleeps[0]),1);self.assertEqual(held,[]);work.assert_called_once()

if __name__=='__main__':unittest.main()
