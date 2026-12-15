import contextlib,hashlib,importlib.util,json,os,subprocess,sys,tempfile,types,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',r'C:\EoG'));STAGE=Path(os.environ.get('EOG_TEST_RECONCILE_STAGE',str(ROOT/'tools/agent')));sys.path.insert(0,str(ROOT/'tools/agent'))
def module(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
q=module('quarantine_fixture',STAGE/'static_import_queue.py')
with mock.patch.dict(sys.modules,{'static_import_queue':q}):m=module('reconcile_fixture',STAGE/'static_import_reconcile_000012.py')
REAL_FILE_LOCK=m.bridge.file_lock
class Tests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name);self.state=self.root/'state';self.state.mkdir();self.inspect=self.root/'inspections';self.inspect.mkdir();self.overlay=self.root/'research.jsonl';self.overlay.write_bytes(b'original-overlay')
  self.files={n:self.state/(n+'.json') for n in ('ledger','progress','supervisor','lease','stop')};rid='manifest:000012';fp='a'*64;token='b'*32;baseline=hashlib.sha256(self.overlay.read_bytes()).hexdigest()
  values={'ledger':{'schema':'eog-static-import-queue/v1','records':{fp:{'record_id':rid,'attempts':1,'state':'deferred'}},'pending':{'record_id':rid,'fingerprint':fp,'baseline_sha256':baseline},'discovery':{}},
   'progress':{'state':'reconciliation_required','record_id':rid,'run_token':token,'diagnostic':{'stage':'import_prepare_initial','exception_class':'TimeoutError'}},
   'supervisor':{'schema':m.supervisor.SCHEMA,'sequence':1,'pending':{'sequence':1,'token':token,'pid':12,'created':22},'last':None,'state':'reconciliation_required'},
   'lease':{'schema':'eog-static-import-child/v1','pid':13,'process_created':23},'stop':{'requested':True}}
  for name,obj in values.items():self.files[name].write_bytes(m.encoded(obj))
  for obj,name,val in ((m,'STATE',self.state),(m,'FILES',self.files),(m,'ARCHIVE',self.state/'reconciliations'),(m,'RESEARCH',self.overlay),(m,'INSPECTIONS',self.inspect),(m,'SCOPE_BASELINE',baseline),(q,'RESEARCH',self.overlay),(q,'LEDGER',self.files['ledger'])):
   p=mock.patch.object(obj,name,val);p.start();self.addCleanup(p.stop)
  for obj,name,val in ((m,'code_check',lambda *a:None),(m,'supervisor_pid_absent',lambda *a:True),(m,'no_related_processes',lambda:True),(m.scheduler,'original_process_dead',lambda *a:True),(m.bridge,'file_lock',lambda *a,**kw:contextlib.nullcontext()),(m.mod_index,'research_write_lock',lambda *a,**kw:contextlib.nullcontext())):
   p=mock.patch.object(obj,name,side_effect=val);p.start();self.addCleanup(p.stop)
  params={name+'_sha256':m.sha(path.read_bytes()) for name,path in self.files.items()};archives={'old_'+name:str(self.root/('old_'+name+'.py')) for name in m.OLD};self.args=types.SimpleNamespace(**params,**archives,record_id=rid,baseline=baseline,inventory_sha256=m.inventory(),supervisor_pid=23844,supervisor_created=134418415850000000,apply=True)
 def test_reconcile_preserves_attempt_stop_and_exact_preimages(self):
  before={k:v.read_bytes() for k,v in self.files.items()};result=m.reconcile(self.args);self.assertEqual(result['state'],'operator_quarantined')
  ledger=q.ledger_read();row=next(iter(ledger['records'].values()));self.assertEqual((row['state'],row['attempts']),('quarantined',1));self.assertIsNone(ledger['pending']);self.assertEqual(self.files['stop'].read_bytes(),before['stop']);self.assertEqual(self.files['lease'].read_bytes(),before['lease'])
  directory=m.ARCHIVE/result['operation'];self.assertTrue((directory/'intent.json').is_file());self.assertTrue((directory/'receipt.json').is_file())
  for name,raw in before.items():self.assertEqual((directory/(name+'.before.json')).read_bytes(),raw)
  self.assertEqual(m.reconcile(self.args)['operation'],result['operation'])
 def test_crash_after_ledger_is_idempotently_resumed(self):
  real=m.write_held
  def crash(fd,data):
   if m.parse(data).get('state')=='operator_quarantined':raise OSError('fixture crash')
   return real(fd,data)
  with mock.patch.object(m,'write_held',side_effect=crash):
   with self.assertRaises(OSError):m.reconcile(self.args)
  self.assertIsNone(q.ledger_read()['pending']);self.assertIsNotNone(m.parse(self.files['supervisor'].read_bytes())['pending']);self.assertEqual(m.reconcile(self.args)['state'],'operator_quarantined')
 def test_crash_before_supervisor_update_resumes_from_intent(self):
  real=m.write_held
  def crash(fd,data):
   if m.parse(data).get('schema')==m.supervisor.SCHEMA:raise OSError('fixture crash')
   return real(fd,data)
  with mock.patch.object(m,'write_held',side_effect=crash):
   with self.assertRaises(OSError):m.reconcile(self.args)
  self.assertIsNone(q.ledger_read()['pending']);self.assertEqual(m.parse(self.files['progress'].read_bytes())['state'],'operator_quarantined');self.assertIsNotNone(m.parse(self.files['supervisor'].read_bytes())['pending'])
  self.assertEqual(m.reconcile(self.args)['state'],'operator_quarantined')
 def test_crash_before_receipt_resumes_without_duplicate_changes(self):
  real=m.importer.write_immutable
  def crash(path,data):
   if path.name=='receipt.json':raise OSError('fixture crash')
   return real(path,data)
  with mock.patch.object(m.importer,'write_immutable',side_effect=crash):
   with self.assertRaises(OSError):m.reconcile(self.args)
  saved={k:v.read_bytes() for k,v in self.files.items()};self.assertEqual(m.reconcile(self.args)['state'],'operator_quarantined')
  for name,raw in saved.items():self.assertEqual(self.files[name].read_bytes(),raw)
 def test_modified_control_after_crash_blocks_replay(self):
  real=m.write_held
  def crash(fd,data):
   if m.parse(data).get('state')=='operator_quarantined':raise OSError('fixture crash')
   return real(fd,data)
  with mock.patch.object(m,'write_held',side_effect=crash):
   with self.assertRaises(OSError):m.reconcile(self.args)
  self.files['progress'].write_bytes(b'{"owner":"edit"}')
  with self.assertRaisesRegex(ValueError,'control_file_changed'):m.reconcile(self.args)
  self.assertEqual(self.files['progress'].read_bytes(),b'{"owner":"edit"}');self.assertIsNotNone(m.parse(self.files['supervisor'].read_bytes())['pending'])
 def test_changed_control_file_blocks_without_losing_claim(self):
  self.files['stop'].write_bytes(b'{"requested":false}')
  with self.assertRaises(ValueError):m.reconcile(self.args)
  self.assertIsNotNone(q.ledger_read()['pending']);self.assertFalse(m.ARCHIVE.exists())
 def test_live_or_unknown_process_blocks(self):
  with mock.patch.object(m.scheduler,'original_process_dead',return_value=False):
   with self.assertRaisesRegex(ValueError,'process_live_or_unknown'):m.reconcile(self.args)
  self.assertIsNotNone(q.ledger_read()['pending'])
 def test_attested_supervisor_identity_cannot_duplicate_child(self):
  self.args.supervisor_pid=12
  with self.assertRaisesRegex(ValueError,'identity_not_distinct'):m.reconcile(self.args)
  self.assertIsNotNone(q.ledger_read()['pending'])
 def test_code_hash_and_historical_mtime_are_enforced(self):
  f=self.root/'code.py';f.write_bytes(b'fixture');stamp=f.stat().st_mtime_ns//100+116444736000000000
  m.code_file(f,m.sha(b'fixture'),stamp)
  with self.assertRaisesRegex(ValueError,'code_newer_than_recorded_child'):m.code_file(f,m.sha(b'fixture'),stamp-1)
  with self.assertRaisesRegex(ValueError,'reviewed_code_mismatch'):m.code_file(f,'0'*64,stamp)
 def test_pin_width_and_actual_composed_module_bytes(self):
  for value in (*m.PINNED.values(),*m.OLD.values()):self.assertRegex(value,r'^[a-f0-9]{64}$')
  pin_dir=Path(os.environ.get('EOG_TEST_PIN_ROOT',str(ROOT/'tools/agent')))
  for name,expected in m.PINNED.items():self.assertEqual(m.sha((pin_dir/name).read_bytes()),expected,name)
 @unittest.skipUnless(os.name=='nt','Windows share-mode-zero')
 def test_existing_reader_blocks_transaction_without_any_writes(self):
  with self.files['ledger'].open('rb'):
   with self.assertRaises(OSError):m.reconcile(self.args)
  self.assertFalse(m.ARCHIVE.exists());self.assertIsNotNone(q.ledger_read()['pending'])
 @unittest.skipUnless(os.name=='nt','Windows share-mode-zero')
 def test_exclusive_handle_blocks_reader_writer_and_replace(self):
  path=self.files['ledger'];other=self.root/'other';other.write_bytes(b'other')
  with m.exclusive_control(path,True) as fd:
   original=m.read_held(fd)
   with self.assertRaises(PermissionError):path.read_bytes()
   with self.assertRaises(PermissionError):path.write_bytes(b'changed')
   with self.assertRaises(PermissionError):os.replace(other,path)
   self.assertEqual(m.read_held(fd),original)
  self.assertTrue(other.exists())
 @unittest.skipUnless(os.name=='nt','Windows share-mode-zero')
 def test_transaction_blocks_uncooperative_editor_until_handles_release(self):
  real=m.write_held;attempted=[]
  def guarded(fd,data):
   if not attempted:
    with self.assertRaises(PermissionError):self.files['ledger'].write_bytes(b'owner-edit')
    backup=next(m.ARCHIVE.glob('*/ledger.before.json'))
    with self.assertRaises(PermissionError):backup.write_bytes(b'owner-edit')
    attempted.append(True)
   return real(fd,data)
  with mock.patch.object(m,'write_held',side_effect=guarded):self.assertEqual(m.reconcile(self.args)['state'],'operator_quarantined')
  self.assertEqual(attempted,[True]);self.assertEqual(next(iter(q.ledger_read()['records'].values()))['state'],'quarantined')
 @unittest.skipUnless(os.name=='nt','Windows share-mode-zero')
 def test_killed_partial_control_blocks_recovery_and_preserves_intent(self):
  with mock.patch.object(m,'write_held',side_effect=OSError('before first write')):
   with self.assertRaises(OSError):m.reconcile(self.args)
  directories=list(m.ARCHIVE.iterdir());self.assertEqual(len(directories),1);self.assertTrue((directories[0]/'intent.json').is_file());before_stop=self.files['stop'].read_bytes()
  code="import importlib.util,os,sys;from pathlib import Path\nsys.path.insert(0,sys.argv[3]);s=importlib.util.spec_from_file_location('child_reconcile',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\nwith m.exclusive_control(Path(sys.argv[2]),True) as fd:\n os.lseek(fd,0,0);os.write(fd,b'BAD');os.ftruncate(fd,3);os.fsync(fd);os._exit(37)\n"
  child=subprocess.run([sys.executable,'-I','-B','-c',code,str(STAGE/'static_import_reconcile_000012.py'),str(self.files['ledger']),str(Path(r'C:\EoG')/'tools/agent')],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=15)
  self.assertEqual(child.returncode,37,child.stderr.decode(errors='replace'));self.assertEqual(self.files['ledger'].read_bytes(),b'BAD')
  with self.assertRaisesRegex(ValueError,'control_file_changed'):m.reconcile(self.args)
  self.assertEqual(self.files['stop'].read_bytes(),before_stop);self.assertTrue((directories[0]/'ledger.before.json').exists());self.assertIsNotNone(m.parse(self.files['supervisor'].read_bytes())['pending'])
 def test_wrong_diagnostic_or_token_blocks(self):
  for mutate in ('late','token'):
   data=m.parse(self.files['progress'].read_bytes())
   if mutate=='late':data['diagnostic']['stage']='merge_replace'
   else:data['run_token']='c'*32
   self.files['progress'].write_bytes(m.encoded(data));self.args.progress_sha256=m.sha(self.files['progress'].read_bytes())
   with self.assertRaisesRegex(ValueError,'diagnostic_mismatch'):m.reconcile(self.args)
 def test_overlay_or_immutable_inventory_change_blocks(self):
  self.overlay.write_bytes(b'owner-edit')
  with self.assertRaises(ValueError):m.reconcile(self.args)
  self.overlay.write_bytes(b'original-overlay');(self.inspect/('verified-static-'+'c'*64+'.jsonl')).write_bytes(b'x')
  with self.assertRaises(ValueError):m.reconcile(self.args)
  self.assertIsNotNone(q.ledger_read()['pending'])
 def test_preview_does_not_create_backup_or_change_claim(self):
  self.args.apply=False;self.assertEqual(m.reconcile(self.args)['state'],'validated_preview');self.assertFalse(m.ARCHIVE.exists());self.assertIsNotNone(q.ledger_read()['pending'])
 def test_snapshot_only_reads_and_does_not_create_archive(self):
  before={k:v.read_bytes() for k,v in self.files.items()};snapshot=m.snapshot();self.assertEqual(snapshot['baseline_sha256'],self.args.baseline);self.assertFalse(m.ARCHIVE.exists())
  for name,raw in before.items():self.assertEqual(self.files[name].read_bytes(),raw)
 @unittest.skipUnless(os.name=='nt','Windows byte locks')
 def test_real_worker_lock_contention_fails_closed(self):
  with mock.patch.object(m.bridge,'file_lock',new=REAL_FILE_LOCK),mock.patch.object(m.bridge,'STATE',self.state):
   with REAL_FILE_LOCK(self.state/'worker.lock',wait=0):
    with self.assertRaises(TimeoutError):m.reconcile(self.args)
  self.assertFalse(m.ARCHIVE.exists());self.assertIsNotNone(q.ledger_read()['pending'])
class IncidentIdentityTests(unittest.TestCase):
 setUp=Tests.setUp
 def test_unknown_supervisor_pid_fails_closed(self):
  with mock.patch.object(m,'supervisor_pid_absent',return_value=False):
   with self.assertRaisesRegex(ValueError,'supervisor_absence_unverified'):m.reconcile(self.args)
  self.assertIsNotNone(q.ledger_read()['pending'])
 def test_wrong_attestation_time_is_rejected(self):
  self.args.supervisor_created+=1
  with self.assertRaisesRegex(ValueError,'supervisor_absence_unverified'):m.reconcile(self.args)

if __name__=='__main__':unittest.main(verbosity=2)
