import contextlib,importlib.util,io,json,os,pathlib,socket,subprocess,sys,tempfile,unittest
from unittest import mock

PROJECT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
MODULE=pathlib.Path(os.environ.get('EOG_TEST_PREPARATION_REVIEW',str(PROJECT/'tools/agent/preparation_nvidia_review.py')))
spec=importlib.util.spec_from_file_location('preparation_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class PreparationReviewTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=PROJECT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name)
  self.files={name:[name+'.py'] for name in m.FILES}
  for paths in self.files.values():(self.root/paths[0]).write_text('source = 1\n')
  patches=[mock.patch.object(m,'ROOT',self.root),mock.patch.object(m,'FILES',self.files),
   mock.patch.object(m.artifact_rights,'load_current_policy',return_value={'record_ids':frozenset(),'sha256':frozenset(),'reason':'fixture'}),
   mock.patch.object(m.snapshot,'open_checked',side_effect=lambda path,root:path.open('rb')),
   mock.patch.object(m.bridge,'BRIDGE_LIMITS_CONTRACT','eog-nvidia-actual-starts/v2',create=True),
   mock.patch.object(m.bridge,'BRIDGE_REASONING_CONTRACT','eog-nvidia-task-reasoning/v1',create=True),
   mock.patch.object(m.bridge,'settings',return_value=['synthetic-key']),
   mock.patch.object(m.bridge,'file_lock',side_effect=lambda *a,**k:contextlib.nullcontext())]
  for patch in patches:patch.start();self.addCleanup(patch.stop)
 def snapshot(self):return {paths[0]:m.digest((self.root/paths[0]).read_bytes()) for paths in self.files.values()}
 def fake(self,task,keys,**callbacks):
  self.assertEqual((task['max_tokens'],task['reasoning_effort']),(2048,'none'))
  callbacks['attempt_guard']('before_reservation',0);callbacks['attempt_reserve']('reserve',0)
  callbacks['attempt_guard']('before_request',0);callbacks['attempt_guard']('after_request',0)
  return {'id':task['id'],'ok':True,'finish_reason':'stop','content':'Unverified example.'}
 def test_four_roles_use_guarded_routine_requests_and_complete_report(self):
  with mock.patch.object(m.bridge,'query',side_effect=self.fake),contextlib.redirect_stdout(io.StringIO()) as output:
   self.assertEqual(m.main(),0)
  summary=json.loads(output.getvalue());self.assertEqual(summary['successful'],4)
  report=json.loads((self.root/summary['report']).read_text());self.assertEqual(len(report['results']),4)
  self.assertIn('Unverified',report['scope']);self.assertEqual(len(list((self.root/'.cache/agent/preparation-nvidia-review/requests').rglob('*.json'))),4)
 def test_empty_or_truncated_output_is_incomplete(self):
  for response in ({'ok':True,'finish_reason':'length','content':'partial'}, {'ok':True,'finish_reason':'stop','content':''}):
   state=self.root/str(len(list(self.root.iterdir())));state.mkdir()
   with mock.patch.object(m.bridge,'query',return_value=response):
    result=m.run_role({'id':'instructions','prompt':'fixture','reasoning_effort':'none','max_tokens':2048},[],self.snapshot(),state)
   self.assertEqual(result['error_code'],'REVIEW_INCOMPLETE')
 def test_changed_source_blocks_before_reserve(self):
  snap=self.snapshot();state=self.root/'state';state.mkdir()
  def query(task,keys,**callbacks):
   (self.root/self.files['instructions'][0]).write_text('changed = True\n')
   callbacks['attempt_guard']('before_reservation',0)
   self.fail('unexpected network attempt')
  with mock.patch.object(m.bridge,'query',side_effect=query):
   result=m.run_role({'id':'instructions','prompt':'fixture','reasoning_effort':'none','max_tokens':2048},[],snap,state)
  self.assertEqual(result['error_code'],'REVIEW_DEFERRED');self.assertFalse(list(state.glob('*.json')))
 def test_role_budget_has_three_durable_claims(self):
  snap=self.snapshot();state=self.root/'state';state.mkdir()
  def query(task,keys,**callbacks):
   for _ in range(3):callbacks['attempt_reserve']('reserve',0)
   with self.assertRaisesRegex(ValueError,'request_budget_exhausted'):callbacks['attempt_reserve']('reserve',0)
   return {'id':task['id'],'ok':True,'finish_reason':'stop','content':'fixture'}
  with mock.patch.object(m.bridge,'query',side_effect=query):m.run_role({'id':'instructions'},[],snap,state)
  self.assertEqual(json.loads((state/'instructions.json').read_text())['attempts'],3)
 def test_missing_bridge_contract_fails_before_source_or_query(self):
  with mock.patch.object(m.bridge,'BRIDGE_REASONING_CONTRACT',None),mock.patch.object(m,'read_source',side_effect=AssertionError('unexpected read')):
   with self.assertRaisesRegex(RuntimeError,'shared_reasoning_bridge_not_ready'):m.main()
 def test_common_credentials_are_refused_before_use(self):
  path=self.root/self.files['instructions'][0]
  for content in ('value="sk-ant-'+('A'*24)+'"', 'value="xoxb-'+('A'*24)+'"', 'value="AKIA'+('A'*16)+'"', 'password = "'+('q'*20)+'"'):
   path.write_text(content)
   with self.assertRaisesRegex(ValueError,'possible_secret'):m.read_source(path.name)
 @unittest.skipUnless(os.name=='nt','Windows junction fixture')
 def test_state_junction_is_rejected_before_any_write_or_query(self):
  parent=self.root/'.cache/agent';parent.mkdir(parents=True);target=self.root/'junction-target';target.mkdir()
  link=parent/'preparation-nvidia-review'
  result=subprocess.run(['cmd.exe','/c','mklink','/J',str(link),str(target)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
  if result.returncode:self.skipTest('could not create isolated junction')
  with mock.patch.object(m.bridge,'query',side_effect=AssertionError('must not call')):
   with self.assertRaisesRegex(RuntimeError,'unsafe_reparse_path'):m.main()
   with self.assertRaisesRegex(RuntimeError,'unsafe_reparse_path'):m.atomic(link/'report.json',{})
  self.assertEqual(list(target.iterdir()),[])

if __name__=='__main__':unittest.main()
