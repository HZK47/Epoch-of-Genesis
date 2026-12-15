import hashlib, importlib.util, json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));SCRIPT=ROOT/'tools/agent/nvidia_guarded_bridge_prototype.py'
BRIDGE_DIR=Path(os.environ.get('EOG_TEST_BRIDGE_DIR',str(ROOT/'tools/agent')))
sys.path.insert(0,str(BRIDGE_DIR))
spec=importlib.util.spec_from_file_location('nvidia_mcp',BRIDGE_DIR/'nvidia_mcp.py');bridge=importlib.util.module_from_spec(spec);spec.loader.exec_module(bridge);sys.modules['nvidia_mcp']=bridge
spec=importlib.util.spec_from_file_location('nvidia_guarded_bridge_prototype',SCRIPT)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class OfflineBridgeTests(unittest.TestCase):
 def test_historical_prototype_fails_closed_against_updated_bridge(self):
  with self.assertRaisesRegex(ValueError,'bridge_contract_changed'):m.bridge_contract()
 def test_fixture_rejects_paths_outside_project_tmp(self):
  proc=subprocess.run([sys.executable,str(SCRIPT),'--offline-fixture','success','--state-dir',str(ROOT/'docs')],capture_output=True,timeout=30)
  self.assertNotEqual(proc.returncode,0);self.assertEqual(json.loads(proc.stdout)['status'],'fixture_error')
 def test_fixture_does_not_accept_arbitrary_scenarios(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as temp:
   proc=subprocess.run([sys.executable,str(SCRIPT),'--offline-fixture','live','--state-dir',temp],capture_output=True,timeout=30)
   self.assertNotEqual(proc.returncode,0);self.assertEqual(json.loads(proc.stdout)['status'],'fixture_error')
 def test_fixture_rejects_invocation_inside_importing_process(self):
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as temp:
   before=m.bridge.STATE
   with self.assertRaisesRegex(ValueError,'fixture_not_isolated'):m.offline_fixture(temp,'success')
   self.assertEqual(m.bridge.STATE,before)
 def test_guard_abort_is_not_a_bridge_retry_exception(self):
  self.assertFalse(issubclass(m.GuardAbort,(OSError,ValueError,KeyError,IndexError,TypeError)))
 @unittest.skipUnless(os.name=='nt','Windows byte locks')
 def test_real_shared_slot_gate_blocks_ninth_process(self):
  code='\n'.join(['import pathlib,sys,time','sys.path.insert(0,sys.argv[1])','import nvidia_mcp as b',
        'b.STATE=pathlib.Path(sys.argv[2])','ready=pathlib.Path(sys.argv[3])','release=pathlib.Path(sys.argv[4])',
        'ready.with_suffix(".attempt").write_text("attempt")','with b.request_slot():',
        ' ready.write_text("held")',' deadline=time.monotonic()+20',
        ' while not release.exists() and time.monotonic()<deadline: time.sleep(.05)'])
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as temp:
   base=Path(temp);state=base/'limits';release=base/'release';children=[]
   try:
    for i in range(16):
     ready=base/('ready-'+str(i));children.append(subprocess.Popen([sys.executable,'-c',code,str(BRIDGE_DIR),str(state),str(ready),str(release)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW))
    deadline=time.monotonic()+12
    while not all((base/('ready-'+str(i))).is_file() for i in range(16)) and time.monotonic()<deadline:time.sleep(.05)
    self.assertTrue(all((base/('ready-'+str(i))).is_file() for i in range(16)))
    ninth=base/'ready-16';extra=subprocess.Popen([sys.executable,'-c',code,str(BRIDGE_DIR),str(state),str(ninth),str(release)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW);children.append(extra)
    deadline=time.monotonic()+8
    while not ninth.with_suffix('.attempt').exists() and time.monotonic()<deadline:time.sleep(.05)
    self.assertTrue(ninth.with_suffix('.attempt').exists())
    deadline=time.monotonic()+.5
    while not ninth.exists() and extra.poll() is None and time.monotonic()<deadline:time.sleep(.02)
    self.assertIsNone(extra.poll());self.assertFalse(ninth.exists())
    self.assertEqual(len(list(state.glob('slot-*.lock'))),16)
   finally:
    release.write_text('release')
    for child in children:
     try:child.wait(timeout=5)
     except subprocess.TimeoutExpired:child.kill();child.wait(timeout=5)
 @unittest.skipUnless(os.name=='nt','Windows byte locks')
 def test_real_rolling_rate_gate_is_shared_between_processes(self):
  code="import pathlib,sys;sys.path.insert(0,sys.argv[1]);import nvidia_meter as m;m.ROOT=pathlib.Path(sys.argv[2]);m.STATE=m.ROOT/'limits';[m.send(sys.argv[3],lambda:None,lambda:None,wait=10) for _ in range(10)]"
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as temp:
   base=Path(temp);children=[]
   try:
    for i in range(8):children.append(subprocess.Popen([sys.executable,'-c',code,str(BRIDGE_DIR),str(base),'synthetic-a' if i<4 else 'synthetic-b'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW))
    for child in children:self.assertEqual(child.wait(timeout=25),0)
    state=json.loads((base/'limits/actual-starts-v2.json').read_bytes());self.assertEqual(len(state['events']),80)
   finally:
    for child in children:
     if child.poll() is None:child.kill();child.wait(timeout=5)

class LocalRightsGuardTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.cache=Path(self.temp.name)/'readme'
  self.rid='manifest:000001';self.policy='a'*64
  self.item={'record_id':self.rid,'name':'Sample','original_source_link':'https://github.com/owner/repo',
    'source':{'owner':'owner','repo':'repo','origin':'original_explicit_github_project','identity_scope':'original_link_only'}}
  self.obj=json.dumps({'type':'file','name':'README.md','path':'README.md','size':3,'content':'YWJj','encoding':'base64'}).encode()
  self.obj_sha=hashlib.sha256(self.obj).hexdigest();self.obj_path=self.cache/'objects'/self.obj_sha[:2]/(self.obj_sha+'.json');self.obj_path.parent.mkdir(parents=True);self.obj_path.write_bytes(self.obj)
  item_sha=hashlib.sha256(json.dumps(self.item,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest()
  receipt={'schema':'eog-github-readme-capture/v1','record_id':self.rid,'name':'Sample','original_source_link':self.item['original_source_link'],
    'source_origin':'original_explicit_github_project','identity_scope':'original_link_only','repository':'owner/repo','source_url':'https://api.github.com/repos/owner/repo/readme',
    'discovery_item_sha256':item_sha,'rights_policy_sha256':self.policy,'response_sha256':self.obj_sha,'size_bytes':len(self.obj),'readme_name':'README.md'}
  raw=(json.dumps(receipt,sort_keys=True,separators=(',',':'))+'\n').encode();self.receipt_sha=hashlib.sha256(raw).hexdigest()
  self.receipt_path=self.cache/'receipts'/self.receipt_sha[:2]/(self.receipt_sha+'.json');self.receipt_path.parent.mkdir(parents=True);self.receipt_path.write_bytes(raw)
  self.allowed=True
  def recheck(item,policy):
   if not self.allowed or item!=self.item or policy!=self.policy:raise ValueError('held_or_changed')
  self.patches=[mock.patch.object(m.readme,'CACHE',self.cache),mock.patch.object(m.readme,'entry',side_effect=lambda rid:(self.item,self.item['source'])),
                mock.patch.object(m.readme,'policy_digest',return_value=self.policy),mock.patch.object(m.readme,'guard',side_effect=recheck)]
  for p in self.patches:p.start();self.addCleanup(p.stop)
 def test_current_explicit_identity_and_receipt_are_rechecked(self):
  guard=m.make_readme_guard(self.rid,self.receipt_sha);m.check_guard(guard)
  self.allowed=False
  with mock.patch.object(m,'bounded_bytes',wraps=m.bounded_bytes) as reader:
   with self.assertRaises(m.GuardAbort):m.check_guard(guard)
   reader.assert_not_called()
 def test_changed_source_or_receipt_fails_closed(self):
  guard=m.make_readme_guard(self.rid,self.receipt_sha);self.obj_path.write_bytes(b'changed')
  with self.assertRaises(m.GuardAbort):m.check_guard(guard)
  self.obj_path.write_bytes(self.obj);self.receipt_path.write_bytes(b'changed')
  with self.assertRaises(m.GuardAbort):m.check_guard(guard)
 def test_ambiguous_or_related_repository_is_rejected_before_source_read(self):
  self.item['source']['origin']='unconfirmed_related_finding_link';self.item['source']['identity_scope']='related_source_only_original_identity_unconfirmed'
  with mock.patch.object(m,'bounded_bytes',wraps=m.bounded_bytes) as reader:
   with self.assertRaises(m.GuardAbort):m.make_readme_guard(self.rid,self.receipt_sha)
   reader.assert_not_called()
 def test_bad_guard_return_is_fail_closed(self):
  with self.assertRaises(m.GuardAbort):m.check_guard(lambda:'truthy-but-invalid')

if __name__=='__main__':unittest.main()
