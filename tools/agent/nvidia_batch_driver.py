"""Finite, resumable driver for separately reviewed source-bound NVIDIA batches."""
from __future__ import annotations
import argparse,hashlib,json,re,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import nvidia_mcp as bridge
import nvidia_source_bound_scheduler as scheduler
from nemotron_import_coordinator import require_project_path

EXPECTED_SCHEDULER='2e420087d49b2c8ef234c9b7e5a08679d8d0741a47dbddc69a4b74d8ed228872'
STATE=ROOT/'.cache/agent/nvidia-batch-driver'
JOURNAL=STATE/'journal.json';STOP=STATE/'stop.requested';CONTROL=STATE/'control.lock';WORKER=STATE/'worker.lock'
SCHEMA='eog-nvidia-batch-driver/v1';RID=re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$');RUN=re.compile(r'^[0-9a-f]{32}$')
COOLDOWN_SECONDS=120;MAX_BATCHES=100;BATCH_LIMIT=16;MAX_BUSY_RETRIES=3
class Blocked(Exception):pass

def safe(p):require_project_path(p);return p

def verify_scheduler():
 p=Path(scheduler.__file__)
 if p.is_symlink() or not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=EXPECTED_SCHEDULER:raise Blocked('scheduler_revision_unreviewed')

def read_json(path,limit=8*1024*1024):
 path=safe(path)
 with path.open('rb') as f:raw=f.read(limit+1)
 if len(raw)>limit:raise Blocked('state_too_large')
 try:return scheduler.parse(raw)
 except (ValueError,TypeError):raise Blocked('state_invalid') from None

def save(obj):scheduler.atomic(safe(JOURNAL),obj)

def load():
 if not JOURNAL.exists():return {'schema':SCHEMA,'cursor':'','active':None,'completed_batches':0,'sweeps':0,'busy_retries':0,'not_before':0,'state':'ready','reason':None,'stop_token':None,'resume_uninitialized':False,'resume_stopped':False}
 j=read_json(JOURNAL)
 if not isinstance(j,dict) or set(j)!={'schema','cursor','active','completed_batches','sweeps','busy_retries','not_before','state','reason','stop_token','resume_uninitialized','resume_stopped'} or j['schema']!=SCHEMA:raise Blocked('journal_invalid')
 if not isinstance(j['cursor'],str) or (j['cursor'] and not RID.fullmatch(j['cursor'])):raise Blocked('journal_invalid')
 if any(type(j[k]) is not int or j[k]<0 for k in ('completed_batches','sweeps','busy_retries','not_before')) or j['busy_retries']>MAX_BUSY_RETRIES:raise Blocked('journal_invalid')
 if j['state'] not in ('ready','working','cooldown','stop_requested','stopped','blocked','budget_reached') or (j['reason'] is not None and (not isinstance(j['reason'],str) or not re.fullmatch('[a-z_]{1,80}',j['reason']))):raise Blocked('journal_invalid')
 if type(j['resume_uninitialized']) is not bool or type(j['resume_stopped']) is not bool:raise Blocked('journal_invalid')
 token=j['stop_token']
 if token is not None and (not isinstance(token,str) or not RUN.fullmatch(token)):raise Blocked('journal_invalid')
 a=j['active']
 if a is not None and (not isinstance(a,dict) or set(a)!={'run_id','after','limit'} or not isinstance(a['run_id'],str) or not RUN.fullmatch(a['run_id']) or a['after']!=j['cursor'] or a['limit']!=BATCH_LIMIT):raise Blocked('journal_invalid')
 return j

def check_checkpoint(a,allow_uninitialized=False):
 job=safe(scheduler.STATE/a['run_id']);checkpoint=job/'checkpoint.json';progress=job/'progress.json';mode=job/'canary-mode.json'
 expected={'schema':'eog-nvidia-batch/v1','mode':'concurrent_batch_v1','run_id':a['run_id'],'after':a['after'],'limit':a['limit']}
 if mode.exists():
  if read_json(mode,4096)!=expected:raise Blocked('batch_mode_mismatch')
 elif checkpoint.exists():raise Blocked('batch_mode_missing')
 status=read_json(progress,65536) if progress.exists() else None
 if not mode.exists() and status is not None:
  if allow_uninitialized and isinstance(status,dict) and status.get('schema')=='eog-nvidia-job-progress/v1' and status.get('state')=='stopped':return None,None
  raise Blocked('batch_mode_missing')
 if status is not None and (not isinstance(status,dict) or status.get('schema')!='eog-nvidia-job-progress/v1' or not isinstance(status.get('state'),str)):raise Blocked('progress_invalid')
 records=None
 if checkpoint.exists():
  data=read_json(checkpoint,4*1024*1024)
  if not isinstance(data,dict) or data.get('schema')!='eog-nvidia-job-checkpoint/v1' or data.get('run_id')!=a['run_id'] or not isinstance(data.get('records'),dict):raise Blocked('checkpoint_invalid')
  records=data['records']
  if any(not isinstance(v,dict) or v.get('status')=='started' for v in records.values()):raise Blocked('started_claim_requires_reconciliation')
 elif status and status['state'] in ('working','queue_processed'):raise Blocked('missing_checkpoint')
 return status,records

def advance(j,status,records):
 a=j['active'];state=status['state'];next_after=status.get('next_after')
 if not isinstance(next_after,str) or (next_after and (not RID.fullmatch(next_after) or next_after<=a['after'])):raise Blocked('invalid_next_cursor')
 if state=='queue_processed':
  tasks,_=scheduler.load_job(a['run_id']);ids=[x['record_id'] for x in tasks]
  if not ids or len(ids)>a['limit'] or next_after!=max(ids) or records is None or set(records)!=set(ids):raise Blocked('terminal_checkpoint_mismatch')
  if any(v.get('status') not in ('candidate_unverified','deferred') for v in records.values()):raise Blocked('terminal_checkpoint_mismatch')
 elif state!='batch_scan_complete':raise Blocked('unexpected_terminal_state')
 j['cursor']=next_after;j['active']=None;j['resume_uninitialized']=False;j['resume_stopped']=False;j['completed_batches']+=1;j['busy_retries']=0
 if not next_after:j['sweeps']+=1
 j['not_before']=int(time.time())+COOLDOWN_SECONDS;j['state']='cooldown';save(j)

def child_stop_payload(token):return {'requested':True,'origin':'eog_nvidia_batch_driver','token':token}

def request_stop():
 STATE.mkdir(parents=True,exist_ok=True)
 with bridge.file_lock(safe(CONTROL),wait=30):
  j=load();a=j['active'];scheduler.atomic(safe(STOP),{'requested':True})
  j['state']='stop_requested' if a is not None else 'stopped'
  if a is None:j['stop_token']=None;save(j);return
  if j['stop_token'] is None:j['stop_token']=uuid.uuid4().hex
  save(j) # Persist ownership intent before writing the child marker.
  job=safe(scheduler.STATE/a['run_id']);job.mkdir(parents=True,exist_ok=True);marker=safe(job/'stop.requested')
  with bridge.file_lock(safe(job/'control.lock'),wait=30):
   if marker.exists():
    if read_json(marker,4096)!=child_stop_payload(j['stop_token']):
     j['stop_token']=None;j['reason']='external_child_stop';save(j);return
   else:scheduler.atomic(marker,child_stop_payload(j['stop_token']))

def prove_child_idle_for_resume(a,job):
 leases=safe(job/'leases')
 if leases.exists() and (not leases.is_dir() or any(leases.iterdir())):raise Blocked('child_lease_requires_reconciliation')
 mode=job/'canary-mode.json'
 if mode.exists():
  check_checkpoint(a) # Any started claim blocks, even if its PID is dead.
  return False
 if (job/'checkpoint.json').exists():raise Blocked('uninitialized_job_ambiguous')
 runs=safe(scheduler.child.WORK/'runs')
 for suffix in ('.json','.plan.json','.ready.json'):
  if (runs/(a['run_id']+suffix)).exists():raise Blocked('uninitialized_job_ambiguous')
 progress=job/'progress.json'
 if progress.exists():
  value=read_json(progress,65536)
  if not isinstance(value,dict) or value.get('schema')!='eog-nvidia-job-progress/v1' or value.get('state')!='stopped':raise Blocked('uninitialized_job_ambiguous')
 return True

def clear_stop():
 STATE.mkdir(parents=True,exist_ok=True)
 with bridge.file_lock(safe(WORKER),wait=0):
  with bridge.file_lock(safe(CONTROL),wait=30):
   j=load();a=j['active']
   if j['state']=='blocked':raise Blocked('blocked_requires_reconciliation')
   if a is not None:
    job=safe(scheduler.STATE/a['run_id']);job.mkdir(parents=True,exist_ok=True);marker=safe(job/'stop.requested')
    with bridge.file_lock(safe(job/'entry.lock'),wait=0):
     with bridge.file_lock(safe(job/'control.lock'),wait=30):
      with bridge.file_lock(safe(job/'job.lock'),wait=0):
       j['resume_uninitialized']=prove_child_idle_for_resume(a,job);j['resume_stopped']=not j['resume_uninitialized']
       if marker.exists():
        if j['stop_token'] is None or read_json(marker,4096)!=child_stop_payload(j['stop_token']):raise Blocked('external_child_stop')
        marker.unlink()
   STOP.unlink(missing_ok=True);j['stop_token']=None;j['reason']=None;j['state']='ready';save(j)
def work(max_batches):
 if type(max_batches) is not int or not 1<=max_batches<=MAX_BATCHES:raise Blocked('invalid_batch_limit')
 verify_scheduler();STATE.mkdir(parents=True,exist_ok=True)
 with bridge.file_lock(safe(WORKER),wait=0):
  try:return work_locked(max_batches)
  except (Blocked,OSError,ValueError,RuntimeError,TimeoutError) as exc:
   reason=str(exc) if isinstance(exc,Blocked) and re.fullmatch('[a-z_]{1,80}',str(exc)) else 'driver_failure'
   try:record_block(reason)
   except (OSError,ValueError,RuntimeError,TimeoutError):pass
   raise

def work_locked(max_batches):
 completed=0
 while completed<max_batches:
  with bridge.file_lock(safe(CONTROL),wait=30):
   j=load()
   if STOP.exists():j['state']='stopped';save(j);return 'stopped'
   if j['state']=='blocked':return 'blocked'
   now=int(time.time())
   if j['not_before']>now+COOLDOWN_SECONDS:raise Blocked('cooldown_clock_invalid')
   if j['not_before']>now:
    remaining=min(j['not_before']-now,COOLDOWN_SECONDS)
   else:
    remaining=0
    if j['active'] is None:j['active']={'run_id':uuid.uuid4().hex,'after':j['cursor'],'limit':BATCH_LIMIT};j['resume_uninitialized']=False;j['resume_stopped']=False;j['state']='working';save(j)
    a=j['active'];status,records=check_checkpoint(a,j['resume_uninitialized'])
    if status and status['state'] in ('queue_processed','batch_scan_complete'):
     advance(j,status,records);completed+=1;continue
    if status and status['state'] in ('stopped','circuit_breaker','blocked','awaiting_orphan','awaiting_global_orphan'):
     if status['state']!='stopped' or not j['resume_stopped']:
      j['state']='blocked';j['reason']=status['state'];save(j);return 'blocked'
  if remaining:
   time.sleep(min(1,remaining));continue
  outcome=scheduler.work(a['run_id'],batch=(a['after'],a['limit']))
  with bridge.file_lock(safe(CONTROL),wait=30):
   j=load()
   if j['active']!=a:raise Blocked('journal_changed')
   if STOP.exists():j['state']='stopped';save(j);return 'stopped'
   status,records=check_checkpoint(a,j['resume_uninitialized'])
   if status and status['state'] in ('queue_processed','batch_scan_complete'):
    advance(j,status,records);completed+=1;continue
   if outcome in ('source_busy_deferred','batch_slice_expired'):
    j['busy_retries']+=1
    if j['busy_retries']>=MAX_BUSY_RETRIES:j['state']='blocked';j['reason']='retry_budget_exhausted';save(j);return 'blocked'
    j['not_before']=int(time.time())+COOLDOWN_SECONDS;j['state']='cooldown';save(j);continue
   j['state']='blocked';j['reason']='unexpected_scheduler_outcome';save(j);return 'blocked'
 with bridge.file_lock(safe(CONTROL),wait=30):
  j=load();j['state']='budget_reached';save(j)
 return 'budget_reached'

def record_block(reason):
    if not re.fullmatch('[a-z_]{1,80}',reason):reason='driver_failure'
    STATE.mkdir(parents=True,exist_ok=True)
    with bridge.file_lock(safe(CONTROL),wait=30):
        j=load();j['state']='stopped' if STOP.exists() else 'blocked';j['reason']=None if STOP.exists() else reason;save(j)

def main():
 parser=argparse.ArgumentParser(description=__doc__);mode=parser.add_mutually_exclusive_group(required=True)
 for flag in ('status','stop','resume','work'):mode.add_argument('--'+flag,action='store_true')
 parser.add_argument('--max-batches',type=int,default=16);args=parser.parse_args()
 try:
  if args.status:print(json.dumps(load(),sort_keys=True));return 0
  if args.stop:request_stop();print(json.dumps({'state':'stop_requested'}));return 0
  if args.resume:clear_stop();print(json.dumps({'state':'resume_enabled'}));return 0
  state=work(args.max_batches);print(json.dumps({'state':state}));return 2 if state=='blocked' else 0
 except (Blocked,OSError,ValueError,RuntimeError,TimeoutError) as exc:
  reason=str(exc) if isinstance(exc,Blocked) and re.fullmatch('[a-z_]{1,80}',str(exc)) else 'driver_failure'

  print(json.dumps({'state':'blocked','reason':reason}));return 2
if __name__=='__main__':raise SystemExit(main())