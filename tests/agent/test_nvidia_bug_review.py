import contextlib,ctypes,hashlib,importlib.util,json,os,pathlib,subprocess,sys,tempfile,threading,time,unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

PROJECT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
MODULE=pathlib.Path(os.environ.get('EOG_TEST_BUG_REVIEW',str(PROJECT/'tools/agent/nvidia_bug_review.py')))
spec=importlib.util.spec_from_file_location('bug_review_fixture',MODULE);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=PROJECT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name)
  self.tools=self.root/'tools';self.tools.mkdir();self.state=self.root/'.cache/agent/nvidia-bug-review';self.state.mkdir(parents=True)
  self.bugs=self.root/'docs/agent/bug-reports.json';self.bugs.parent.mkdir(parents=True)
  for key,value in [('ROOT',self.root),('STATE',self.state),('BUGS',self.bugs),('LOCK',self.state/'bug-list.lock'),('STOP',self.state/'stop.requested'),('PROGRESS',self.state/'progress.json')]:
   p=mock.patch.object(m,key,value);p.start();self.addCleanup(p.stop)
  p=mock.patch.object(m.bridge,'file_lock',side_effect=lambda *a,**k:contextlib.nullcontext());p.start();self.addCleanup(p.stop)
  p=mock.patch.object(m.artifact_rights,'load_current_policy',return_value={'record_ids':frozenset(),'sha256':frozenset(),'reason':'fixture'});p.start();self.addCleanup(p.stop)
  p=mock.patch.object(m.bridge,'BRIDGE_REASONING_CONTRACT','eog-nvidia-task-reasoning/v1',create=True);p.start();self.addCleanup(p.stop)
 def put(self,name,text):
  path=self.root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text,encoding='utf8');return path
 def outputs(self,findings=None,fixed=None):
  return {role:({'findings':findings or [],'verified_fixed':fixed or []} if role=='reviewer' else {'findings':findings or []}) for role in m.ROLES}
 def test_path_and_inline_secret_refusal(self):
  self.put('tools/ok.py','value = 1\n');self.assertEqual(m.snapshot(['tools/ok.py'])['files'][0]['path'],'tools/ok.py')
  for value in ('../secrets.py','.cache/private.py','tools/.env','C:/outside.py','tools\\escape.py','docs/research/held.json','.mcp.json'):
   with self.subTest(value=value),self.assertRaises(ValueError):m.snapshot([value])
  self.put('tools/unsafe.py','password = "abcdefghijklmnop1234"\n')
  with self.assertRaisesRegex(ValueError,'possible_secret'):m.snapshot(['tools/unsafe.py'])
 def test_snapshot_is_immutable_and_detects_forged_text(self):
  path=self.put('tools/ok.py','value = 1\n');snap=m.snapshot(['tools/ok.py']);self.assertTrue(m.snapshot_still_current(snap))
  forged=json.loads(json.dumps(snap));forged['files'][0]['text']='value = 2\n';self.assertFalse(m.snapshot_still_current(forged))
  path.write_text('value = 2\n');self.assertFalse(m.snapshot_still_current(snap))
 def test_rights_held_path_or_hash_are_rejected(self):
  path=self.put('tools/a.py','x=1\n');digest=m.sha(path.read_bytes())
  with mock.patch.object(m.artifact_rights,'load_current_policy',return_value={'record_ids':frozenset(),'sha256':frozenset([digest]),'reason':'fixture'}):
   with self.assertRaisesRegex(ValueError,'rights_held_snapshot'):m.snapshot(['tools/a.py'])
  with mock.patch.object(m.artifact_rights,'assert_named_path_allowed',side_effect=ValueError('held_path')):
   with self.assertRaisesRegex(ValueError,'held_path'):m.snapshot(['tools/a.py'])
 def test_snapshot_impact_map_finds_candidate_caller_and_importer(self):
  first=self.put('tools/a.py','def target():\n    return 1\n');self.put('tools/b.py','from a import target\ntarget()\n')
  before=m.snapshot(['tools/a.py','tools/b.py']);map1=m.impact_map(before)
  self.assertTrue(any(e['from_path']=='tools/b.py' and e['to_path']=='tools/a.py' and e['symbol']=='target' for e in map1['candidate_edges']))
  first.write_text('def target():\n    return 2\n');after=m.snapshot(['tools/a.py','tools/b.py']);self.assertNotEqual(m.sha(m.canonical(before)),m.sha(m.canonical(after)))
  self.assertTrue(any(e['from_path']=='tools/b.py' and e['to_path']=='tools/a.py' for e in m.impact_map(after)['candidate_edges']))
  self.assertIn('unlisted relationships remain unknown',map1['scope'])
 def test_confirmed_only_deterministic_proof_and_preserves_user_entries(self):
  self.put('tools/broken.py','def broken(:\n pass\n');snap=m.snapshot(['tools/broken.py'])
  legacy={'id':'legacy','custom':'do not change'};self.bugs.write_text(json.dumps([legacy]));_,before=m.read_board()
  out=self.outputs([{'path':'tools/broken.py','line':1,'proof_kind':'python_syntax'},{'path':'tools/broken.py','line':1,'proof_kind':'logical_guess'}])
  result=m.process_round(snap,out,before);rows=json.loads(self.bugs.read_text());self.assertEqual(result['confirmed_added'],1)
  self.assertEqual(rows[0],legacy);self.assertEqual(set(rows[1]),m.ISSUE_KEYS);self.assertFalse(rows[1]['patched'])
  self.assertEqual(rows[1]['risks'],[{'level':'high','risk':'The file cannot be parsed by the corresponding standard parser.'}])
  self.assertRegex(rows[1]['reported'],r'^\d\d/\d\d/\d{4}-\d\d:\d\d:\d\d\.\d{4}$')
 def test_only_patched_reviewer_verified_and_reproduced_fix_is_removed(self):
  file=self.put('tools/broken.py','def broken(:\n pass\n');snap=m.snapshot(['tools/broken.py']);m.ensure_board();_,baseline=m.read_board()
  m.process_round(snap,self.outputs([{'path':'tools/broken.py','line':1,'proof_kind':'python_syntax'}]),baseline)
  bug=json.loads(self.bugs.read_text())[0];identifier=bug['id'];m.mark_patched(identifier)
  _,baseline=m.read_board();m.process_round(snap,self.outputs(fixed=[identifier]),baseline);self.assertEqual(len(json.loads(self.bugs.read_text())),1)
  file.write_text('def broken():\n return 1\n');fresh=m.snapshot(['tools/broken.py']);_,baseline=m.read_board()
  result=m.process_round(fresh,self.outputs(fixed=[identifier]),baseline);self.assertEqual(result['verified_removed'],1);self.assertEqual(json.loads(self.bugs.read_text()),[])
  self.assertGreaterEqual(len(list((self.state/'history').glob('*.json'))),3)
 def test_concurrent_board_or_source_change_blocks_commit(self):
  path=self.put('tools/broken.py','def bad(:\n pass\n');snap=m.snapshot(['tools/broken.py']);m.ensure_board();_,baseline=m.read_board()
  self.bugs.write_text('[{"id":"user-edit"}]')
  with self.assertRaisesRegex(ValueError,'bug_list_changed'):m.process_round(snap,self.outputs(),baseline)
  self.assertEqual(json.loads(self.bugs.read_text()),[{'id':'user-edit'}])
  _,baseline=m.read_board();path.write_text('fixed = True\n')
  with self.assertRaisesRegex(ValueError,'snapshot_changed'):m.process_round(snap,self.outputs(),baseline)
 def test_each_of_four_roles_holds_a_distinct_shared_agent_lease(self):
  self.put('tools/a.py','x=1\n');snap=m.snapshot(['tools/a.py']);guard=threading.Lock();barrier=threading.Barrier(4);active=set();seen=[]
  @contextlib.contextmanager
  def lease():
   tid=threading.get_ident()
   with guard:active.add(tid);seen.append(len(active))
   try:yield
   finally:
    with guard:active.remove(tid)
  def query(task,keys,**kwargs):barrier.wait(timeout=5);return {'ok':True,'finish_reason':'stop','content':'{"review_status":"complete","review_summary":"Reviewed cited source.","findings":[],"verified_fixed":[],"impacts":[]}'}
  with mock.patch.object(m.bridge,'BRIDGE_LIMITS_CONTRACT','eog-nvidia-actual-starts/v2',create=True),mock.patch.object(m.bridge,'agent_lease',side_effect=lease,create=True):
   with ThreadPoolExecutor(max_workers=4) as pool:values=list(pool.map(lambda role:m.call_role(role,snap,[],query=query,keys=['synthetic']),m.ROLES))
  self.assertEqual(len(values),4);self.assertEqual(max(seen),4);self.assertFalse(active)
 def test_bridge_without_v2_contract_fails_before_query(self):
  called=[]
  with mock.patch.object(m.bridge,'BRIDGE_LIMITS_CONTRACT',None,create=True):
   with self.assertRaisesRegex(RuntimeError,'shared_bridge_not_ready'):m.call_role('reviewer',{'files':[]},[],query=lambda *a,**k:called.append(1))
  self.assertFalse(called)
 def test_bridge_without_reasoning_contract_fails_before_query(self):
  with mock.patch.object(m.bridge,'BRIDGE_LIMITS_CONTRACT','eog-nvidia-actual-starts/v2',create=True),mock.patch.object(m.bridge,'BRIDGE_REASONING_CONTRACT',None,create=True),mock.patch.object(m.bridge,'agent_lease',side_effect=AssertionError('must not acquire'),create=True):
   with self.assertRaisesRegex(RuntimeError,'shared_bridge_not_ready'):m.call_role('reviewer',{'files':[]},[])
 def test_partial_role_failure_is_visible_without_promoting_findings(self):
  self.put('tools/a.py','x=1\n');snap=m.snapshot(['tools/a.py'])
  def invoke(role,path):
   if role=='crawler_b':raise ValueError('synthetic')
   return {'findings':[]}
  with self.assertRaisesRegex(ValueError,'review_team_incomplete'):m.run_roles(snap,[],invoke=invoke)
  roles=m.status()['partial_roles']['roles'];self.assertEqual(roles['crawler_b'],'deferred');self.assertEqual(roles['reviewer'],'completed')
  self.assertFalse(self.bugs.exists())
 def test_empty_or_incomplete_model_output_is_not_a_completed_review(self):
  self.put('tools/a.py','x=1\n');snap=m.snapshot(['tools/a.py'])
  for payload in ('{}','{"review_status":"complete","review_summary":"","findings":[],"verified_fixed":[],"impacts":[]}'):
   with self.assertRaisesRegex(ValueError,'model_output_invalid'):
    m.query_role('reviewer',snap,[],query=lambda *a,**k:{'ok':True,'finish_reason':'stop','content':payload},keys=[])
 def test_reasoning_and_output_budget_by_role_and_truncation_deferred(self):
  self.put('tools/a.py','x=1\n');snap=m.snapshot(['tools/a.py']);seen={}
  def query(task,keys,**kwargs):
   seen[task['id']]=task
   return {'ok':True,'finish_reason':'length','content':'{}'}
  for role in m.ROLES:
   with self.assertRaisesRegex(ValueError,'model_role_incomplete'):m.query_role(role,snap,[],query=query,keys=[])
  for role in ('crawler_a','crawler_b'):
   self.assertEqual((seen[role]['reasoning_effort'],seen[role]['max_tokens']),('none',2048))
  for role in ('risk_assessor','reviewer'):
   self.assertEqual((seen[role]['reasoning_effort'],seen[role]['max_tokens']),('medium',8192))
 def test_per_attempt_guard_and_durable_request_budget(self):
  path=self.put('tools/a.py','x=1\n');snap=m.snapshot(['tools/a.py']);m.ensure_board()
  def query(task,keys,**kw):
   kw['attempt_guard']('before_reservation',0)
   for _ in range(3):kw['attempt_reserve']('reserve',0)
   with self.assertRaisesRegex(ValueError,'role_request_budget_exhausted'):kw['attempt_reserve']('reserve',0)
   path.write_text('x=2\n')
   with self.assertRaisesRegex(ValueError,'snapshot_or_rights_changed'):kw['attempt_guard']('before_request',0)
   return {'ok':True,'finish_reason':'stop','content':'{"review_status":"complete","review_summary":"Reviewed source.","findings":[],"verified_fixed":[],"impacts":[]}'}
  m.query_role('reviewer',snap,[],query=query,keys=[])
 def test_model_and_bridge_contract_are_bound_to_request_budget(self):
  self.put('tools/a.py','x=1\n');snap=m.snapshot(['tools/a.py']);m.ensure_board()
  def query(task,keys,**kwargs):
   kwargs['attempt_guard']('before_reservation',0);kwargs['attempt_reserve']('reserve',0)
   return {'ok':True,'finish_reason':'stop','content':'{"review_status":"complete","review_summary":"Reviewed source.","findings":[],"verified_fixed":[],"impacts":[]}'}
  m.query_role('reviewer',snap,[],query=query,keys=[])
  with mock.patch.object(m,'MODEL','fixture-model'):m.query_role('reviewer',snap,[],query=query,keys=[])
  with mock.patch.object(m.bridge,'BRIDGE_REASONING_CONTRACT','fixture-contract',create=True):m.query_role('reviewer',snap,[],query=query,keys=[])
  self.assertEqual(len(list((self.state/'request-budgets').glob('*.json'))),3)
 def test_risk_map_keeps_only_valid_cited_nonsecret_entries(self):
  self.put('tools/a.py','x=1\n');snap=m.snapshot(['tools/a.py']);raw={'impacts':[{'path':'tools/a.py','line':1,'impact':'Callers may fail','validation':'Run parser tests'}, {'path':'outside.py','line':1,'impact':'bad','validation':'bad'}]}
  result=m.validated_risk(raw,snap);self.assertEqual(len(result),1);self.assertEqual(result[0]['scope'],'unverified_model_assessment')
 def test_java_advisories_require_exact_citation_and_never_enter_bug_list(self):
  self.put('tools/A.java','class A {\n  void run() {}\n}\n');snap=m.snapshot(['tools/A.java']);m.ensure_board();_,baseline=m.read_board()
  item={'path':'tools/A.java','line':2,'proof_kind':'needs_verification','description':'Possible missing callback','excerpt':'  void run() {}'}
  bad=dict(item,excerpt='wrong');outputs=self.outputs([item,bad]);m.process_round(snap,outputs,baseline)
  self.assertEqual(json.loads(self.bugs.read_text()),[]);advice=m.advisory_candidates(snap,outputs)
  self.assertEqual(len(advice),1);self.assertEqual(advice[0]['status'],'unverified_requires_claude_validation')
  self.assertEqual(set(advice[0]['reported_by']),{'crawler_a','crawler_b','reviewer'})
 def test_monitor_retains_advisory_pointer_and_detects_tampering(self):
  self.put('tools/A.java','class A {}\n');m.ensure_board()
  item={'path':'tools/A.java','line':1,'proof_kind':'needs_verification','description':'Check callers','excerpt':'class A {}'}
  with mock.patch.object(m,'run_roles',return_value=self.outputs([item])),mock.patch.object(m,'pause',side_effect=lambda n:m.STOP.write_text('{}') if n!=m.DEBOUNCE_SECONDS else None):m.monitor(['tools/A.java'])
  result=m.advisories();self.assertEqual(len(result['items']),1);self.assertIn('not confirmed',result['scope'])
  progress=json.loads(m.PROGRESS.read_text());self.assertEqual(progress['state'],'stopped');self.assertEqual(progress['report_snapshot_sha256'],progress['snapshot_sha256'])
  (self.root/progress['advisories']).write_text('{}')
  with self.assertRaisesRegex(ValueError,'advisory_hash_mismatch'):m.advisories()
 def test_incremental_monitor_reruns_only_when_listed_snapshot_changes(self):
  path=self.put('tools/a.py','x=1\n');m.ensure_board();calls=[];pauses=[]
  def roles(snap,board):calls.append(snap);return self.outputs()
  def pause(seconds):
   if seconds==m.DEBOUNCE_SECONDS:return
   pauses.append(1)
   if len(pauses)==1:path.write_text('x=2\n')
   else:m.STOP.write_text('{}')
  with mock.patch.object(m,'run_roles',side_effect=roles),mock.patch.object(m,'pause',side_effect=pause):m.monitor(['tools/a.py'])
  self.assertEqual(len(calls),2);self.assertEqual(len(list((self.state/'reports').glob('*.json'))),2)
  self.assertEqual(json.loads(m.PROGRESS.read_text())['state'],'stopped')
 def test_debounce_does_not_submit_snapshot_changed_during_typing(self):
  path=self.put('tools/a.py','x=1\n');m.ensure_board();seen=[];pauses=[]
  def pause(seconds):
   if seconds==m.DEBOUNCE_SECONDS:
    pauses.append(seconds)
    if len(pauses)==1:path.write_text('x=2\n')
   else:m.STOP.write_text('{}')
  def roles(snap,board):seen.append(snap['files'][0]['text']);return self.outputs()
  with mock.patch.object(m,'pause',side_effect=pause),mock.patch.object(m,'run_roles',side_effect=roles):m.monitor(['tools/a.py'])
  self.assertEqual([text.replace('\r\n','\n') for text in seen],['x=2\n'])
 def test_changed_role_budget_invalidates_review_cache(self):
  self.put('tools/a.py','x=1\n');m.ensure_board();seen=[];pauses=[]
  settings=json.loads(json.dumps(m.ROLE_SETTINGS))
  def pause(seconds):
   if seconds==m.DEBOUNCE_SECONDS:return
   pauses.append(seconds)
   if len(pauses)==1:settings['reviewer']['max_tokens']=9000
   else:m.STOP.write_text('{}')
  def roles(snap,board):seen.append(settings['reviewer']['max_tokens']);return self.outputs()
  with mock.patch.object(m,'ROLE_SETTINGS',settings),mock.patch.object(m,'pause',side_effect=pause),mock.patch.object(m,'run_roles',side_effect=roles):m.monitor(['tools/a.py'])
  self.assertEqual(seen,[8192,9000])
 def test_stop_after_roles_prevents_any_bug_list_mutation(self):
  self.put('tools/broken.py','def bad(:\n pass\n');m.ensure_board();before=self.bugs.read_bytes()
  def roles(snap,board):m.STOP.write_text('{}');return self.outputs([{'path':'tools/broken.py','line':1,'proof_kind':'python_syntax'}])
  with mock.patch.object(m,'run_roles',side_effect=roles):m.monitor(['tools/broken.py'])
  self.assertEqual(self.bugs.read_bytes(),before);self.assertEqual(json.loads(m.PROGRESS.read_text())['state'],'stopped')
 def test_failed_advisory_publication_does_not_mark_round_completed(self):
  self.put('tools/a.py','x=1\n');m.ensure_board();original=m.atomic
  def atomic(path,data):
   if pathlib.Path(path).parent.name=='advisories':raise OSError('synthetic publication failure')
   return original(path,data)
  def pause(seconds):
   if seconds!=m.DEBOUNCE_SECONDS:m.STOP.write_text('{}')
  with mock.patch.object(m,'run_roles',return_value=self.outputs()),mock.patch.object(m,'atomic',side_effect=atomic),mock.patch.object(m,'pause',side_effect=pause):m.monitor(['tools/a.py'])
  progress=json.loads(m.PROGRESS.read_text());self.assertEqual(progress['state'],'stopped');self.assertFalse(progress['completed'])
 def test_role_worker_refuses_forged_source_before_query(self):
  self.put('tools/a.py','x=1\n');snap=m.snapshot(['tools/a.py']);snap['files'][0]['text']='x=2\n'
  payload=m.canonical({'snapshot':snap,'board':[]})+b'\n';path=self.state/'rounds'/(m.sha(payload)+'.json');path.parent.mkdir();path.write_bytes(payload)
  with mock.patch.object(m.bridge,'BRIDGE_LIMITS_CONTRACT','eog-nvidia-actual-starts/v2',create=True),mock.patch.object(m.bridge,'agent_lease',side_effect=lambda:contextlib.nullcontext(),create=True),mock.patch.object(m,'query_role',side_effect=AssertionError('must not send')):
   with self.assertRaisesRegex(ValueError,'invalid_role_snapshot'):m.role_worker('reviewer',path)
 def test_mcp_adapter_only_dispatches_explicit_actions(self):
  adapter=MODULE.parent/'nvidia_bug_review_mcp.py';spec=importlib.util.spec_from_file_location('fixture_adapter',adapter);module=importlib.util.module_from_spec(spec)
  with mock.patch.dict(sys.modules,{'nvidia_bug_review':m}):spec.loader.exec_module(module)
  with mock.patch.object(m,'start',return_value={'state':'running'}) as start:
   self.assertEqual(module.handle({'action':'start','files':['tools/a.py']}),{'state':'running'});start.assert_called_once()
  with mock.patch.object(m,'advisories',return_value={'items':[]}):self.assertEqual(module.handle({'action':'advisories'}),{'items':[]})
  with self.assertRaisesRegex(ValueError,'invalid_arguments'):module.handle({'action':'status','extra':'bad'})
 @unittest.skipUnless(os.name=='nt','Windows job objects')
 def test_role_process_dies_with_crashed_parent(self):
  guard=MODULE.parent/'nvidia_review_process.py';target=self.root/'target.py';ready=self.root/'pids';parent=self.root/'parent.py'
  target.write_text("import os,pathlib,subprocess,sys,time\np=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)'])\npathlib.Path(sys.argv[1]).write_text(str(os.getpid())+' '+str(p.pid))\ntime.sleep(60)\n")
  parent.write_text("import importlib.util,os,pathlib,sys,time\ns=importlib.util.spec_from_file_location('guard',sys.argv[1]);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)\np,j=m.start(sys._base_executable,sys.argv[2],[sys.argv[3]],sys.argv[4],sys.argv[4])\nd=time.monotonic()+8\nwhile not pathlib.Path(sys.argv[3]).exists() and time.monotonic()<d:time.sleep(.05)\nif not pathlib.Path(sys.argv[3]).exists():sys.exit(3)\nos._exit(0)\n")
  result=subprocess.run([sys._base_executable,str(parent),str(guard),str(target),str(ready),str(self.root)],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,timeout=20)
  self.assertEqual(result.returncode,0,result.stderr.decode(errors='replace'));self.assertTrue(ready.exists())
  kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.OpenProcess.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];kernel.OpenProcess.restype=ctypes.c_void_p
  kernel.WaitForSingleObject.argtypes=[ctypes.c_void_p,ctypes.c_uint32];kernel.WaitForSingleObject.restype=ctypes.c_uint32;kernel.CloseHandle.argtypes=[ctypes.c_void_p]
  for pid in map(int,ready.read_text().split()):
   handle=kernel.OpenProcess(0x00100000,False,pid)
   if handle:
    try:self.assertEqual(kernel.WaitForSingleObject(handle,5000),0)
    finally:kernel.CloseHandle(handle)

if __name__=='__main__':unittest.main()
