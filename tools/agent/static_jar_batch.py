"""Finite, rights-aware, candidate-only static audit pass; no index merge.

Catalog and receipt identity is revalidated before every read. No model, JAR
execution, extraction, mod selection or runtime compatibility claim occurs.
"""
from __future__ import annotations
import argparse,contextlib,ctypes,hashlib,json,os,re,subprocess,sys,tempfile,threading,time
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights,modrinth_capture_queue as common,nemotron_import as importer
import nemotron_import_coordinator as jar,nemotron_rights_prefilter as rights
import nemotron_rights_state_gate as state,nvidia_mcp,run_bounded

STATE=ROOT/'.cache/agent/static-jar-evidence-pass';QUEUE=STATE/'queue.json';STOP=STATE/'stop.requested';PROGRESS=STATE/'progress.json'
CIRCUIT=STATE/'circuit.json'
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl';RESEARCH=ROOT/'docs/research/research-findings.jsonl';ARTIFACTS=ROOT/'.cache/mod-research/artifacts'
AUDITOR=ROOT/'tools/agent/snapshot_jar_audit.py';JOBS=ROOT/'.cache/agent/nvidia-source-bound/jobs'
MAX_INPUT=64*1024*1024;MAX_REPORT=64*1024*1024;TIMEOUT=120;MAX_ATTEMPTS=2;DEFAULT_BATCH=16;MAX_BATCH=64;CLASS_LIMIT=4096
RID=re.compile(r'^(manifest|reserve|excluded):[0-9]{6}$');SHA=re.compile(r'^[a-f0-9]{64}$')
FIELDS=('record_id','name','sha256','source_url','size_bytes','path')

def digest(b):return hashlib.sha256(b).hexdigest()
def safe(p):jar.require_project_path(p);return p
def raw(p,limit=MAX_INPUT):return importer.bounded_read(safe(p),limit)
def parse(b):return importer.strict_json(b)
def atomic(p,v):common.atomic(safe(p),v)
def read_rows(path):
 data=raw(path)
 return [parse(line) for line in data.splitlines() if line.strip()]
def item_key(item):return item['record_id'].replace(':','-')+'--'+item['sha256']
def safe_url(value):
 if not isinstance(value,str):return False
 try:p=urlsplit(value);return p.scheme=='https' and bool(p.hostname) and not (p.username or p.password or p.query or p.fragment) and p.port in (None,443)
 except ValueError:return False
def valid_item(item):
 if not isinstance(item,dict) or set(item)!=set(FIELDS):return False
 rid=item['record_id'];sha=item['sha256'];name=item['name'];size=item['size_bytes']
 if not isinstance(rid,str) or not RID.fullmatch(rid) or not isinstance(sha,str) or not SHA.fullmatch(sha):return False
 if not isinstance(name,str) or not 0<len(name)<=512 or type(size) is not int or not 0<=size<=512*1024*1024 or not safe_url(item['source_url']):return False
 return item['path']=='.cache/mod-research/artifacts/'+rid.replace(':','-')+'--'+sha+'.jar'

def prepare_rows(rows):
 items=[];deferred=[];seen={}
 for row in rows:
  if not isinstance(row,dict):deferred.append({'reason':'invalid_catalog_row'});continue
  item={k:row.get(k) for k in FIELDS};rid=item.get('record_id');sha=item.get('sha256')
  if not valid_item(item):
   deferred.append({'record_id':rid if isinstance(rid,str) and RID.fullmatch(rid) else None,'reason':'unsupported_catalog_entry'});continue
  key=item_key(item)
  if key in seen:
   seen[key].append(item);continue
  seen[key]=[item]
 for key,group in sorted(seen.items(),key=lambda pair:({'manifest':0,'reserve':1,'excluded':2}[pair[1][0]['record_id'].split(':')[0]],pair[0])):
  if len(group)!=1:deferred.append({'record_id':group[0]['record_id'],'reason':'ambiguous_catalog_candidate'});continue
  items.append(group[0])
 return {'schema':'eog-static-evidence-queue/v1','items':items,'predeferred':deferred}

class PhaseBusy(Exception):pass

@contextlib.contextmanager
def phase_locks():
 # Same order as the source and README phases. Only one audit holds them at a
 # time; no completion receipt or JAR-scheduler terminal state is required.
 source=ROOT/'.cache/agent/modrinth-source-queue';watch=ROOT/'.cache/agent/modrinth-candidate-queue'
 with contextlib.ExitStack() as stack:
  try:
   for p in (source/'supervisor.lock',watch/'worker.lock',source/'worker.lock'):
    safe(p);p.parent.mkdir(parents=True,exist_ok=True);stack.enter_context(nvidia_mcp.file_lock(p,wait=0))
   try:stack.enter_context(jar.coordinator_lock())
   except RuntimeError as exc:
    if str(exc)=='coordinator_already_running':raise PhaseBusy() from exc
    raise
   for p in (jar.SCHEDULER_LOCK,JOBS/'global-scheduler.lock'):
    safe(p);p.parent.mkdir(parents=True,exist_ok=True);stack.enter_context(nvidia_mcp.file_lock(p,wait=0))
  except TimeoutError as exc:raise PhaseBusy() from exc
  import nvidia_source_bound_scheduler as scheduler
  if Path(scheduler.STATE).resolve()!=JOBS.resolve():raise RuntimeError('scheduler_state_mismatch')
  if getattr(scheduler,'STATIC_AUDIT_LEASE_CHECK',None)!='eog-static-audit-child/v1':raise RuntimeError('static_orphan_guard_missing')
  if scheduler.global_orphan_exists():raise PhaseBusy()
  yield

def evidence_binding(item):
 """Call under current rights guard; no JAR bytes are read here."""
 if not valid_item(item):raise ValueError('invalid_candidate')
 rid=item['record_id'];sha=item['sha256'];path=safe(ROOT/item['path']);receipt_path=path.with_suffix('.json')
 artifact_rights.assert_allowed({'record_id':rid,'sha256':sha},artifact_rights.load_current_policy())
 artifact_rights.assert_named_path_allowed(path,artifact_rights.load_current_policy())
 catalog=[r for r in read_rows(CATALOG) if isinstance(r,dict) and r.get('record_id')==rid and r.get('sha256')==sha]
 if len(catalog)!=1 or any(catalog[0].get(k)!=item[k] for k in FIELDS):raise ValueError('catalog_identity_changed')
 rows=[r for r in read_rows(RESEARCH) if isinstance(r,dict) and r.get('record_id')==rid]
 if len(rows)!=1 or rows[0].get('name')!=item['name']:raise ValueError('record_identity_changed')
 if not any(isinstance(f,dict) and f.get('source_url')==item['source_url'] and sha in str(f.get('summary','')) for f in rows[0].get('findings',[])):
  raise ValueError('source_linked_finding_missing')
 receipt_raw=raw(receipt_path,128*1024);receipt=parse(receipt_raw)
 if not isinstance(receipt,dict) or any(receipt.get(k)!=item[k] for k in FIELDS):raise ValueError('receipt_identity_mismatch')
 if not path.is_file() or path.stat().st_size!=item['size_bytes']:raise ValueError('artifact_missing_or_size_changed')
 if item['size_bytes']>128*1024*1024:raise ValueError('snapshot_size_unsupported')
 return digest(receipt_raw)

@contextlib.contextmanager
def guarded(item):
 with state.hold(wait=30),rights.guarded_metadata(root=ROOT) as gate:
  status=gate['statuses'].get(item['record_id'])
  if status!='allowed':raise ValueError('rights_held' if status=='held' else 'rights_identity_unverified')
  policy=artifact_rights.load_current_policy()
  artifact_rights.assert_allowed({'record_id':item['record_id'],'sha256':item['sha256']},policy)
  artifact_rights.assert_named_path_allowed(ROOT/item['path'],policy)
  rights.check_unchanged(root=ROOT,snapshot=gate,rid=item['record_id'])
  yield
  rights.check_unchanged(root=ROOT,snapshot=gate,rid=item['record_id'])

class KillOnCloseJob:
 """A child may read a JAR only after joining this Windows job."""
 def __init__(self):
  if os.name!='nt':raise RuntimeError('kill_on_close_unavailable')
  from ctypes import wintypes as w
  class Basic(ctypes.Structure):
   _fields_=[('PerProcessUserTimeLimit',ctypes.c_longlong),('PerJobUserTimeLimit',ctypes.c_longlong),('LimitFlags',w.DWORD),('MinimumWorkingSetSize',ctypes.c_size_t),('MaximumWorkingSetSize',ctypes.c_size_t),('ActiveProcessLimit',w.DWORD),('Affinity',ctypes.c_size_t),('PriorityClass',w.DWORD),('SchedulingClass',w.DWORD)]
  class IO(ctypes.Structure):_fields_=[(n,ctypes.c_ulonglong) for n in ('ReadOperationCount','WriteOperationCount','OtherOperationCount','ReadTransferCount','WriteTransferCount','OtherTransferCount')]
  class Extended(ctypes.Structure):_fields_=[('BasicLimitInformation',Basic),('IoInfo',IO),('ProcessMemoryLimit',ctypes.c_size_t),('JobMemoryLimit',ctypes.c_size_t),('PeakProcessMemoryUsed',ctypes.c_size_t),('PeakJobMemoryUsed',ctypes.c_size_t)]
  self.k=ctypes.WinDLL('kernel32',use_last_error=True)
  self.k.CreateJobObjectW.argtypes=[ctypes.c_void_p,w.LPCWSTR];self.k.CreateJobObjectW.restype=w.HANDLE
  self.k.SetInformationJobObject.argtypes=[w.HANDLE,ctypes.c_int,ctypes.c_void_p,w.DWORD];self.k.SetInformationJobObject.restype=w.BOOL
  self.k.AssignProcessToJobObject.argtypes=[w.HANDLE,w.HANDLE];self.k.AssignProcessToJobObject.restype=w.BOOL
  self.k.CloseHandle.argtypes=[w.HANDLE];self.k.CloseHandle.restype=w.BOOL
  self.handle=self.k.CreateJobObjectW(None,None)
  if not self.handle:raise OSError(ctypes.get_last_error(),'job_create_failed')
  # A direct-child lease can prove the whole audit Job is empty only if the
  # authorized snapshot process cannot create descendants at all.
  info=Extended();info.BasicLimitInformation.LimitFlags=0x2000|0x8;info.BasicLimitInformation.ActiveProcessLimit=1
  if not self.k.SetInformationJobObject(self.handle,9,ctypes.byref(info),ctypes.sizeof(info)):
   self.close();raise OSError(ctypes.get_last_error(),'job_configuration_failed')
 def assign(self,proc):
  if not self.k.AssignProcessToJobObject(self.handle,int(proc._handle)):raise OSError(ctypes.get_last_error(),'job_assignment_failed')
 def close(self):
  if self.handle:self.k.CloseHandle(self.handle);self.handle=None

class AuditInfrastructureError(RuntimeError):pass

def start_audit_process(args):
 # A direct base interpreter waits for one byte on a private pipe before it can
 # run the auditor. Parent death before assignment closes the pipe; parent death
 # after assignment closes the job and Windows kills its entire process tree.
 helper="import sys,runpy; token=sys.stdin.buffer.read(1); token==b'X' or sys.exit(125); sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0],run_name='__main__')"
 job=KillOnCloseJob();proc=None
 try:
  base=str(safe(Path(getattr(sys,'_base_executable',None) or sys.executable)))
  env=os.environ.copy()
  for name in ('PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','PYTHONPYCACHEPREFIX'):env.pop(name,None)
  temp=str(safe(ROOT/'.tmp'));env.update(TEMP=temp,TMP=temp,TMPDIR=temp,PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
  proc=subprocess.Popen([base,'-I','-S','-u','-c',helper,*args],cwd=ROOT,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  job.assign(proc)
  import nvidia_source_bound_scheduler as scheduler
  lease=safe(STATE/'active-child.json')
  if lease.exists():
   old=parse(raw(lease,4096))
   if (not isinstance(old,dict) or set(old)!={'schema','pid','process_created'} or old.get('schema')!='eog-static-audit-child/v1' or
       not scheduler.original_process_dead(old.get('pid'),old.get('process_created'))):raise RuntimeError('prior_static_child_unverified')
  pid,created=scheduler.process_identity(proc)
  if type(pid) is not int or pid<=0 or type(created) is not int or created<=0:raise RuntimeError('static_child_identity_unavailable')
  atomic(lease,{'schema':'eog-static-audit-child/v1','pid':pid,'process_created':created})
  proc.stdin.write(b'X');proc.stdin.close()
  return proc,job
 except BaseException:
  if proc is not None:
   try:proc.stdin.close()
   except (OSError,ValueError):pass
   try:proc.wait(timeout=5)
   except subprocess.TimeoutExpired:run_bounded.stop_tree(proc)
  job.close();raise

def audit_child(item):
 args=[str(safe(AUDITOR)),str(safe(ROOT/item['path'])),'--record-id',item['record_id'],'--sha256',item['sha256'],'--source-url',item['source_url'],'--max-classes',str(CLASS_LIMIT)]
 try:proc,job=start_audit_process(args)
 except (OSError,RuntimeError,ValueError,TimeoutError) as exc:raise AuditInfrastructureError('audit_startup_failed') from exc
 data=bytearray();overflow=threading.Event();error=threading.Event()
 def collect():
  try:
   while True:
    block=proc.stdout.read(65536)
    if not block:break
    if len(data)+len(block)>MAX_REPORT:overflow.set();break
    data.extend(block)
  except (OSError,ValueError):error.set()
  finally:proc.stdout.close()
 thread=threading.Thread(target=collect,daemon=True);thread.start();deadline=time.monotonic()+TIMEOUT
 try:
  while proc.poll() is None and not overflow.is_set() and not error.is_set() and time.monotonic()<deadline:time.sleep(.1)
  if proc.poll() is None:run_bounded.stop_tree(proc);raise AuditInfrastructureError('audit_timeout_or_output_limit')
  thread.join(timeout=5)
  if thread.is_alive() or overflow.is_set() or error.is_set() or proc.returncode:raise AuditInfrastructureError('audit_child_failed')
  return bytes(data)
 finally:
  try:
   if proc.poll() is None:run_bounded.stop_tree(proc)
   thread.join(timeout=5)
  finally:job.close()

def startup_probe():
 """Verify local runtime, auditor source and a real job/lease before claims."""
 source=raw(safe(AUDITOR),1024*1024)
 compile(source,str(AUDITOR),'exec')
 safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
 fd,name=tempfile.mkstemp(prefix='.startup-probe-',suffix='.py',dir=STATE);probe=Path(name)
 try:
  with os.fdopen(fd,'w',encoding='ascii') as output:output.write("import sys;sys.stdout.buffer.write(b'eog_static_probe_ok\\n')\n")
  proc,job=start_audit_process([str(probe)])
  try:
   try:code=proc.wait(timeout=10)
   except subprocess.TimeoutExpired:run_bounded.stop_tree(proc);raise RuntimeError('startup_probe_timeout')
   out=proc.stdout.read(128);proc.stdout.close()
   if code or out!=b'eog_static_probe_ok\n':raise RuntimeError('startup_probe_failed')
  finally:job.close()
 finally:probe.unlink(missing_ok=True)

def circuit_count():
 if not CIRCUIT.exists():return 0
 value=parse(raw(CIRCUIT,4096))
 if not isinstance(value,dict) or type(value.get('consecutive_systemic_errors')) is not int or not 0<=value['consecutive_systemic_errors']<=2:raise ValueError('invalid_circuit')
 return value['consecutive_systemic_errors']

def set_circuit(count):atomic(CIRCUIT,{'consecutive_systemic_errors':count})

def inspect_one(item,invoke=audit_child):
 with guarded(item):before=evidence_binding(item)
 raw_report=invoke(item);report=parse(raw_report);artifact=report.get('artifact',{}) if isinstance(report,dict) else {}
 if (not isinstance(report,dict) or report.get('schema')!='eog-static-jar-audit/v1' or report.get('errors')!=[] or
  artifact.get('record_id_supplied')!=item['record_id'] or artifact.get('sha256')!=item['sha256'] or
  artifact.get('source_url_supplied')!=item['source_url'] or artifact.get('size_bytes')!=item['size_bytes'] or artifact.get('path')!=item['path']):raise ValueError('audit_identity_or_errors')
 # Suppress free text and unsupported structural shapes before any result can
 # become a candidate for a later, separately reviewed canonical import.
 projection=importer.literal_metadata(report);report_sha=digest(raw_report)
 with guarded(item):
  if evidence_binding(item)!=before:raise ValueError('receipt_changed_during_audit')
  target=safe(STATE/'reports'/(item_key(item)+'--'+report_sha+'.json'))
  importer.write_immutable(target,raw_report)
 return {'status':'audited_static_candidate','report':target.relative_to(ROOT).as_posix(),'report_sha256':report_sha,
         'receipt_sha256':before,'projection':projection,'scope':'Source-linked local candidate only; identity, release selection, nested archives, runtime and compatibility remain unverified.'}

def defer(item,reason):
 if not isinstance(reason,str) or not re.fullmatch(r'[a-z0-9_]{1,64}',reason):reason='audit_or_evidence_unavailable'
 atomic(STATE/'deferrals'/(item_key(item)+'.json'),{'record_id':item['record_id'],'sha256':item['sha256'],'reason':reason,
  'scope':'static_candidate_deferred_no_mod_failure_or_compatibility_claim'})

def revalidate_cached(item,outcome,invoke=None):
 if invoke is None:invoke=audit_child
 report_sha=outcome.get('report_sha256');receipt_sha=outcome.get('receipt_sha256')
 if not isinstance(report_sha,str) or not SHA.fullmatch(report_sha) or not isinstance(receipt_sha,str) or not SHA.fullmatch(receipt_sha):raise ValueError('cached_result_invalid')
 path=safe(STATE/'reports'/(item_key(item)+'--'+report_sha+'.json'))
 if outcome.get('report')!=path.relative_to(ROOT).as_posix():raise ValueError('cached_result_invalid')
 with guarded(item):
  if evidence_binding(item)!=receipt_sha:raise ValueError('receipt_changed_during_audit')
  content=raw(path,MAX_REPORT)
  if digest(content)!=report_sha:raise ValueError('cached_report_changed')
  report=parse(content);artifact=report.get('artifact',{}) if isinstance(report,dict) else {}
  if (not isinstance(report,dict) or report.get('schema')!='eog-static-jar-audit/v1' or report.get('errors')!=[] or
      artifact.get('record_id_supplied')!=item['record_id'] or artifact.get('sha256')!=item['sha256'] or
      artifact.get('source_url_supplied')!=item['source_url'] or artifact.get('size_bytes')!=item['size_bytes'] or artifact.get('path')!=item['path']):raise ValueError('audit_identity_or_errors')
  if importer.literal_metadata(report)!=outcome.get('projection'):raise ValueError('cached_projection_changed')
 # A same-size replacement is not a current audited artifact. Re-run the
 # immutable snapshot auditor after releasing the first non-reentrant guard.
 if digest(invoke(item))!=report_sha:raise ValueError('cached_artifact_or_report_changed')
 with guarded(item):
  if evidence_binding(item)!=receipt_sha or digest(raw(path,MAX_REPORT))!=report_sha:raise ValueError('cached_evidence_changed')

def work(queue,invoke=inspect_one,retry_deferred=False,probe=None):
 if probe is None:probe=startup_probe
 if not isinstance(queue,dict) or queue.get('schema')!='eog-static-evidence-queue/v1' or not isinstance(queue.get('items'),list) or any(not valid_item(i) for i in queue['items']):raise ValueError('invalid_queue')
 qhash=digest(raw(QUEUE));counts={'total':len(queue['items']),'audited':0,'deferred':0,'interrupted':0};initialized=False
 if circuit_count()>=2:atomic(PROGRESS,{'state':'systemic_circuit_open','counts':counts,'queue_sha256':qhash});return 'systemic_circuit_open'
 for item in queue['items']:
  if STOP.exists():atomic(PROGRESS,{'state':'stopped','counts':counts,'queue_sha256':qhash});return 'stopped'
  if digest(raw(QUEUE))!=qhash:raise ValueError('queue_changed')
  key=item_key(item);result_path=safe(STATE/'results'/(key+'.json'))
  while True:
   if STOP.exists():atomic(PROGRESS,{'state':'stopped','counts':counts,'queue_sha256':qhash});return 'stopped'
   try:
    with phase_locks():
     if STOP.exists():atomic(PROGRESS,{'state':'stopped','counts':counts,'queue_sha256':qhash});return 'stopped'
     if not initialized:probe();initialized=True
     claim_started=False;invalid_result=False
     try:
      # Keep the rights gate and Windows read guards continuously held between
      # the previous-state read and durable claim. This avoids rebuilding the
      # same rights snapshot twice without widening trust across an unlock.
      with guarded(item):
       previous=parse(raw(result_path,65536)) if result_path.exists() else {'item':item,'attempts':[]}
       if (not isinstance(previous,dict) or previous.get('item')!=item or not isinstance(previous.get('attempts'),list) or len(previous['attempts'])>MAX_ATTEMPTS or
           any(not isinstance(a,dict) or a.get('status') not in ('started','deferred','audited_static_candidate') for a in previous['attempts'])):
        invalid_result=True;raise ValueError('result_identity_changed')
       attempts=previous['attempts']
       eligible=(not attempts or attempts[-1].get('status')!='audited_static_candidate') and (not attempts or attempts[-1].get('status')!='deferred' or retry_deferred) and len(attempts)<MAX_ATTEMPTS
       if eligible:
        attempts.append({'status':'started'});claim_started=True;atomic(result_path,previous)
     except (OSError,ValueError,TimeoutError,KeyError,TypeError) as exc:
      if claim_started or invalid_result:raise
      reason=str(exc) if isinstance(exc,ValueError) and str(exc) in ('rights_held','rights_identity_unverified') else 'rights_or_result_unavailable'
      defer(item,reason);counts['deferred']+=1;break
     if attempts and attempts[-1].get('status')=='audited_static_candidate':
      try:revalidate_cached(item,attempts[-1]);counts['audited']+=1
      except (OSError,ValueError,TimeoutError,KeyError,TypeError):defer(item,'cached_evidence_unavailable');counts['deferred']+=1
      break
     if not claim_started and attempts and attempts[-1].get('status')=='deferred' and not retry_deferred:defer(item,'previously_deferred');counts['deferred']+=1;break
     if not claim_started and len(attempts)>=MAX_ATTEMPTS:defer(item,'attempt_budget_exhausted');counts['interrupted']+=1;break
     infrastructure=False
     try:outcome=invoke(item)
     except AuditInfrastructureError:
      infrastructure=True;outcome={'status':'deferred','reason':'audit_infrastructure_unavailable'}
     except (OSError,ValueError,TimeoutError,KeyError,TypeError) as exc:
      reason=str(exc) if isinstance(exc,ValueError) and re.fullmatch(r'[a-z0-9_]{1,64}',str(exc)) else 'audit_or_evidence_unavailable'
      outcome={'status':'deferred','reason':reason}
     attempts[-1]=outcome
     try:
      with guarded(item):
       if outcome.get('status')=='audited_static_candidate' and evidence_binding(item)!=outcome.get('receipt_sha256'):raise ValueError('receipt_changed_before_publication')
       atomic(result_path,previous)
     except (OSError,ValueError,TimeoutError,KeyError,TypeError):defer(item,'result_publication_unavailable');counts['deferred']+=1;break
     if outcome['status']!='audited_static_candidate':defer(item,outcome.get('reason','audit_or_evidence_unavailable'))
     counts['audited' if outcome['status']=='audited_static_candidate' else 'deferred']+=1
     n=min(2,circuit_count()+1) if infrastructure else 0;set_circuit(n)
     if n>=2:atomic(PROGRESS,{'state':'systemic_circuit_open','counts':dict(counts),'queue_sha256':qhash});return 'systemic_circuit_open'
     break
   except PhaseBusy:
    atomic(PROGRESS,{'state':'waiting_for_phase_locks','counts':dict(counts),'queue_sha256':qhash})
    time.sleep(1)
  atomic(PROGRESS,{'state':'running','last_record_id':item['record_id'],'counts':dict(counts),'queue_sha256':qhash})
 atomic(PROGRESS,{'state':'queue_exhausted','counts':counts,'predeferred':len(queue.get('predeferred',[])),
                  'queue_sha256':qhash,'scope':'static_local_candidates_only_not_full_index_or_compatibility'});return 'queue_exhausted'

def run_batch(queue,batch_size=DEFAULT_BATCH,invoke=inspect_one,probe=None):
 if type(batch_size) is not int or not 1<=batch_size<=MAX_BATCH:raise ValueError('invalid_batch_size')
 raw_queue=raw(QUEUE);qhash=digest(raw_queue)
 if parse(raw_queue)!=queue or queue.get('schema')!='eog-static-evidence-queue/v1' or not isinstance(queue.get('items'),list):raise ValueError('queue_changed')
 if STOP.exists():atomic(PROGRESS,{'state':'stopped','queue_sha256':qhash});return 'stopped'
 checkpoint=STATE/'batch-checkpoint.json'
 value=parse(raw(checkpoint,65536)) if checkpoint.exists() else {'schema':'eog-static-batch/v1','queue_sha256':qhash,'next_index':0,'audited':0,'deferred':0,'interrupted':0}
 if (not isinstance(value,dict) or set(value)!={'schema','queue_sha256','next_index','audited','deferred','interrupted'} or value.get('schema')!='eog-static-batch/v1' or value.get('queue_sha256')!=qhash or
     any(type(value.get(k)) is not int or value[k]<0 for k in ('next_index','audited','deferred','interrupted')) or
     value['next_index']>len(queue['items']) or sum(value[k] for k in ('audited','deferred','interrupted'))!=value['next_index']):raise ValueError('invalid_batch_checkpoint')
 start=value['next_index'];end=min(start+batch_size,len(queue['items']))
 if start==end:
  atomic(PROGRESS,{'state':'queue_exhausted','queue_sha256':qhash,'checkpoint':value,'predeferred':len(queue.get('predeferred',[])),'scope':'historical_static_candidates_not_compatibility'})
  return 'queue_exhausted'
 subset={'schema':'eog-static-evidence-queue/v1','items':queue['items'][start:end],'predeferred':[]}
 result=work(subset,invoke=invoke,probe=probe)
 if result!='queue_exhausted':return result
 progress=parse(raw(PROGRESS,65536));counts=progress.get('counts') if isinstance(progress,dict) else None
 if (digest(raw(QUEUE))!=qhash or not isinstance(counts,dict) or counts.get('total')!=end-start or
     any(type(counts.get(k)) is not int or counts[k]<0 for k in ('audited','deferred','interrupted')) or
     sum(counts[k] for k in ('audited','deferred','interrupted'))!=end-start):raise ValueError('batch_result_invalid')
 for key in ('audited','deferred','interrupted'):value[key]+=counts[key]
 value['next_index']=end;atomic(checkpoint,value)
 status='queue_exhausted' if end==len(queue['items']) else 'batch_complete'
 atomic(PROGRESS,{'state':status,'queue_sha256':qhash,'checkpoint':value,'predeferred':len(queue.get('predeferred',[])),'scope':'historical_static_candidates_not_compatibility'})
 return status

def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
 for flag in ('prepare','work','resume','batch','resume-batch','status','stop','reset-circuit'):g.add_argument('--'+flag,action='store_true')
 p.add_argument('--batch-size',type=int,default=DEFAULT_BATCH)
 a=p.parse_args();safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
 if a.status:print(json.dumps(parse(raw(PROGRESS,65536)) if PROGRESS.exists() else {'state':'not_started'}));return 0
 if a.stop:atomic(STOP,{'requested':True});print('stop_requested');return 0
 try:
  with nvidia_mcp.file_lock(safe(STATE/'worker.lock'),wait=0):
   try:
    if a.prepare:
     if QUEUE.exists():raise ValueError('queue_already_exists')
     queue=prepare_rows(read_rows(CATALOG));atomic(QUEUE,queue);print(json.dumps({'state':'prepared','items':len(queue['items']),'predeferred':len(queue['predeferred'])}));return 0
    if a.reset_circuit:
     with phase_locks():startup_probe();set_circuit(0)
     print('circuit_reset_after_probe');return 0
    if a.resume_batch:STOP.unlink(missing_ok=True)
    if a.batch or a.resume_batch:print(run_batch(parse(raw(QUEUE)),batch_size=a.batch_size));return 0
    if a.resume:STOP.unlink(missing_ok=True)
    print(work(parse(raw(QUEUE)),retry_deferred=a.resume));return 0
   except (OSError,ValueError,RuntimeError,TimeoutError,KeyError,TypeError) as exc:
    atomic(PROGRESS,{'state':'blocked','error_category':type(exc).__name__})
    print(json.dumps({'state':'blocked','category':type(exc).__name__}));return 2
 except (OSError,ValueError,RuntimeError,TimeoutError,KeyError,TypeError) as exc:
  print(json.dumps({'state':'deferred','category':type(exc).__name__}));return 2
if __name__=='__main__':raise SystemExit(main())
