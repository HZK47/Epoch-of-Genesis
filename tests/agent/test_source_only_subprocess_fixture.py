"""Exercise real coordinator/worker protocol with fixture-only adapters.

This does not test the real provider adapters or rights engine. Those are
covered separately by the real-module guard suite; every write here is under
one temporary directory inside the project.
"""
import hashlib,json,os,pathlib,shutil,subprocess,sys,tempfile,unittest

PROJECT=pathlib.Path(os.environ.get('EOG_TEST_ROOT',str(pathlib.Path(__file__).resolve().parents[2])))
STAGED=pathlib.Path(os.environ.get('EOG_TEST_SOURCE_ONLY_MERGER',str(PROJECT/'tools/agent/modrinth_source_only_merge.py')))
SHA=lambda raw:hashlib.sha256(raw).hexdigest()

SUPPORT=r'''
import contextlib,hashlib,json,os,pathlib,subprocess,sys,types
R=pathlib.Path(os.environ['EOG_FIXTURE_ROOT']);D=R/'docs/research';C=R/'.cache/agent';rid='manifest:000001';pid='AbCd1234';vid='Vrsn1234'
def h(b):return hashlib.sha256(b).hexdigest()
def read(path,limit=16777216):
 p=pathlib.Path(path);data=p.read_bytes()
 if len(data)>limit:raise ValueError('too_large')
 return data
def parse(b):return json.loads(b)
def atomic(path,value):
 path=pathlib.Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(value),encoding='utf8')
def mod(name):
 m=types.ModuleType(name);sys.modules[name]=m;return m
@contextlib.contextmanager
def hold(*args,**kw):yield
def safe(p):
 if not pathlib.Path(p).resolve().is_relative_to(R.resolve()):raise ValueError('outside_fixture')
producer=mod('modrinth_capture_queue');producer.read_json=lambda p,limit=16777216:parse(read(p,limit));producer.validate_queue=lambda q:None
watch=mod('modrinth_candidate_queue');watch.STATE=C/'modrinth-candidate-queue';watch.CAPTURE_STATE=C/'modrinth-source-queue'
watch.queue_binding=lambda q:{'queue_sha256':h(read(watch.CAPTURE_STATE/'queue.json')),'queue_mtime_ns':(watch.CAPTURE_STATE/'queue.json').stat().st_mtime_ns}
watch.result_path=lambda item:watch.STATE/'results'/item['record_id'].replace(':','-').__add__('.json')
watch.valid_output=lambda result,item:result.get('status')=='candidate_only'
watch.work_state=lambda row:row['guarded_work']['builds'][-1]['outcome']['status']
class RightsHoldError(ValueError):pass
capture=types.SimpleNamespace(parse=parse,identity=lambda a,b:{'policy':'d'*64},artifact_rights=types.SimpleNamespace(RightsHoldError=RightsHoldError))
builder=mod('modrinth_source_candidates');builder.capture=capture;builder.read=read;builder.MAX_OUTPUT=1048576;builder.MAX_RESEARCH=1048576;builder.RESEARCH=D/'research-findings.jsonl';builder.guarded_candidate=hold
builder.source_list_hashes=lambda:{'manifest':'f'*64}
builder.build=lambda *args,**kw:(read(R/'candidate.jsonl'),h(read(builder.RESEARCH)))
builder.current_row=lambda a:({'status':'pending'},h(read(builder.RESEARCH)),None)
index=mod('mod_index');index.research_write_lock=hold
def merge(batch,expected):
 assert h(read(builder.RESEARCH))==expected
 builder.RESEARCH.write_bytes(read(batch));print(json.dumps({'changed':1}));return 0
index._merge_research_locked=merge
imp=mod('nemotron_import')
def immutable(p,b):
 p=pathlib.Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 if p.exists() and p.read_bytes()!=b:raise ValueError('collision')
 if not p.exists():p.write_bytes(b)
imp.write_immutable=immutable
jar=mod('nemotron_import_coordinator');jar.PROGRESS=C/'nemotron-import/progress.json';jar.COORD=C/'nemotron-import';jar.SCHEDULER_LOCK=C/'nemotron-research/worker.lock'
jar.require_project_path=safe;jar.atomic=atomic;jar.utc=lambda:'2026-12-15T00:00:00Z';jar.scheduler_active=lambda:False;jar.coordinator_lock=hold;jar.check_index=lambda:None;jar.overlay_sha=lambda:h(read(builder.RESEARCH))
class OperationError(RuntimeError):
 def __init__(self,op):self.operation=op;super().__init__(op)
jar.OperationError=OperationError
def bounded(args,seconds,unused):
 result=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=seconds,env=os.environ.copy())
 if result.returncode:raise OperationError('worker')
 return json.loads(result.stdout)
jar.bounded=bounded
def operation(name,fn,*args):return fn(*args)
jar.operation=operation
def refresh(post):
 if os.environ.get('EOG_FIXTURE_INTERRUPT')=='1':raise OperationError('index_rebuild')
jar.refresh_index=refresh
nv=mod('nvidia_mcp');nv.file_lock=hold
phase=mod('github_readme_phase');phase.nvidia_orphan_exists=lambda:False
terminal=mod('nemotron_terminal_receipt');terminal.safe=lambda root,p:safe(p)
rights=mod('nemotron_rights_prefilter')
class Guard:
 def add(self,p):safe(p);assert pathlib.Path(p).exists()
 def close(self):pass
rights._WindowsGuard=Guard
rights.metadata=lambda root:{'files':{'capture_state_directory':str(C/'unused')},'receipt_files':[],'capture_files':[],'binding':'x','content_sha256':'x','artifact_names_sha256':'x','capture_state_versions':{},'statuses':{rid:'allowed'},'held_keys':[],'project_candidates':{rid:['modrinth:abcd1234']}}
rights.check_unchanged=lambda *a,**k:None
@contextlib.contextmanager
def guarded(*a,**k):yield rights.metadata(R)
rights.guarded_metadata=guarded
state=mod('nemotron_rights_state_gate');state.hold=hold
'''

class ProtocolTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(dir=PROJECT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=pathlib.Path(self.tmp.name)
  self.script=self.root/'.tmp/source-only-merge-stage/source_only_merge.py';self.script.parent.mkdir(parents=True);shutil.copyfile(STAGED,self.script)
  (self.root/'sitecustomize.py').write_text(SUPPORT,encoding='utf8')
  for p in ('tools/agent','docs/research','docs/research/inspections','.cache/agent/nemotron-research','.cache/agent/modrinth-source-queue','.cache/agent/modrinth-candidate-queue/results'):(self.root/p).mkdir(parents=True,exist_ok=True)
  for p in ('docs/research/artifact-rights-hold.json','docs/research/artifact-catalog.jsonl','docs/research/artifact-acquisition-backlog.jsonl','.cache/agent/nemotron-research/enrich-queue.json'):(self.root/p).write_text('{}')
  self.research=self.root/'docs/research/research-findings.jsonl';self.research.write_text('{"record_id":"manifest:000001","status":"pending"}\n')
  payload=(json.dumps({'record_id':'manifest:000001','status':'in_progress','attempts':[{'outcome':'success'}],'findings':[{'field':'literal'}]},separators=(',',':'))+'\n').encode();(self.root/'candidate.jsonl').write_bytes(payload)
  baseline=SHA(self.research.read_bytes());candidate_sha=SHA(payload)
  manifest={'schema':'eog-modrinth-source-candidate/v1','record_id':'manifest:000001','project_id':'AbCd1234','version_id':'Vrsn1234','candidate_sha256':candidate_sha,'research_baseline_sha256':baseline,'rights_policy_sha256':'d'*64,'source_list_sha256':{'manifest':'f'*64}}
  man=(self.root/'manifest.json');man.write_text(json.dumps(manifest));man_sha=SHA(man.read_bytes())
  item={'record_id':'manifest:000001','name':'Sample','research_list':'manifest','source_link':'https://modrinth.com/mod/sample','project_id':'AbCd1234','version_id':'Vrsn1234','scope':'candidate','deferred_reason':None}
  result={'status':'candidate_only','candidate':'candidate.jsonl','candidate_sha256':candidate_sha,'manifest':'manifest.json','manifest_sha256':man_sha,'research_baseline_sha256':baseline}
  source=self.root/'.cache/agent/modrinth-source-queue';watch=self.root/'.cache/agent/modrinth-candidate-queue'
  queue=source/'queue.json';queue.write_text(json.dumps({'schema':'eog-modrinth-source-queue/v1','items':[item]}));now=queue.stat().st_mtime_ns
  (source/'progress.json').write_text(json.dumps({'status':'queue_exhausted'}));os.utime(source/'progress.json',ns=(now+1000000000,now+1000000000))
  (watch/'binding.json').write_text(json.dumps({'queue_sha256':SHA(queue.read_bytes()),'queue_mtime_ns':now}))
  (watch/'progress.json').write_text(json.dumps({'status':'capture_exited_final_scan_complete'}));os.utime(watch/'progress.json',ns=(now+2000000000,now+2000000000))
  (watch/'results/manifest-000001.json').write_text(json.dumps({'item':item,'guarded_work':{'builds':[{'status':'done','outcome':result}]}}))
  self.env=os.environ.copy();self.env.update(EOG_FIXTURE_ROOT=str(self.root),PYTHONPATH=str(self.root),PYTHONDONTWRITEBYTECODE='1')
  self.progress=self.root/'.cache/agent/modrinth-source-only-merge/progress.json'
 def run_coordinator(self,interrupt=False):
  env=self.env.copy();env['EOG_FIXTURE_INTERRUPT']='1' if interrupt else '0'
  return subprocess.run([sys.executable,str(self.script),'--work'],env=env,cwd=self.root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=45)
 def test_parent_worker_protocol_writes_only_fixture_source_facts(self):
  r=self.run_coordinator();self.assertEqual(r.returncode,0,r.stderr.decode(errors='replace'))
  p=json.loads(self.progress.read_text());self.assertEqual(p['state'],'finished');self.assertFalse(p['pending_transaction']);self.assertEqual(p['scope'],'source_candidates_only_jar_research_not_assessed')
  self.assertEqual(self.research.read_bytes(),(self.root/'candidate.jsonl').read_bytes())
  sidecars=list((self.root/'docs/research/inspections').glob('*--provenance-*.json'));self.assertEqual(len(sidecars),1)
  side=json.loads(sidecars[0].read_text());self.assertIn('no JAR research completion',side['scope'])
 def test_interrupted_post_merge_remains_pending_and_blocks_restart(self):
  r=self.run_coordinator(True);self.assertNotEqual(r.returncode,0)
  self.assertTrue(json.loads(self.progress.read_text())['pending_transaction'])
  previous=self.research.read_bytes();r=self.run_coordinator(False)
  self.assertNotEqual(r.returncode,0);self.assertTrue(json.loads(self.progress.read_text())['pending_transaction']);self.assertEqual(self.research.read_bytes(),previous)

if __name__=='__main__':unittest.main()
