import importlib.util,json,os,tempfile,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));MODULE=Path(os.environ.get('EOG_TEST_HANDOFF',str(ROOT/'tools/agent/resume_stable_handoff_000001.py')))
spec=importlib.util.spec_from_file_location('handoff_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ControllerTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.t.cleanup);self.root=Path(self.t.name)
  self.paths={n:self.root/(n+'.stop') for n in ('nvidia','source','readme','static')}
  for path in self.paths.values():path.write_text('{"requested":true}')
  self.states=self.root/'state';self.states.mkdir()
  self.patches=[]
  for obj,name,value in [(m,'MARKERS',self.paths),(m,'STATE',self.states),(m,'NVIDIA',self.root/'nvidia'),(m,'SOURCE',self.root/'source'),(m,'README',self.root/'readme'),(m,'STATIC',self.root/'static')]:
   p=mock.patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
  for p in (m.NVIDIA,m.SOURCE,m.README,m.STATIC):p.mkdir()
  (m.NVIDIA/'journal.json').write_text('{"state":"stopped","pending":null}');(m.SOURCE/'progress.json').write_text('{"state":"stopped"}');(m.README/'phase-progress.json').write_text('{"status":"stopped"}');(m.STATIC/'ledger.json').write_text('{"pending":null}')
 def test_marker_identity_detects_change_and_deletion(self):
  path=self.paths['nvidia'];identity=m.marker_identity(path);self.assertTrue(m.unchanged(path,identity));path.write_text('changed');self.assertFalse(m.unchanged(path,identity));path.unlink();self.assertFalse(m.unchanged(path,identity))
 def test_changed_stop_marker_is_never_cleared(self):
  identity=m.marker_identity(self.paths['nvidia']);self.paths['nvidia'].write_text('{"requested":true,"other":true}')
  with mock.patch.object(m,'bounded',side_effect=AssertionError('must not resume')):
   self.assertEqual(m.resume_nvidia(identity,'tag'),'marker_changed')
  self.assertTrue(self.paths['nvidia'].exists())
 def test_success_requires_snapshot_preview_apply_then_one_record_check(self):
  calls=[]
  def bounded(script,args,seconds):
   calls.append((script,args))
   if '--snapshot' in args:return json.dumps({'state':'snapshot_only','files':{},'baseline':'a'*64}),'snapshot.log'
   if '--apply' in args:return json.dumps({'state':'supervisor_claim_archived','operation':'op'}),'apply.log'
   if script=='reconcile_stable_read_000001.py':return json.dumps({'state':'validated_preview'}),'preview.log'
   if script=='static_import_queue.py':self.paths['static'].unlink();return 'batch_limit_reached','queue.log'
   raise AssertionError(script)
  with mock.patch.object(m.recovery.r,'no_related_processes',return_value=True),mock.patch.object(m,'bounded',side_effect=bounded),mock.patch.object(m,'resume_nvidia',return_value=11),mock.patch.object(m,'resume_waiter',return_value=12),mock.patch.object(m,'spawn',return_value=13):result=m.run(10)
  self.assertEqual([x[1][0] for x in calls],['--snapshot','--attestation','--attestation','--resume']);self.assertIn('--apply',calls[2][1]);self.assertEqual(result['recovery'],'supervisor_claim_archived');self.assertEqual(result['restarts']['static'],13)
 def test_failed_preview_never_applies_or_starts_importer_and_restores_workers(self):
  calls=[]
  def bounded(script,args,seconds):
   calls.append((script,args))
   if '--snapshot' in args:return json.dumps({'state':'snapshot_only','files':{},'baseline':'a'*64}),'snapshot.log'
   raise RuntimeError('preview_failed')
  with mock.patch.object(m.recovery.r,'no_related_processes',return_value=True),mock.patch.object(m,'bounded',side_effect=bounded),mock.patch.object(m,'resume_nvidia',return_value=11),mock.patch.object(m,'resume_waiter',return_value=12),mock.patch.object(m,'spawn',side_effect=AssertionError('must not start')):result=m.run(10)
  self.assertEqual(result['recovery'],'blocked');self.assertEqual(result['importer_check'],'not_started');self.assertEqual(result['restarts'],{'nvidia':11,'source':12,'readme':12});self.assertFalse(any('--apply' in args for _,args in calls))
 def test_pending_canary_never_starts_supervisor(self):
  (m.STATIC/'ledger.json').write_text('{"pending":{"record_id":"x"}}')
  def bounded(script,args,seconds):
   if '--snapshot' in args:return json.dumps({'state':'snapshot_only','files':{},'baseline':'a'*64}),'a'
   if '--apply' in args:return json.dumps({'state':'supervisor_claim_archived','operation':'op'}),'b'
   if script=='reconcile_stable_read_000001.py':return json.dumps({'state':'validated_preview'}),'c'
   self.paths['static'].unlink();return 'batch_limit_reached','d'
  with mock.patch.object(m.recovery.r,'no_related_processes',return_value=True),mock.patch.object(m,'bounded',side_effect=bounded),mock.patch.object(m,'resume_nvidia',return_value=11),mock.patch.object(m,'resume_waiter',return_value=12),mock.patch.object(m,'spawn',side_effect=AssertionError('must not start')):result=m.run(10)
  self.assertEqual(result['importer_check'],'blocked');self.assertNotIn('static',result['restarts'])
if __name__=='__main__':unittest.main(verbosity=2)