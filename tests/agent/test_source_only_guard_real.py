import contextlib, importlib.util, json, os, sys, unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])))
AGENT=Path(os.environ.get('EOG_TEST_AGENT_DIR',str(ROOT/'tools/agent')))
sys.path.insert(0,str(ROOT/'tests/agent'))
import test_nemotron_terminal_receipt as fixtures
import nemotron_rights_prefilter as rights
import nemotron_rights_state_gate as state_gate
MERGER=Path(os.environ.get('EOG_TEST_SOURCE_ONLY_MERGER',str(ROOT/'tools/agent/modrinth_source_only_merge.py')))
spec=importlib.util.spec_from_file_location('source_merge_guard_test_module',MERGER)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

@unittest.skipUnless(os.name=='nt','Windows sharing guard')
class RealGuardTest(unittest.TestCase):
 def setUp(self):
  self.fixture=fixtures.Tests('runTest');self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
  self.root=self.fixture.root
  self.progress=self.root/'jar-progress.json'
  self.batch=self.root/'batch.jsonl';self.batch.write_bytes(b'fixture-source-batch')
  self.entry={'item':{'record_id':'manifest:000001','project_id':'Good1234'}}
  patches=[mock.patch.object(m,'ROOT',self.root),mock.patch.object(m,'STOP',self.root/'stop.requested'),mock.patch.object(m.jar_coord,'PROGRESS',self.progress)]
  for p in patches:p.start();self.addCleanup(p.stop)
  self.progress.write_text(json.dumps({'pending_transaction':False}))
 def test_policy_and_batch_pinned_overlay_replace_allowed(self):
  policy=self.fixture.docs/'artifact-rights-hold.json';overlay=self.fixture.docs/'research-findings.jsonl';data=overlay.read_bytes()
  replacement=self.fixture.docs/'replacement.jsonl';replacement.write_bytes(data)
  with m.guarded_merge_inputs([self.entry],self.batch,m.digest(self.batch.read_bytes())):
   with self.assertRaises(OSError):policy.write_bytes(b'changed')
   with self.assertRaises(OSError):self.batch.write_bytes(b'changed')
   os.replace(replacement,overlay)
  self.assertEqual(overlay.read_bytes(),data)
 def test_real_rights_batch_never_reads_held_result(self):
  state=self.root/'watcher';result_dir=state/'results';result_dir.mkdir(parents=True)
  good={'record_id':'manifest:000001','project_id':'Good1234','deferred_reason':None}
  held={'record_id':'manifest:000003','project_id':'AbCd1234','deferred_reason':None}
  good_path=result_dir/'manifest-000001.json';good_path.write_bytes(b'allowed fixture')
  held_path=result_dir/'manifest-000003.json';held_path.write_bytes(b'opaque held fixture')
  original=m.read
  def protect(path,*args):
   if path==held_path:self.fail('held result opened')
   return original(path,*args)
  with mock.patch.object(m.watcher,'STATE',state),mock.patch.object(m,'read',side_effect=protect):
   rows=list(m.read_watcher_batches([good,held]))
  self.assertEqual(rows,[(good,b'allowed fixture'),(held,None)])
 def test_real_rights_change_after_wait_defers_before_open(self):
  state=self.root/'watcher';result_dir=state/'results';result_dir.mkdir(parents=True)
  item={'record_id':'manifest:000001','project_id':'Good1234','deferred_reason':None}
  target=result_dir/'manifest-000001.json';target.write_bytes(b'opaque fixture')
  original_hold=state_gate.hold;original_read=m.read
  @contextlib.contextmanager
  def after_wait(**kwargs):
   policy=dict(self.fixture.policy);policy['record_ids']=policy['record_ids']+[item['record_id']]
   self.fixture.write_json(self.fixture.docs/'artifact-rights-hold.json',policy)
   with original_hold(**kwargs):yield
  def protect(path,*args):
   if path==target:self.fail('newly held result opened')
   return original_read(path,*args)
  with mock.patch.object(m.watcher,'STATE',state),mock.patch.object(state_gate,'hold',side_effect=after_wait),mock.patch.object(m,'read',side_effect=protect):
   rows=list(m.read_watcher_batches([item]))
  self.assertEqual(rows,[(item,None)])
 def test_held_alias_does_not_open_batch(self):
  self.entry['item'].update(record_id='manifest:000003',project_id='AbCd1234')
  original=m.read
  def guarded(path,*args):
   if path==self.batch:self.fail('held batch opened')
   return original(path,*args)
  with mock.patch.object(m,'read',side_effect=guarded):
   with self.assertRaisesRegex(ValueError,'rights_held'):
    with m.guarded_merge_inputs([self.entry],self.batch,'0'*64):self.fail('held merge')

if __name__=='__main__':unittest.main()
