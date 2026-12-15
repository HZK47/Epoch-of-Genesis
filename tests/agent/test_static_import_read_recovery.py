import contextlib,hashlib,importlib.util,json,os,tempfile,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));MODULE=Path(os.environ.get('EOG_TEST_STABLE_RECOVERY',str(ROOT/'tools/agent/reconcile_stable_read_000001.py')))
spec=importlib.util.spec_from_file_location('read_recovery',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
REAL_VERIFY=m.verify_processes
class RecoveryTests(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory(dir=ROOT/'.tmp');self.addCleanup(self.t.cleanup);self.root=Path(self.t.name);self.state=self.root/'state';self.state.mkdir();self.research=self.root/'overlay.jsonl';self.research.write_bytes(b'fixture overlay');self.hash='c'*64
  self.files={'supervisor':self.state/'supervisor-state.json','progress':self.state/'progress.json','ledger':self.state/'ledger.json','lease':self.state/'active-child.json','stop':self.state/'stop.requested'}
  values={'supervisor':{'schema':'eog-static-import-supervisor/v1','sequence':4,'pending':{'sequence':4,'token':m.TOKEN,'pid':m.QUEUE_PID,'created':m.QUEUE_CREATED},'last':None,'state':'reconciliation_required'},'progress':{'state':'reconciliation_required','record_id':m.RID,'reason':'imported_finding_unverified','run_token':m.TOKEN},'ledger':{'schema':'eog-static-import-queue/v1','records':{'a'*64:{'record_id':m.RID,'attempts':1,'state':'already_present','finding_hash':self.hash}},'pending':None,'discovery':{}},'lease':{'schema':'eog-static-import-child/v1','pid':m.ADAPTER_PID,'process_created':m.ADAPTER_CREATED},'stop':{'requested':True}}
  for n,v in values.items():self.files[n].write_bytes(m.r.encoded(v))
  for obj,name,value in [(m,'STATE',self.state),(m,'FILES',self.files),(m,'ARCHIVE',self.state/'reconciliations'),(m,'RESEARCH',self.research),(m.q,'RESEARCH',self.research)]:
   p=mock.patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
  for obj,name,value in [(m,'verify_processes',lambda:None),(m.lookup,'lookup',lambda rid:[{'id':rid}]),(m.q,'imported_finding_hash',lambda rid,values:self.hash),(m.bridge,'file_lock',lambda *a,**k:contextlib.nullcontext()),(m.mod_index,'research_write_lock',lambda *a,**k:contextlib.nullcontext())]:
   p=mock.patch.object(obj,name,side_effect=value);p.start();self.addCleanup(p.stop)
  self.snap=m.snapshot()
 def run_case(self,apply=True):return m.execute(self.snap['files'],self.snap['baseline'],apply)
 def test_verified_recovery_preserves_everything_except_supervisor_claim(self):
  before={n:p.read_bytes() for n,p in self.files.items()};self.assertEqual(self.run_case(False)['state'],'validated_preview');self.assertFalse(m.ARCHIVE.exists())
  out=self.run_case();self.assertEqual(out['state'],'supervisor_claim_archived');self.assertEqual(m.r.parse(self.files['supervisor'].read_bytes())['state'],'stopped');self.assertIsNone(m.r.parse(self.files['supervisor'].read_bytes())['pending'])
  for n in ('progress','ledger','lease','stop'):self.assertEqual(self.files[n].read_bytes(),before[n])
  self.assertTrue((m.ARCHIVE/out['operation']/'receipt.json').exists());self.assertEqual(self.run_case()['operation'],out['operation'])
 def test_finding_mismatch_and_timeout_do_not_mutate(self):
  for outcome in ('d'*64,TimeoutError('fixture')):
   with self.subTest(outcome=type(outcome).__name__),mock.patch.object(m.q,'imported_finding_hash',side_effect=outcome if isinstance(outcome,Exception) else None,return_value=outcome):
    with self.assertRaises((ValueError,TimeoutError)):self.run_case()
   self.assertFalse(m.ARCHIVE.exists());self.assertIsNotNone(m.r.parse(self.files['supervisor'].read_bytes())['pending'])
 def test_missing_stop_changed_controls_and_live_process_block(self):
  for mode in ('stop','control','process'):
   with self.subTest(mode=mode):
    before=self.files['stop'].read_bytes()
    if mode=='stop':self.files['stop'].write_bytes(m.r.encoded({'requested':False}));self.snap['files']['stop']=m.r.sha(self.files['stop'].read_bytes())
    if mode=='control':self.files['progress'].write_bytes(b'{}')
    with mock.patch.object(m,'verify_processes',side_effect=ValueError('live') if mode=='process' else None):
     with self.assertRaises(ValueError):self.run_case()
    if mode=='stop':self.files['stop'].write_bytes(before);self.snap['files']['stop']=m.r.sha(before)
    if mode=='control':self.files['progress'].write_bytes(m.r.encoded({'state':'reconciliation_required','record_id':m.RID,'reason':'imported_finding_unverified','run_token':m.TOKEN}))
   self.assertIsNotNone(m.r.parse(self.files['supervisor'].read_bytes())['pending'])
 def test_crash_after_intent_replays_only_exact_preimages(self):
  real=m.r.write_held
  with mock.patch.object(m.r,'write_held',side_effect=OSError('fixture')):
   with self.assertRaises(OSError):self.run_case()
  self.assertEqual(self.run_case()['state'],'supervisor_claim_archived')
 def test_crash_after_supervisor_write_replays_from_archived_preimages(self):
  real=m.importer.write_immutable
  def fail_receipt(path,data):
   if path.name=='receipt.json':raise OSError('fixture')
   return real(path,data)
  with mock.patch.object(m.importer,'write_immutable',side_effect=fail_receipt):
   with self.assertRaises(OSError):self.run_case()
  self.assertIsNone(m.r.parse(self.files['supervisor'].read_bytes())['pending'])
  self.assertEqual(self.run_case()['state'],'supervisor_claim_archived')
 def test_changed_source_evidence_blocks_before_publication(self):
  with mock.patch.object(m.lookup,'lookup',side_effect=[[{'v':1}],[{'v':2}]]):
   with self.assertRaisesRegex(ValueError,'finding_unverified'):self.run_case()
  self.assertFalse(m.ARCHIVE.exists());self.assertIsNotNone(m.r.parse(self.files['supervisor'].read_bytes())['pending'])
 def test_process_census_and_code_mismatch_fail_closed(self):
  for mode in ('supervisor','child','related','code'):
   with self.subTest(mode=mode),mock.patch.object(m,'verify_processes',new=REAL_VERIFY),mock.patch.object(m,'pid_absent',return_value=mode!='supervisor'),mock.patch.object(m.scheduler,'original_process_dead',return_value=mode!='child'),mock.patch.object(m.r,'no_related_processes',return_value=mode!='related'),mock.patch.object(m.r,'code_file',side_effect=ValueError('changed') if mode=='code' else None):
    with self.assertRaises(ValueError):m.verify_processes()
 def test_uncooperative_open_blocks_before_change(self):
  with self.files['ledger'].open('rb'):
   with self.assertRaises(OSError):self.run_case()
  self.assertIsNotNone(m.r.parse(self.files['supervisor'].read_bytes())['pending'])
if __name__=='__main__':unittest.main(verbosity=2)