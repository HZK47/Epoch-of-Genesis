import os, contextlib, hashlib, importlib.util, json, sys, unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));sys.path.insert(0,str(ROOT/'tests/agent'))
NVIDIA_DIR=Path(os.environ.get('EOG_TEST_NVIDIA_DIR',str(ROOT/'tools/agent')))
BRIDGE_DIR=Path(os.environ.get('EOG_TEST_BRIDGE_DIR',str(ROOT/'tools/agent')))
BUILDER=Path(os.environ.get('EOG_TEST_BUILDER',str(ROOT/'tools/agent/modrinth_source_candidates.py')))
sys.path.insert(0,str(BRIDGE_DIR))
import test_nemotron_terminal_receipt as fixtures
sys.path.insert(0,str(BRIDGE_DIR))
_meter_spec=importlib.util.spec_from_file_location('nvidia_meter',BRIDGE_DIR/'nvidia_meter.py')
_meter=importlib.util.module_from_spec(_meter_spec);sys.modules['nvidia_meter']=_meter;_meter_spec.loader.exec_module(_meter)
bridge_path=BRIDGE_DIR/'nvidia_mcp.py'
assert hashlib.sha256(bridge_path.read_bytes()).hexdigest()=='ef8182b33048f4ca912f28baadefd53337d9eeaa6d28953c80e291a2306171d4'
spec=importlib.util.spec_from_file_location('nvidia_mcp',bridge_path);bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge);sys.modules['nvidia_mcp']=bridge
spec=importlib.util.spec_from_file_location('source_bound_real_child',NVIDIA_DIR/'nvidia_source_bound_child.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
spec=importlib.util.spec_from_file_location('source_bound_real_builder',BUILDER);builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)

class RealRightsFixture(unittest.TestCase):
 def setUp(self):
  self.fx=fixtures.Tests('runTest');self.fx.setUp();self.addCleanup(self.fx.doCleanups);self.root=self.fx.root
  self.cache=self.root/'.cache/mod-research/source-captures/modrinth';self.rid='manifest:000001';self.pid='Good1234';self.vid='Vrsn1234'
  self.identity={'record_id':self.rid,'name':'Mod 1','research_list':'manifest','source_link':'https://modrinth.com/mod/good-mod','source_slug':'good-mod','policy':'b'*64}
  patches=[mock.patch.object(bridge.meter,'ROOT',self.root),mock.patch.object(bridge.meter,'STATE',self.root/'meter'),mock.patch.object(bridge,'STATE',self.root/'limiter'),mock.patch.object(m,'ROOT',self.root),mock.patch.object(m,'WORK',self.root/'out'),mock.patch.object(m,'builder',builder),
   mock.patch.object(builder,'ROOT',self.root),mock.patch.object(builder.capture,'CACHE',self.cache),mock.patch.object(builder.capture,'identity',return_value=self.identity)]
  for p in patches:p.start();self.addCleanup(p.stop)
  body={'id':self.pid,'slug':'good-mod','description':'public fixture explaining useful compatibility details for review'};raw=m.canonical(body);content_sha=m.sha(raw)
  receipt={'record_id':self.rid,'project_id':self.pid,'version_id':self.vid,'scope':'project','sha256':content_sha,'size_bytes':len(raw),
   'source_link':self.identity['source_link'],'policy_sha256':self.identity['policy'],'source_url':'https://api.modrinth.com/v2/project/'+self.pid,
   'lead_key':'modrinth:project:'+self.pid,'game_version':None,'loader':None,'observed_at':'2026-12-15T00:00:00Z'}
  receipt_raw=m.canonical(receipt);self.receipt_sha=m.sha(receipt_raw)
  path=self.cache/'receipts'/self.receipt_sha[:2]/(self.receipt_sha+'.json');path.parent.mkdir(parents=True);path.write_bytes(receipt_raw)
  obj=self.cache/'objects'/content_sha[:2]/(content_sha+'.json');obj.parent.mkdir(parents=True);obj.write_bytes(raw);self.object_path=obj
  state=self.cache/'state'/(self.rid.replace(':','-')+'--'+self.pid+'--'+self.vid+'.json');state.parent.mkdir(parents=True);state.write_bytes(m.canonical({'identity':self.identity,'stages':{'project':dict(receipt,receipt_sha256=self.receipt_sha)}}))
  self.state_path=state;self.receipt=receipt
 def test_real_joint_rights_and_retained_source(self):
  source=m.source_snapshot(self.rid,self.receipt_sha);self.assertEqual(source['project_id'],self.pid);self.assertIn('public fixture',source['prompt'])
 def test_real_enrollment_produces_ready_marker_only_after_source_checks(self):
  runid='d'*32;m.initialize_run(runid,[{'record_id':self.rid,'receipt_sha256':self.receipt_sha}])
  self.assertTrue((self.root/'out/runs'/(runid+'.ready.json')).exists())
  run=json.loads((self.root/'out/runs'/(runid+'.json')).read_bytes());self.assertEqual((run['eligible_count'],run['max_attempts']),(1,3))
 def test_unrelated_version_publication_keeps_project_candidate(self):
  original=builder.rights.guarded_metadata;calls=[]
  @contextlib.contextmanager
  def gate(root):
   calls.append(1)
   if len(calls)==2:
    state=json.loads(self.state_path.read_bytes());state['stages']['version_index']={'fixture':'new'};self.state_path.write_bytes(m.canonical(state))
   with original(root) as snap:yield snap
  with mock.patch.object(builder.rights,'guarded_metadata',side_effect=gate):
   report=m.initialize_run('d'*32,[{'record_id':self.rid,'receipt_sha256':self.receipt_sha}])
  self.assertEqual(report,{'eligible':1,'deferred':0})
 def test_project_receipt_replacement_defers_candidate(self):
  original=builder.rights.guarded_metadata;calls=[]
  @contextlib.contextmanager
  def gate(root):
   calls.append(1)
   if len(calls)==2:
    state=json.loads(self.state_path.read_bytes());state['stages']['project']['receipt_sha256']='f'*64;self.state_path.write_bytes(m.canonical(state))
   with original(root) as snap:yield snap
  with mock.patch.object(builder.rights,'guarded_metadata',side_effect=gate):
   with self.assertRaisesRegex(m.SourceAbort,'no_useful_source_evidence'):m.initialize_run('d'*32,[{'record_id':self.rid,'receipt_sha256':self.receipt_sha}])
  self.assertFalse((self.root/'out/runs'/('d'*32+'.ready.json')).exists())
 def test_object_corruption_after_batch_creates_only_provisional_plan_and_never_sends(self):
  original=builder.rights.guarded_metadata;calls=[]
  @contextlib.contextmanager
  def gate(root):
   calls.append(1)
   if len(calls)==2:self.object_path.write_bytes(b'corrupt')
   with original(root) as snapshot:yield snapshot
  runid='d'*32
  with mock.patch.object(builder.rights,'guarded_metadata',side_effect=gate):
   m.initialize_run(runid,[{'record_id':self.rid,'receipt_sha256':self.receipt_sha}])
  plan=json.loads((self.root/'out/runs'/(runid+'.plan.json')).read_bytes());self.assertEqual(plan['scope'],m.PLAN_SCOPE)
  with mock.patch.object(m,'verify_worker_lease',return_value=True),self.assertRaisesRegex(ValueError,'capture_hash_mismatch'):
   m.run(self.rid,self.receipt_sha,run_id=runid,lease_token='0'*64,query=lambda *a,**k:self.fail('transport opened'),keys=['synthetic'])
  run=json.loads((self.root/'out/runs'/(runid+'.json')).read_bytes());self.assertEqual(run['attempts'],0)
 def test_transitive_held_alias_never_opens_receipt(self):
  original=builder.read
  def protect(path,*args):
   if str(path).startswith(str(self.cache)):self.fail('held receipt opened')
   return original(path,*args)
  with mock.patch.object(builder,'read',side_effect=protect):
   with self.assertRaisesRegex(ValueError,'rights_held'):m.source_snapshot('manifest:000003','f'*64)
 def test_current_hold_added_before_guard_prevents_open(self):
  policy=dict(self.fx.policy);policy['record_ids']=policy['record_ids']+[self.rid];self.fx.write_json(self.fx.docs/'artifact-rights-hold.json',policy)
  original=builder.read
  def protect(path,*args):
   if str(path).startswith(str(self.cache)):self.fail('newly held receipt opened')
   return original(path,*args)
  with mock.patch.object(builder,'read',side_effect=protect):
   with self.assertRaisesRegex(ValueError,'rights_held'):m.source_snapshot(self.rid,self.receipt_sha)

if __name__=='__main__':unittest.main()



