"""Resumable finite watcher for verified static import candidates."""
import argparse,contextlib,hashlib,json,os,re,subprocess,sys,threading,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import nvidia_mcp as bridge
import nvidia_review_process as jobs
import nvidia_source_bound_scheduler as scheduler
import nemotron_import as importer
import nemotron_rights_prefilter as rights
import nemotron_rights_state_gate as state_gate
import static_evidence_lookup as lookup
import static_jar_batch as batch
from nemotron_import_coordinator import require_project_path

STATE=ROOT/'.cache/agent/static-import-queue';RESULTS=ROOT/'.cache/agent/static-jar-evidence-pass/results';RESEARCH=ROOT/'docs/research/research-findings.jsonl'
ADAPTER=ROOT/'tools/agent/static_import_adapter.py';LEDGER=STATE/'ledger.json';PROGRESS=STATE/'progress.json';STOP=STATE/'stop.requested';LEASE=STATE/'active-child.json'
RID=re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$');NAME=re.compile(r'^((?:manifest|reserve|excluded)-[0-9]{6})--[a-f0-9]{64}\.json$')
MAX_RECORDS=64;MAX_LIST=20000;MAX_OUTPUT=1024*1024;CHILD_SECONDS=1200;MAX_ATTEMPTS=2
RUN_TOKEN=None
def safe(p):require_project_path(p);return p
def digest(v):return hashlib.sha256(v).hexdigest()
def atomic(path,obj):
 if path==PROGRESS and RUN_TOKEN is not None:obj={**obj,'run_token':RUN_TOKEN}
 path=safe(path);baseline=batch.raw(path,16*1024*1024) if path.exists() else None
 for attempt in range(3):
  try:batch.atomic(path,obj);return
  except PermissionError as exc:
   if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32,33) or attempt==2:raise
   time.sleep((.1,.25)[attempt])
   current=batch.raw(path,16*1024*1024) if path.exists() else None
   if current!=baseline:raise ValueError('checkpoint_changed_during_retry') from None
def parse(raw):return batch.parse(raw)
def read(path,limit=16*1024*1024):return batch.raw(safe(path),limit)
def baseline_hash():
 path=safe(RESEARCH)
 with path.open('rb',buffering=0) as f:
  before=os.fstat(f.fileno())
  if before.st_size>64*1024*1024:raise ValueError('overlay_too_large')
  sha=hashlib.file_digest(f,'sha256').hexdigest();after=os.fstat(f.fileno())
  stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns)
  if stamp(before)!=stamp(after) or stamp(after)!=stamp(path.stat()):raise ValueError('overlay_changed_during_hash')
 return sha

def candidates():
 safe(RESULTS)
 if not RESULTS.exists():return []
 ids=set();file_count=0
 for path in RESULTS.iterdir():
  file_count+=1
  if file_count>MAX_LIST:raise ValueError('too_many_candidate_files')
  match=NAME.fullmatch(path.name)
  if match:ids.add(match.group(1).replace('-',':',1))
  if len(ids)>MAX_LIST:raise ValueError('too_many_candidates')
 return sorted(ids,key=lambda x:({'manifest':0,'reserve':1,'excluded':2}[x.split(':')[0]],x))
def fingerprint(rid,values):
 if not RID.fullmatch(rid) or not isinstance(values,list) or not 1<=len(values)<=2:raise ValueError('unsupported_candidate_count')
 rows=[]
 for v in values:
  if not isinstance(v,dict) or v.get('record_id')!=rid:raise ValueError('invalid_candidate')
  values3=[v.get('artifact_sha256'),v.get('report_sha256'),v.get('receipt_sha256')]
  if any(not isinstance(x,str) or not re.fullmatch('[a-f0-9]{64}',x) for x in values3):raise ValueError('invalid_candidate_digest')
  source=v.get('artifact_source_url');report=v.get('report_project_path')
  expected='.cache/agent/static-jar-evidence-pass/reports/'+rid.replace(':','-')+'--'+values3[0]+'--'+values3[1]+'.json'
  if not batch.safe_url(source) or report!=expected:raise ValueError('invalid_candidate_source')
  rows.append(values3+[source,report])
 return digest(json.dumps([rid,sorted(rows)],separators=(',',':')).encode('ascii'))
def ledger_read():
 if not LEDGER.exists():return {'schema':'eog-static-import-queue/v1','records':{},'pending':None,'discovery':{}}
 v=parse(read(LEDGER))
 if not isinstance(v,dict) or set(v)!={'schema','records','pending','discovery'} or v['schema']!='eog-static-import-queue/v1' or not isinstance(v['records'],dict) or not isinstance(v['discovery'],dict):raise ValueError('ledger_invalid')
 for k,row in v['records'].items():
  if not re.fullmatch('[a-f0-9]{64}',k) or not isinstance(row,dict) or set(row)!=({'record_id','attempts','state','finding_hash'} if row.get('state') in ('imported','already_present') else ({'record_id','attempts','state','diagnostic'} if 'diagnostic' in row else {'record_id','attempts','state'})) or not RID.fullmatch(str(row['record_id'])) or type(row['attempts']) is not int or not 0<=row['attempts']<=MAX_ATTEMPTS or row['state'] not in ('retryable','deferred','quarantined','imported','already_present','no_new_import') or (row['state'] in ('imported','already_present') and not re.fullmatch('[a-f0-9]{64}',str(row.get('finding_hash')))) or ('diagnostic' in row and (row['state'] not in ('deferred','retryable','quarantined') or safe_child_diagnostic(row['diagnostic'])!=row['diagnostic'])):raise ValueError('ledger_invalid')
 for rid,item in v['discovery'].items():
  if not RID.fullmatch(str(rid)) or not isinstance(item,dict) or set(item)!={'fingerprint','attempts','state','candidate_fingerprint'} or not re.fullmatch('[a-f0-9]{64}',str(item['fingerprint'])) or type(item['attempts']) is not int or not 0<=item['attempts']<=MAX_ATTEMPTS or item['state'] not in ('started','retryable','deferred','not_ready','ready') or (item['candidate_fingerprint'] is not None and not re.fullmatch('[a-f0-9]{64}',str(item['candidate_fingerprint']))):raise ValueError('discovery_ledger_invalid')
 if v['pending'] is not None and (not isinstance(v['pending'],dict) or set(v['pending'])!={'record_id','fingerprint','baseline_sha256'} or not RID.fullmatch(str(v['pending']['record_id'])) or any(not isinstance(v['pending'][k],str) or not re.fullmatch('[a-f0-9]{64}',v['pending'][k]) for k in ('fingerprint','baseline_sha256'))):raise ValueError('pending_invalid')
 if v['pending'] is not None:
  pending=v['pending'];record=v['records'].get(pending['fingerprint'])
  if not isinstance(record,dict) or record.get('record_id')!=pending['record_id'] or record.get('attempts',0)<1:raise ValueError('pending_binding_invalid')
 return v

def rights_snapshot_fingerprint():
 """Hash the trusted rights snapshot, owner inputs and receipt metadata."""
 with state_gate.hold(wait=30),rights.guarded_metadata(root=ROOT) as gate:
  snapshot={key:gate.get(key) for key in ('binding','content_sha256','artifact_names_sha256','capture_names_sha256','capture_state_versions','receipt_files','capture_files')}
  if not isinstance(snapshot['binding'],dict) or not isinstance(snapshot['content_sha256'],dict):raise ValueError('rights_snapshot_invalid')
  owners=[]
  for filename in ('mod_manifest.csv','mods_excluded.csv','mods_reserve.csv'):
   path=safe(ROOT/'docs/spec/csv'/filename)
   with path.open('rb',buffering=0) as f:
    before=os.fstat(f.fileno())
    if before.st_size>16*1024*1024:raise ValueError('owner_list_too_large')
    sha=hashlib.file_digest(f,'sha256').hexdigest();after=os.fstat(f.fileno())
    stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns)
    if stamp(before)!=stamp(after) or stamp(after)!=stamp(path.stat()):raise ValueError('owner_list_changed')
   owners.append((filename,sha))
  artifact_dir=safe(ROOT/'.cache/mod-research/artifacts');receipts=[]
  if artifact_dir.exists():
   with os.scandir(artifact_dir) as entries:
    for entry in entries:
     if not entry.name.endswith(('.json','.jar')):continue
     if len(receipts)>=10000:raise ValueError('too_many_receipts')
     path=safe(Path(entry.path));st=path.stat();receipts.append((entry.name,st.st_size,st.st_mtime_ns,st.st_ino))
  rights.check_unchanged(root=ROOT,snapshot=gate)
 return digest(json.dumps([snapshot,owners,sorted(receipts)],sort_keys=True,separators=(',',':')).encode('utf8'))

def discovery_fingerprint(rid,rights_key):
 """Use metadata only for result candidates; never open held result bytes."""
 paths=[]
 for directory in (RESULTS,ROOT/'.cache/agent/static-jar-evidence-pass/reports'):
  for path in directory.glob(rid.replace(':','-')+'--*.json'):
   paths.append(path)
   if len(paths)>64:raise ValueError('too_many_record_candidates')
 tokens=[]
 for path in sorted(paths):
  safe(path)
  try:st=path.stat();tokens.append((path.relative_to(ROOT).as_posix(),st.st_size,st.st_mtime_ns,st.st_ino))
  except FileNotFoundError:tokens.append((path.relative_to(ROOT).as_posix(),None,None,None))
 return digest(json.dumps([rid,rights_key,tokens],separators=(',',':')).encode('utf8'))

def imported_finding_hash(rid,values):
 """Fingerprint complete matching findings under the existing per-record rights guard."""
 with importer._guard_evidence_read(rid):
  rows=[x for x in batch.read_rows(RESEARCH) if isinstance(x,dict) and x.get('record_id')==rid]
  if len(rows)!=1 or not isinstance(rows[0].get('findings'),list):raise ValueError('imported_finding_unavailable')
  selected=[]
  for candidate in values:
   report=candidate['report_sha256'];source=candidate['artifact_source_url']
   matches=[f for f in rows[0]['findings'] if isinstance(f,dict) and f.get('field')=='validated_static_jar_declarations' and f.get('source_url')==source and isinstance(f.get('summary'),str) and (' SHA-256 '+report+'.') in f['summary']]
   if len(matches)!=1:raise ValueError('imported_finding_unavailable')
   selected.append(matches[0])
  return digest(json.dumps(selected,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode('ascii'))

def prior_child_dead():
 if not LEASE.exists():return True
 v=parse(read(LEASE,4096))
 if not isinstance(v,dict) or set(v)!={'schema','pid','process_created'} or v.get('schema')!='eog-static-import-child/v1':raise ValueError('child_lease_invalid')
 return scheduler.original_process_dead(v['pid'],v['process_created'])

def invoke(rid,baseline):
 """Assign a kill-on-close Job and persist child identity before authorization."""
 if not prior_child_dead():raise RuntimeError('prior_child_live_or_unknown')
 base=safe(Path(getattr(sys,'_base_executable',None) or sys.executable));venv=safe(Path(sys.prefix));target=safe(ADAPTER);temp=safe(ROOT/'.tmp');temp.mkdir(exist_ok=True)
 if not (venv/'pyvenv.cfg').is_file():raise ValueError('project_venv_required')
 helper="import os,runpy,sys; token=sys.stdin.buffer.read(1); token==b'X' or sys.exit(125); venv=sys.argv[1]; target=sys.argv[2]; sys.path.insert(0,os.path.join(venv,'Lib','site-packages')); sys.prefix=venv; sys.argv=sys.argv[2:]; runpy.run_path(target,run_name='__main__')"
 env=os.environ.copy()
 for key in ('PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','PYTHONPYCACHEPREFIX'):env.pop(key,None)
 env.update(TEMP=str(temp),TMP=str(temp),TMPDIR=str(temp),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
 job=jobs.Job();proc=None;thread=None;data=bytearray();overflow=threading.Event()
 try:
  proc=subprocess.Popen([str(base),'-I','-S','-u','-c',helper,str(venv),str(target),rid,'--merge','--expected-sha256',baseline],cwd=ROOT,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  job.assign(proc);pid,created=scheduler.process_identity(proc)
  if type(pid) is not int or pid<=0 or type(created) is not int or created<=0:raise RuntimeError('child_identity_unavailable')
  atomic(LEASE,{'schema':'eog-static-import-child/v1','pid':pid,'process_created':created})
  proc.stdin.write(b'X');proc.stdin.close()
  def collect():
   try:
    while True:
     block=proc.stdout.read(65536)
     if not block:break
     if len(data)+len(block)>MAX_OUTPUT:overflow.set();break
     data.extend(block)
   finally:proc.stdout.close()
  thread=threading.Thread(target=collect,daemon=True);thread.start();deadline=time.monotonic()+CHILD_SECONDS
  while proc.poll() is None and not overflow.is_set() and time.monotonic()<deadline:time.sleep(.1)
  if proc.poll() is None:raise TimeoutError('child_timeout_or_output_limit')
  thread.join(timeout=5)
  if thread.is_alive() or overflow.is_set():raise RuntimeError('child_output_incomplete')
  try:result=parse(bytes(data))
  except (ValueError,TypeError):raise RuntimeError('child_output_invalid')
  if not isinstance(result,dict):raise RuntimeError('child_output_invalid')
  return proc.returncode,result
 finally:
  job.close()
  if proc is not None and proc.poll() is None:
   try:proc.wait(timeout=10)
   except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=10)
  if thread is not None:thread.join(timeout=5)

def safe_child_diagnostic(value):
 """Accept only fixed categories and bounded numeric codes from child output."""
 stages={'unknown','prep_project_inputs','prep_candidate_lookup','prep_source_binding','prep_independent_audit','prep_result_recheck','import_prepare_initial','research_lock','import_baseline_check','import_prepare_locked','import_prepare_compare','inspection_directory_check','merge_result_decode','inspection_batch_write','inspection_manifest_write','merge_unspecified','merge_baseline_read','merge_input_read','merge_overlay_reread','merge_temp_create','merge_temp_write','merge_replace','merge_retry_baseline_read','merge_temp_cleanup'}
 errors={'PermissionError','FileNotFoundError','TimeoutError','UnicodeError','OSError','ValueError','RuntimeError','TypeError','KeyError','OtherException'}
 if not isinstance(value,dict):return None
 stage=value.get('stage');error=value.get('exception_class')
 if not isinstance(stage,str) or stage not in stages or not isinstance(error,str) or error not in errors:return None
 result={'stage':stage,'exception_class':error}
 detail=value.get('detail')
 if isinstance(detail,str) and ((stage=='import_prepare_compare' and detail in ('locked_audit_unavailable','locked_evidence_io','locked_integrity_mismatch','locked_rights_held','locked_other_skips','payload_changed','manifest_changed')) or (stage in {'unknown','prep_project_inputs','prep_candidate_lookup','prep_source_binding','prep_independent_audit','prep_result_recheck'} and detail in ('rights_inputs_open_failed','rights_inputs_changed','rights_unavailable','candidate_count_invalid','research_row_unavailable','audit_timeout_or_limit','audit_failed_or_limit'))):result['detail']=detail
 cause=value.get('audit_cause')
 if stage=='prep_independent_audit' and isinstance(cause,str) and cause in ('output_limit','output_read_error','output_reader_timeout','child_exit_nonzero','deadline_expired'):
  result['audit_cause']=cause
  audit_code=value.get('audit_returncode')
  if cause=='child_exit_nonzero' and type(audit_code) is int and -(2**31)<=audit_code<2**32 and audit_code!=0:result['audit_returncode']=audit_code
 for name in ('errno','winerror'):
  code=value.get(name)
  if type(code) is int and 0<=code<=65535:result[name]=code
 return result

def run_once(max_records=16,resolve=lookup.lookup,launch=invoke,deadline=None):
 if type(max_records) is not int or not 1<=max_records<=MAX_RECORDS:raise ValueError('invalid_limit')
 state=ledger_read()
 if state['pending'] is not None:
  rid=state['pending']['record_id'];progress={'state':'reconciliation_required','record_id':rid}
  if PROGRESS.exists():
   try:
    previous=parse(read(PROGRESS,65536))
    if isinstance(previous,dict) and previous.get('state')=='reconciliation_required' and previous.get('record_id')==rid:
     diagnostic=safe_child_diagnostic(previous.get('diagnostic'))
     if diagnostic is not None:progress['diagnostic']=diagnostic
   except (OSError,ValueError,TypeError,KeyError):pass
  atomic(PROGRESS,progress);return 'reconciliation_required'
 if not prior_child_dead():atomic(PROGRESS,{'state':'prior_child_live_or_unknown'});return 'prior_child_live_or_unknown'
 seen=0;unavailable=0
 ids=candidates()
 if not ids:atomic(PROGRESS,{'state':'pass_finished','attempted':0,'unavailable':0,'scope':'No candidates observed; not full-index completion.'});return 'pass_finished'
 try:rights_key=rights_snapshot_fingerprint()
 except TimeoutError:
  atomic(PROGRESS,{'state':'snapshot_retryable','reason':'rights_gate_busy'});return 'snapshot_retryable'
 except ValueError as exc:
  if str(exc)!='rights_inputs_changed':raise
  atomic(PROGRESS,{'state':'snapshot_retryable','reason':'rights_inputs_changed'});return 'snapshot_retryable'
 quarantined={row['record_id'] for row in state['records'].values() if row['state']=='quarantined'}
 for rid in ids:
  if STOP.exists():atomic(PROGRESS,{'state':'stopped','attempted':seen});return 'stopped'
  if deadline is not None and time.monotonic()>=deadline:atomic(PROGRESS,{'state':'watch_deadline','attempted':seen,'unavailable':unavailable});return 'watch_deadline'
  if seen>=max_records:atomic(PROGRESS,{'state':'batch_limit_reached','attempted':seen,'unavailable':unavailable});return 'batch_limit_reached'
  if rid in quarantined:unavailable+=1;continue
  try:discovery_key=discovery_fingerprint(rid,rights_key)
  except (OSError,ValueError,RuntimeError):unavailable+=1;continue
  previous=state['discovery'].get(rid)
  if previous and previous['fingerprint']==discovery_key:
   if previous['state'] in ('deferred','not_ready') or (previous['state'] in ('started','retryable') and previous['attempts']>=MAX_ATTEMPTS):unavailable+=1;continue
   if previous['state']=='ready':
    cached=state['records'].get(previous['candidate_fingerprint'])
    if cached and cached['state'] not in ('imported','already_present') and (cached['state']!='retryable' or cached['attempts']>=MAX_ATTEMPTS):continue
  attempts=previous['attempts'] if previous and previous['fingerprint']==discovery_key else 0
  state['discovery'][rid]={'fingerprint':discovery_key,'attempts':attempts+1,'state':'started','candidate_fingerprint':None}
  atomic(LEDGER,state)
  try:found=resolve(rid)
  except TimeoutError:
   state['discovery'][rid]['state']='retryable' if attempts+1<MAX_ATTEMPTS else 'deferred';atomic(LEDGER,state);unavailable+=1;continue
  except (OSError,ValueError,RuntimeError,TypeError,KeyError):
   state['discovery'][rid]['state']='deferred';atomic(LEDGER,state);unavailable+=1;continue
  if not found:
   state['discovery'][rid]['state']='not_ready';atomic(LEDGER,state);unavailable+=1;continue
  try:
   candidate_key=fingerprint(rid,found);key=digest((candidate_key+':'+discovery_key).encode('ascii'));terminal_key=digest((candidate_key+':imported').encode('ascii'))
  except ValueError:
   state['discovery'][rid]['state']='deferred';atomic(LEDGER,state);unavailable+=1;continue
  stable=state['records'].get(terminal_key)
  if stable is not None and (stable['record_id']!=rid or stable['state'] not in ('imported','already_present')):raise ValueError('terminal_record_invalid')
  cached_key=terminal_key if stable is not None else key
  state['discovery'][rid].update({'state':'ready','attempts':0,'candidate_fingerprint':cached_key});atomic(LEDGER,state)
  if stable is not None:
   try:
    if imported_finding_hash(rid,found)!=stable['finding_hash']:raise ValueError('imported_finding_changed')
   except TimeoutError as exc:
    if type(exc) is TimeoutError:
     atomic(PROGRESS,{'state':'snapshot_retryable','record_id':rid,'reason':'imported_finding_busy'});return 'snapshot_retryable'
    atomic(PROGRESS,{'state':'reconciliation_required','record_id':rid,'reason':'imported_finding_unverified'});return 'reconciliation_required'
   except (OSError,ValueError,RuntimeError,TypeError,KeyError):
    atomic(PROGRESS,{'state':'reconciliation_required','record_id':rid,'reason':'imported_finding_unverified'});return 'reconciliation_required'
   continue
  entry=state['records'].get(key)
  if entry is not None and entry['record_id']!=rid:raise ValueError('fingerprint_record_mismatch')
  if entry is not None and entry['state']!='retryable':continue
  if entry is not None and entry['attempts']>=MAX_ATTEMPTS:continue
  baseline=baseline_hash();attempts=(entry['attempts'] if entry else 0)+1
  state['records'][key]={'record_id':rid,'attempts':attempts,'state':'deferred'}
  state['pending']={'record_id':rid,'fingerprint':key,'baseline_sha256':baseline};atomic(LEDGER,state);seen+=1
  try:code,outcome=launch(rid,baseline)
  except (OSError,ValueError,RuntimeError,TimeoutError,TypeError,KeyError):
   atomic(PROGRESS,{'state':'reconciliation_required','record_id':rid});return 'reconciliation_required'
  if code==0 and outcome.get('status')=='verified_merge':
   if outcome.get('baseline_sha256')!=baseline or outcome.get('records')!=1 or type(outcome.get('changed')) is not bool:
    atomic(PROGRESS,{'state':'reconciliation_required','record_id':rid});return 'reconciliation_required'
   final='imported' if outcome['changed'] else 'no_new_import'
  elif code==0 and outcome.get('status')=='empty':
   skipped=outcome.get('skipped')
   final='no_new_import' if isinstance(skipped,list) and skipped and all(isinstance(x,dict) and x.get('reason')=='audit_already_in_canonical_findings' for x in skipped) else 'deferred'
  elif code==2 and outcome.get('state')=='deferred' and outcome.get('retryable') is True and outcome.get('reason') in ('resource_busy_before_merge','resource_open_unavailable_before_merge','overlay_baseline_changed'):
   final='retryable' if attempts<MAX_ATTEMPTS else 'deferred'
  elif code==2 and outcome.get('state')=='deferred' and outcome.get('retryable') is True and outcome.get('reason')=='initial_prepare_timeout_before_publication' and (checked_diagnostic:=safe_child_diagnostic(outcome.get('diagnostic'))) is not None and checked_diagnostic.get('stage')=='import_prepare_initial' and checked_diagnostic.get('exception_class')=='TimeoutError':
   final='retryable' if attempts<MAX_ATTEMPTS else 'deferred'
  elif code==2 and outcome.get('state')=='deferred' and outcome.get('retryable') is True and outcome.get('reason')=='locked_prepare_timeout_before_publication' and (checked_diagnostic:=safe_child_diagnostic(outcome.get('diagnostic'))) is not None and checked_diagnostic.get('stage')=='import_prepare_locked' and checked_diagnostic.get('exception_class')=='TimeoutError':
   final='retryable' if attempts<MAX_ATTEMPTS else 'deferred'
  elif code==2 and outcome.get('state')=='deferred' and outcome.get('retryable') is False and outcome.get('reason')=='rights_or_evidence_unavailable':
   final='deferred'
  else:
   progress={'state':'reconciliation_required','record_id':rid}
   if outcome.get('reason')=='merge_outcome_unverified':
    diagnostic=safe_child_diagnostic(outcome.get('diagnostic'))
    if diagnostic is not None:progress['diagnostic']=diagnostic
   atomic(PROGRESS,progress);return 'reconciliation_required'
  if final in ('imported','no_new_import'):
   try:
    if fingerprint(rid,resolve(rid))!=candidate_key:raise ValueError('candidate_changed_after_child')
   except (OSError,ValueError,RuntimeError,TypeError,KeyError,TimeoutError):
    atomic(PROGRESS,{'state':'reconciliation_required','record_id':rid});return 'reconciliation_required'
  if final in ('imported','no_new_import'):
   try:finding_hash=imported_finding_hash(rid,found)
   except (OSError,ValueError,RuntimeError,TypeError,KeyError,TimeoutError):
    atomic(PROGRESS,{'state':'reconciliation_required','record_id':rid,'reason':'imported_finding_unverified'});return 'reconciliation_required'
   del state['records'][key]
   state['records'][terminal_key]={'record_id':rid,'attempts':attempts,'state':'imported' if final=='imported' else 'already_present','finding_hash':finding_hash}
   state['discovery'][rid]['candidate_fingerprint']=terminal_key
  else:
   state['records'][key]['state']=final
   if final in ('deferred','retryable'):
    diagnostic=safe_child_diagnostic(outcome.get('diagnostic'))
    if diagnostic is not None:state['records'][key]['diagnostic']=diagnostic
  state['pending']=None;atomic(LEDGER,state)
  progress={'state':'running','record_id':rid,'outcome':final,'attempted':seen}
  if final in ('deferred','retryable'):
   diagnostic=safe_child_diagnostic(outcome.get('diagnostic'))
   if diagnostic is not None:progress['diagnostic']=diagnostic
  atomic(PROGRESS,progress)
 atomic(PROGRESS,{'state':'pass_finished','attempted':seen,'unavailable':unavailable,'scope':'Only a bounded snapshot was considered; no full-index completion is implied.'});return 'pass_finished'
def clear_stop():
 STOP.unlink(missing_ok=True)
def request_stop():
 with bridge.file_lock(safe(STATE/'control.lock'),wait=30):
  atomic(STOP,{'requested':True})
 return 'stop_requested'
@contextlib.contextmanager
def worker_control(resume):
 with contextlib.ExitStack() as stack:
  with bridge.file_lock(safe(STATE/'control.lock'),wait=30):
   stack.enter_context(bridge.file_lock(safe(STATE/'worker.lock'),wait=0))
   if resume:clear_stop()
  yield

def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
 for flag in ('work','resume','status','stop'):g.add_argument('--'+flag,action='store_true')
 p.add_argument('--max-records',type=int,default=16);p.add_argument('--watch-seconds',type=int,default=0);p.add_argument('--run-token');a=p.parse_args();safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
 global RUN_TOKEN
 if a.run_token is not None and not re.fullmatch('[a-f0-9]{32}',a.run_token):raise ValueError('invalid_run_token')
 RUN_TOKEN=a.run_token
 if not 0<=a.watch_seconds<=3600:raise ValueError('invalid_watch_seconds')
 if a.status:print(read(PROGRESS,65536).decode() if PROGRESS.exists() else '{"state":"not_started"}');return 0
 if a.stop:print(request_stop());return 0
 with worker_control(a.resume):
  if not a.watch_seconds:
   result=run_once(a.max_records);print(result)
   return 0 if result in ('pass_finished','batch_limit_reached','stopped','watch_deadline') else 2
  deadline=time.monotonic()+a.watch_seconds;snapshot_retries=0
  while True:
   result=run_once(a.max_records,deadline=deadline)
   if result=='snapshot_retryable':
    snapshot_retries+=1
    if snapshot_retries>=MAX_ATTEMPTS:
     atomic(PROGRESS,{'state':'snapshot_retry_exhausted'});print('snapshot_retry_exhausted');return 2
   elif result=='pass_finished':snapshot_retries=0
   else:
    print(result);return 0 if result in ('batch_limit_reached','stopped','watch_deadline') else 2
   remaining=deadline-time.monotonic()
   if remaining<=0:atomic(PROGRESS,{'state':'watch_deadline'});print('watch_deadline');return 0
   time.sleep(min(30,remaining))
if __name__=='__main__':
 try:raise SystemExit(main())
 except (OSError,ValueError,RuntimeError,TypeError,KeyError,TimeoutError):print(json.dumps({'state':'blocked','reason':'queue_validation_or_io'}));raise SystemExit(2)