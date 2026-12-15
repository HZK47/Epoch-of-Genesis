import hashlib, importlib.util, json, os, subprocess, sys, tempfile, time, unittest
from pathlib import Path
from unittest import mock

ROOT=Path('C:/EoG');SCRIPT=ROOT/'tools/agent/nvidia_guarded_bridge_prototype.py'
spec=importlib.util.spec_from_file_location('nvidia_guarded_bridge_prototype',SCRIPT)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class OfflineBridgeTests(unittest.TestCase):
 def test_real_bridge_gates_and_ordered_failover_use_only_fake_transport(self):
  for scenario,expected in [('success',('ok',1,2,1)),('failover',('ok',2,4,2)),
       ('change_after_slot_wait',('guard_rejected',0,1,1)),('change_after_rate_wait',('guard_rejected',0,1,1)),('change_on_http_error',('guard_rejected',1,2,1)),
       ('change_during_body',('guard_rejected',1,2,1)),('guard_exception',('guard_rejected',0,1,1))]:
   with self.subTest(scenario=scenario),tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as temp:
    state=Path(temp)/'limits'
    proc=subprocess.run([sys.executable,str(SCRIPT),'--offline-fixture',scenario,'--state-dir',str(state)],capture_output=True,timeout=30)
    self.assertEqual(proc.returncode,0,proc.stderr.decode(errors='replace'));out=json.loads(proc.stdout)
    self.assertEqual((out['status'],out['opens'],out['guard_checks'],out['rate_reservations']),expected)
    self.assertTrue(out['synthetic_only']);self.assertTrue(out['live_network_disabled'])
    self.assertEqual(out['open_reservations'],list(range(1,expected[1]+1)))
    self.assertTrue(out['guard_reservations']);self.assertTrue(all(x>=1 for x in out['guard_reservations']))
    if scenario=='failover':self.assertEqual(out['guard_reservations'],[1,1,2,2])
    self.assertTrue((state/'slot-0.lock').is_file());self.assertEqual(len(json.loads((state/'requests.json').read_text())),expected[3])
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
    for i in range(8):
     ready=base/('ready-'+str(i));children.append(subprocess.Popen([sys.executable,'-c',code,str(ROOT/'tools/agent'),str(state),str(ready),str(release)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW))
    deadline=time.monotonic()+12
    while not all((base/('ready-'+str(i))).is_file() for i in range(8)) and time.monotonic()<deadline:time.sleep(.05)
    self.assertTrue(all((base/('ready-'+str(i))).is_file() for i in range(8)))
    ninth=base/'ready-8';extra=subprocess.Popen([sys.executable,'-c',code,str(ROOT/'tools/agent'),str(state),str(ninth),str(release)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW);children.append(extra)
    deadline=time.monotonic()+8
    while not ninth.with_suffix('.attempt').exists() and time.monotonic()<deadline:time.sleep(.05)
    self.assertTrue(ninth.with_suffix('.attempt').exists())
    deadline=time.monotonic()+.5
    while not ninth.exists() and extra.poll() is None and time.monotonic()<deadline:time.sleep(.02)
    self.assertIsNone(extra.poll());self.assertFalse(ninth.exists())
    self.assertEqual(len(list(state.glob('slot-*.lock'))),8)
   finally:
    release.write_text('release')
    for child in children:
     try:child.wait(timeout=5)
     except subprocess.TimeoutExpired:child.kill();child.wait(timeout=5)
 @unittest.skipUnless(os.name=='nt','Windows byte locks')
 def test_real_rolling_rate_gate_is_shared_between_processes(self):
  batch='\n'.join(['import pathlib,sys','sys.path.insert(0,sys.argv[1])','import nvidia_mcp as b','b.STATE=pathlib.Path(sys.argv[2])','[b.reserve_request() for _ in range(8)]'])
  extra='\n'.join(['import pathlib,sys','sys.path.insert(0,sys.argv[1])','import nvidia_mcp as b','b.STATE=pathlib.Path(sys.argv[2])','pathlib.Path(sys.argv[3]).write_text("attempt")','b.reserve_request()','pathlib.Path(sys.argv[4]).write_text("reserved")'])
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as temp:
   base=Path(temp);state=base/'limits';children=[]
   try:
    for _ in range(5):children.append(subprocess.Popen([sys.executable,'-c',batch,str(ROOT/'tools/agent'),str(state)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW))
    for child in children:self.assertEqual(child.wait(timeout=20),0)
    self.assertEqual(len(json.loads((state/'requests.json').read_text())),40)
    attempt=base/'attempt';reserved=base/'reserved'
    child=subprocess.Popen([sys.executable,'-c',extra,str(ROOT/'tools/agent'),str(state),str(attempt),str(reserved)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW);children.append(child)
    deadline=time.monotonic()+8
    while not attempt.exists() and time.monotonic()<deadline:time.sleep(.05)
    self.assertTrue(attempt.exists());deadline=time.monotonic()+.5
    while not reserved.exists() and child.poll() is None and time.monotonic()<deadline:time.sleep(.02)
    self.assertIsNone(child.poll());self.assertFalse(reserved.exists())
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
