import contextlib,datetime,hashlib,importlib.util,json,os,sys,threading,unittest
from pathlib import Path
from unittest import mock
ROOT=Path(os.environ.get('EOG_TEST_ROOT',str(Path(__file__).resolve().parents[2])));MODULE=Path(os.environ.get('EOG_TEST_STATIC_ADAPTER',str(ROOT/'tools/agent/static_import_adapter.py')))
sys.path.insert(0,str(ROOT/'tools/agent'));sys.path.insert(0,str(ROOT/'tests/agent'))
spec=importlib.util.spec_from_file_location('static_import_fixtures',ROOT/'tests/agent/test_nemotron_import.py');fixtures=importlib.util.module_from_spec(spec);spec.loader.exec_module(fixtures)
with mock.patch.dict(sys.modules,{'nemotron_import':fixtures.m}):
 spec=importlib.util.spec_from_file_location('static_import_adapter',MODULE);a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
m=fixtures.m;REAL_READ=m.mod_index.read_research
class Tests(unittest.TestCase):
 def setUp(self):
  self.fx=fixtures.ImportTests('runTest');self.fx.setUp();self.addCleanup(self.fx.doCleanups);f=self.fx
  (f.root/'.tmp').mkdir(exist_ok=True);self.results=f.root/'.cache/agent/static-jar-evidence-pass/results';self.results.mkdir(parents=True)
  report=f.result['evidence']['artifacts'][0];receipt=f.jar.with_suffix('.json')
  self.candidate={'artifact_sha256':f.sha,'artifact_source_url':f.src,'report_project_path':report['report'],'report_sha256':report['report_sha256'],'receipt_sha256':hashlib.sha256(receipt.read_bytes()).hexdigest()}
  item={'record_id':f.rid,'name':'Example','sha256':f.sha,'path':f.jar.relative_to(f.root).as_posix(),'source_url':f.src,'size_bytes':f.jar.stat().st_size}
  self.path=self.results/(f.rid.replace(':','-')+'--'+f.sha+'.json');self.path.write_text(json.dumps({'item':item,'attempts':[{'status':'audited_static_candidate','report':report['report'],'report_sha256':report['report_sha256'],'receipt_sha256':self.candidate['receipt_sha256']}]}))
  for obj,name,value in [(a,'ROOT',f.root),(a,'RESULTS',self.results),(a,'REPORTS',f.report.parent),(a.lookup,'lookup',lambda rid:[self.candidate])]:
   p=mock.patch.object(obj,name,value);p.start();self.addCleanup(p.stop)
 def test_preview_reaudits_synthetic_jar_and_preserves_provenance(self):
  before=datetime.datetime.now(datetime.timezone.utc)
  with mock.patch.object(m,'extract',wraps=m.extract) as extract:
   with a.adapted([self.fx.rid]) as observed:
    payload,manifest=m.prepare([self.fx.rid])
   self.assertGreaterEqual(extract.call_count,2)
  stamp=datetime.datetime.fromisoformat(observed);after=datetime.datetime.now(datetime.timezone.utc)
  self.assertLessEqual(stamp,after);self.assertGreaterEqual(stamp,before-datetime.timedelta(seconds=1))
  row=json.loads(payload);finding=row['findings'][0]
  self.assertEqual(finding['source_url'],self.fx.src);self.assertIn(self.fx.sha,finding['summary']);self.assertIn('runtime',finding['scope'])
  self.assertEqual(manifest['static_candidate_provenance'][0]['result_sha256'],hashlib.sha256(self.path.read_bytes()).hexdigest());self.assertIn('not the earlier static scan',manifest['observation_time_scope'])
  self.assertEqual(self.fx.research.read_text(),'baseline')
 def test_nested_adapters_fail_and_lock_releases_after_error(self):
  with a.adapted([self.fx.rid]):
   with self.assertRaisesRegex(RuntimeError,'adapter_already_active'):
    with a.adapted([self.fx.rid]):pass
   results=[]
   def other():
    try:
     with a.adapted([self.fx.rid]):results.append('unexpected')
    except RuntimeError as exc:results.append(str(exc))
   thread=threading.Thread(target=other);thread.start();thread.join(5)
   self.assertFalse(thread.is_alive());self.assertEqual(results,['adapter_already_active'])
  with mock.patch.object(a.lookup,'lookup',side_effect=ValueError('fixture')):
   with self.assertRaisesRegex(ValueError,'fixture'):
    with a.adapted([self.fx.rid]):pass
  with a.adapted([self.fx.rid]):pass
 def test_changed_source_result_fails_before_prepare(self):
  with a.adapted([self.fx.rid]):
   self.path.write_text('{}')
   with self.assertRaises((ValueError,KeyError)):m.prepare([self.fx.rid])
  self.assertEqual(self.fx.research.read_text(),'baseline')
 def test_held_candidate_never_reaches_reaudit(self):
  with mock.patch.object(a.lookup,'lookup',side_effect=ValueError('held')),mock.patch.object(m,'extract',side_effect=AssertionError('JAR touched')):
   with self.assertRaisesRegex(ValueError,'held'):
    with a.adapted([self.fx.rid]):pass
 def test_duplicate_existing_report_does_not_create_finding(self):
  self.fx.row['findings'].append({'source_url':self.fx.src,'summary':self.candidate['report_sha256']})
  with a.adapted([self.fx.rid]):payload,manifest=m.prepare([self.fx.rid])
  self.assertEqual(payload,b'');self.assertTrue(any(x['reason']=='audit_already_in_canonical_findings' for x in manifest['skipped']))
 def test_original_result_change_before_locked_merge_blocks_canonical_write(self):
  baseline=hashlib.sha256(self.fx.research.read_bytes()).hexdigest();before=self.fx.research.read_bytes();inspection=self.fx.root/'docs/research/inspections'
  @contextlib.contextmanager
  def changed_lock(path):
   self.path.write_text('{}');yield
  with mock.patch.object(m,'INSPECTIONS',inspection),mock.patch.object(m.mod_index,'research_write_lock',side_effect=changed_lock),mock.patch.object(m.mod_index,'_merge_research_locked') as merge:
   with a.adapted([self.fx.rid]):
    with self.assertRaises((ValueError,KeyError)):m.merge_verified([self.fx.rid],expected_sha256=baseline)
   merge.assert_not_called()
  self.assertEqual(self.fx.research.read_bytes(),before);self.assertFalse(inspection.exists())
 def test_real_atomic_merge_in_synthetic_overlay_then_deduplicates(self):
  f=self.fx;rid=f.rid
  attempt={'attempt_id':'existing','method':'provider','target':f.src,'observed_at':'2026-12-15T00:00:00+00:00','outcome':'success','evidence':'fixture'}
  finding={'attempt_id':'existing','field':'artifact_candidate','source_url':f.src,'summary':'candidate '+f.sha,'scope':'fixture','observed_at':attempt['observed_at']}
  f.row['attempts']=[attempt];f.row['findings']=[finding];f.research.write_text(json.dumps(f.row)+'\n',encoding='utf8')
  subject={'record_id':rid,'name':'Example','research_list':'manifest','list_entry':{'fields':{'Link':''}}}
  baseline=hashlib.sha256(f.research.read_bytes()).hexdigest();before=f.research.read_bytes()
  with mock.patch.object(m.mod_index,'ROOT',f.root),mock.patch.object(m.mod_index,'OUT',f.research.parent),mock.patch.object(m.mod_index,'research_subjects',return_value={rid:subject}),mock.patch.object(m.mod_index,'read_research',new=REAL_READ),mock.patch.object(m,'INSPECTIONS',f.root/'docs/research/inspections'):
   with a.adapted([rid]):result=m.merge_verified([rid],expected_sha256=baseline)
   self.assertTrue(result['changed']);after=f.research.read_bytes();self.assertNotEqual(after,before)
   row=json.loads(after);self.assertEqual(len(row['findings']),2);self.assertEqual(len(row['attempts']),2)
   with a.adapted([rid]):second=m.merge_verified([rid],expected_sha256=hashlib.sha256(after).hexdigest())
   self.assertEqual(second['status'],'empty');self.assertEqual(f.research.read_bytes(),after)
 def test_merge_delegates_existing_verified_lock_and_writes_only_fixture(self):
  inspection=self.fx.root/'docs/research/inspections';baseline=hashlib.sha256(self.fx.research.read_bytes()).hexdigest()
  def merge(batch,expected):self.assertEqual(expected,baseline);print(json.dumps({'changed':True}));return 0
  with mock.patch.object(m,'INSPECTIONS',inspection),mock.patch.object(m.mod_index,'research_write_lock',side_effect=lambda _:contextlib.nullcontext()),mock.patch.object(m.mod_index,'_merge_research_locked',side_effect=merge) as merged:
   with a.adapted([self.fx.rid]):result=m.merge_verified([self.fx.rid],expected_sha256=baseline)
  merged.assert_called_once();self.assertTrue((self.fx.root/result['manifest']).is_file());self.assertEqual(self.fx.research.read_text(),'baseline')
if __name__=='__main__':unittest.main(verbosity=2)