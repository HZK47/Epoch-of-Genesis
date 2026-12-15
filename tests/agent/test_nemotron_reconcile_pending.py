import contextlib, hashlib, importlib.util, json, tempfile, unittest
from pathlib import Path
from unittest import mock

ROOT=Path('C:/EoG')
spec=importlib.util.spec_from_file_location('nemotron_reconcile_pending',ROOT/'tools/agent/nemotron_reconcile_pending.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); c=m.coordinator

class ReconcileTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.base=Path(self.temp.name)
  self.coord=self.base/'coordinator';self.progress=self.coord/'progress.json';self.coord.mkdir();self.research=self.base/'research.jsonl';self.research.write_text('fixture')
  self.baseline='a'*64;self.journal={'state':'error','pending_transaction':True,'baseline_sha256':self.baseline,'record_ids':['manifest:000001'],'reason':'operation_failed'}
  self.progress.write_text(json.dumps(self.journal,indent=3)+'\n',encoding='utf-8');self.original=self.progress.read_bytes()
  self.patches=[mock.patch.object(c,'COORD',self.coord),mock.patch.object(c,'PROGRESS',self.progress),mock.patch.object(c,'SCHEDULER_LOCK',self.base/'scheduler.lock'),
   mock.patch.object(m,'RESEARCH',self.research),mock.patch.object(c,'coordinator_lock',return_value=contextlib.nullcontext()),
   mock.patch.object(c,'scheduler_active',return_value=True),mock.patch.object(c,'overlay_sha',return_value=self.baseline),
   mock.patch.object(c,'check_index'),mock.patch.object(m.mod_index,'research_write_lock',return_value=contextlib.nullcontext())]
  for p in self.patches:p.start();self.addCleanup(p.stop)
 def test_success_backs_up_exact_bytes_and_preserves_journal_and_records(self):
  output=m.reconcile();self.assertEqual(output['status'],'reconciled_baseline_unchanged')
  saved=json.loads(self.progress.read_text());self.assertFalse(saved['pending_transaction']);self.assertEqual(saved['record_ids'],self.journal['record_ids']);self.assertEqual(saved['reason'],self.journal['reason'])
  backup=ROOT/saved['reconciliation']['journal_backup'];self.assertEqual(backup.read_bytes(),self.original)
  receipt=ROOT/saved['reconciliation']['receipt'];self.assertEqual(hashlib.sha256(receipt.read_bytes()).hexdigest(),saved['reconciliation']['receipt_sha256'])
  info=json.loads(receipt.read_bytes());self.assertEqual(info['journal_sha256'],hashlib.sha256(self.original).hexdigest());self.assertIn('derived_index_check',info['checks']);c.check_index.assert_called_once()
 def test_overlay_mismatch_never_clears_or_makes_backup(self):
  c.overlay_sha.return_value='b'*64
  with self.assertRaisesRegex(ValueError,'overlay_differs_from_baseline'):m.reconcile()
  self.assertEqual(self.progress.read_bytes(),self.original);self.assertFalse((self.coord/'reconciliations').exists());c.check_index.assert_not_called()
 def test_recorded_different_postmerge_hash_never_clears(self):
  self.journal['post_merge_sha256']='b'*64;self.progress.write_text(json.dumps(self.journal));before=self.progress.read_bytes()
  with self.assertRaisesRegex(ValueError,'recorded_post_merge_differs'):m.reconcile()
  self.assertEqual(self.progress.read_bytes(),before);c.check_index.assert_not_called()
 def test_missing_pending_or_invalid_baseline_and_ids_never_clear(self):
  for update,reason in [({'pending_transaction':False},'no_pending_transaction'),({'baseline_sha256':'bad'},'invalid_pending_baseline'),({'record_ids':[]},'invalid_pending_ids')]:
   row=dict(self.journal,**update);self.progress.write_text(json.dumps(row));before=self.progress.read_bytes()
   with self.assertRaisesRegex(ValueError,reason):m.reconcile()
   self.assertEqual(self.progress.read_bytes(),before)
 def test_coordinator_lock_conflict_stops_before_check_or_backup(self):
  @contextlib.contextmanager
  def locked():raise RuntimeError('coordinator_already_running');yield
  c.coordinator_lock.side_effect=locked
  with self.assertRaisesRegex(RuntimeError,'coordinator_already_running'):m.reconcile()
  self.assertEqual(self.progress.read_bytes(),self.original);c.check_index.assert_not_called()
 def test_scheduler_inactive_before_or_after_checks_stops(self):
  for states,reason in [([False],'scheduler_not_running'),([True,False],'scheduler_stopped_during_checks'),([True,True,False],'scheduler_stopped_before_commit')]:
   c.scheduler_active.side_effect=states
   with self.assertRaisesRegex(ValueError,reason):m.reconcile()
   self.assertEqual(self.progress.read_bytes(),self.original)
 def test_failed_index_or_coverage_check_never_clears(self):
  c.check_index.side_effect=RuntimeError('operation_failed')
  with self.assertRaisesRegex(RuntimeError,'operation_failed'):m.reconcile()
  self.assertEqual(self.progress.read_bytes(),self.original);self.assertFalse((self.coord/'reconciliations').exists())
 def test_overlay_change_during_or_after_checks_never_clears(self):
  for hashes,reason in [([self.baseline,'b'*64],'overlay_changed_during_checks'),([self.baseline,self.baseline,'b'*64],'overlay_changed_before_commit')]:
   c.overlay_sha.side_effect=hashes
   with self.assertRaisesRegex(ValueError,reason):m.reconcile()
   self.assertEqual(self.progress.read_bytes(),self.original)
 def test_backup_conflict_preserves_checkpoint_and_existing_backup(self):
  directory=self.coord/'reconciliations';directory.mkdir();name='pending-journal-'+m.digest(self.original)+'.json';backup=directory/name;backup.write_bytes(b'other')
  with self.assertRaisesRegex(ValueError,'backup_conflict'):m.reconcile()
  self.assertEqual(self.progress.read_bytes(),self.original);self.assertEqual(backup.read_bytes(),b'other')
 def test_journal_changed_before_commit_is_not_overwritten(self):
  def change():self.progress.write_text('{"changed":true}')
  c.check_index.side_effect=change
  with self.assertRaisesRegex(ValueError,'journal_changed_before_commit'):m.reconcile()
  self.assertEqual(json.loads(self.progress.read_text()),{'changed':True})
 def test_checkpoint_write_failure_leaves_exact_backup_and_pending(self):
  with mock.patch.object(c,'atomic',side_effect=PermissionError('locked')):
   with self.assertRaises(PermissionError):m.reconcile()
  self.assertEqual(self.progress.read_bytes(),self.original)
  backup=self.coord/'reconciliations'/('pending-journal-'+m.digest(self.original)+'.json')
  self.assertEqual(backup.read_bytes(),self.original)

if __name__=='__main__':unittest.main()
