"""Resumable scheduler for source-bound NVIDIA candidate drafts.

Planning reads only rights-allowed, source-verified project receipts. Bounded
workers produce unverified candidates without gameplay or canonical index writes.
"""
from __future__ import annotations
import argparse, contextlib, hashlib, json, os, re, secrets, subprocess, sys, tempfile, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
INSTALL_ROOT=ROOT
sys.path.insert(0,str(ROOT/'tools/agent'))
import nvidia_source_bound_child as child
import nvidia_mcp as bridge
import nemotron_import_coordinator as coordinator
import nemotron_rights_prefilter as rights
import nemotron_rights_state_gate as state_gate
import modrinth_capture_queue as producer
import modrinth_candidate_queue as watcher

LIVE_ENABLED=True
STATE=child.WORK/'jobs'
STATIC_AUDIT_LEASE_CHECK='eog-static-audit-child/v1'
CHILD=Path(child.__file__).resolve()
MAX_WORKERS=8
MAX_LAUNCHES=4
MAX_OUTPUT=65536
TIMEOUT_SECONDS=900
BATCH_SLICE_SECONDS=1800
STATE_NAME=re.compile(r'^((?:manifest|reserve|excluded)-[0-9]{6})--([A-Za-z0-9]{8})--([A-Za-z0-9]{8})\.json$')

class PlanStopped(Exception):pass
class PhaseStopped(Exception):pass
class PhaseIncomplete(Exception):pass
class BatchPhaseExpired(Exception):pass

def batch_expired(deadline):return deadline is not None and time.monotonic()>=deadline
class BatchScanComplete(Exception):
    def __init__(self,next_after):self.next_after=next_after
def safe(path):coordinator.require_project_path(path);return path
def parse(raw):return child.builder.capture.parse(raw)

def atomic(path,value):
    # Windows readers can briefly deny replace. Retry only sharing/access
    # denials; each checkpoint remains atomic and no error text is persisted.
    for delay in (0,.1,.2,.4,.8,1.0,1.0):
        if delay:time.sleep(delay)
        try:return coordinator.atomic(path,value)
        except PermissionError as exc:
            if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32):raise
            last=exc
    raise last

def build_plan(stop=lambda:False,report=lambda value:None,limit=None,after=None,scan_cap=None):
    """Select one verified useful original-project receipt per record, no calls."""
    directory=safe(child.builder.capture.CACHE/'state');groups={};count=0
    if not directory.exists():
        report({'phase':'discovery','checked':0,'total':0,'eligible':0,'deferred':0});return [],({'eligible':0,'deferred':0,'last_checked':''} if scan_cap is not None else {'eligible':0,'deferred':0})
    with os.scandir(directory) as entries:
        for entry in entries:
            if stop():raise PlanStopped()
            match=STATE_NAME.fullmatch(entry.name)
            if not match:continue
            if not entry.is_file(follow_symlinks=False):raise ValueError('unsafe_capture_state')
            rid=match.group(1).replace('-',':',1)
            groups.setdefault(rid,[]).append((entry.name,match.group(2)))
            count+=1
            if count>30000:raise ValueError('too_many_source_states')
    tasks=[];deferred=0;checked=0;last_checked='';record_ids=sorted(rid for rid in groups if after is None or rid>after)
    report({'phase':'discovery','checked':0,'total':len(record_ids),'eligible':0,'deferred':0})
    for offset in range(0,len(record_ids),4):
        if stop():raise PlanStopped()
        with child.source_admission(),state_gate.hold(wait=30),rights.guarded_metadata(ROOT) as snapshot:
            rights.check_unchanged(ROOT,snapshot)
            for rid in record_ids[offset:offset+4]:
                if scan_cap is not None and checked>=scan_cap:break
                checked+=1;last_checked=rid
                if stop():raise PlanStopped()
                projects=set(snapshot['project_candidates'].get(rid,[]))
                if (len(groups[rid])>64 or snapshot['statuses'].get(rid)!='allowed' or len(projects)!=1):
                    deferred+=1;continue
                key=next(iter(projects))
                if not key.startswith('modrinth:') or key in snapshot['held_keys']:
                    deferred+=1;continue
                try:
                    found=[]
                    for name,pid in sorted(groups[rid]):
                        if key!='modrinth:'+pid.lower():continue
                        state=parse(child.builder.read(safe(directory/name),65536))
                        stage=state.get('stages',{}).get('project') if isinstance(state,dict) else None
                        receipt=stage.get('receipt_sha256') if isinstance(stage,dict) else None
                        if not isinstance(receipt,str) or not child.HEX.fullmatch(receipt):continue
                        result=child._load_guarded(rid,receipt,key)
                        if result['has_useful_text']:
                            found.append(receipt)
                            if limit==1:break
                    if not found:deferred+=1;continue
                    tasks.append({'record_id':rid,'receipt_sha256':sorted(set(found))[0]})
                    if limit is not None and len(tasks)>=limit:break
                except (OSError,ValueError,TypeError,KeyError,child.SourceAbort):deferred+=1
            rights.check_unchanged(ROOT,snapshot)
        report({'phase':'discovery','checked':checked,'total':len(record_ids),'eligible':len(tasks),'deferred':deferred})
        if (limit is not None and len(tasks)>=limit) or (scan_cap is not None and checked>=scan_cap):break
    return child.validate_tasks(tasks) if tasks else [],({'eligible':len(tasks),'deferred':deferred,'last_checked':last_checked} if scan_cap is not None else {'eligible':len(tasks),'deferred':deferred})

def load_job(run_id):
    if not isinstance(run_id,str) or not child.RUN_ID.fullmatch(run_id):raise ValueError('invalid_job')
    lock=safe(child.WORK/'runs'/(run_id+'.lock'))
    with bridge.file_lock(lock,wait=30):
        run=parse(child.builder.read(safe(child.WORK/'runs'/(run_id+'.json')),4096))
        raw=child.builder.read(safe(child.WORK/'runs'/(run_id+'.plan.json')),2*1024*1024)
        if not isinstance(run,dict) or child.sha(raw)!=run.get('plan_sha256'):raise ValueError('invalid_job')
        plan=parse(raw)
        if not isinstance(plan,dict) or plan.get('schema')!='eog-nvidia-job-plan/v1' or plan.get('run_id')!=run_id or plan.get('scope')!=child.PLAN_SCOPE:raise ValueError('invalid_job')
        ready=parse(child.builder.read(safe(child.WORK/'runs'/(run_id+'.ready.json')),4096))
        if ready!={'schema':'eog-nvidia-job-ready/v1','run_id':run_id,'plan_sha256':run['plan_sha256']}:raise ValueError('invalid_job')
        tasks=child.validate_tasks(plan.get('tasks'))
        if len(tasks)!=run.get('eligible_count') or run.get('max_attempts')!=child.MAX_ATTEMPTS*len(tasks):raise ValueError('invalid_job')
        return tasks,run['plan_sha256']

def prepare_job(run_id,stop,report=lambda value:None,canary=False,batch=None):
    """Create one immutable source-backed plan, or resume its partial creation."""
    directory=child.WORK/'runs';run_path=safe(directory/(run_id+'.json'));plan_path=safe(directory/(run_id+'.plan.json'));ready_path=safe(directory/(run_id+'.ready.json'))
    if run_path.exists() and ready_path.exists():return load_job(run_id)
    if plan_path.exists():
        plan=parse(child.builder.read(plan_path,2*1024*1024))
        if not isinstance(plan,dict) or plan.get('schema')!='eog-nvidia-job-plan/v1' or plan.get('run_id')!=run_id or plan.get('scope')!=child.PLAN_SCOPE:raise ValueError('invalid_job')
        tasks=child.validate_tasks(plan.get('tasks'))
    else:tasks,scan=build_plan(stop,report,limit=batch[1],after=batch[0],scan_cap=128) if batch is not None else build_plan(stop,report,limit=1) if canary else build_plan(stop,report)
    if not tasks and batch is not None and 'scan' in locals():raise BatchScanComplete(scan['last_checked'])
    if not tasks:raise ValueError('no_useful_source_evidence')
    if batch is not None and not 1<=len(tasks)<=batch[1]:raise ValueError('invalid_canary_plan')
    if canary and len(tasks)!=1:raise ValueError('invalid_canary_plan')
    if stop():raise PlanStopped()
    try:child.initialize_run(run_id,tasks,stop=stop,report=report)
    except child.SourceAbort as exc:
        if str(exc)=='planning_stopped':raise PlanStopped() from None
        raise
    return load_job(run_id)

def source_complete():
    """Check the exhausted source queue and its matching candidate final scan."""
    source=ROOT/'.cache/agent/modrinth-source-queue';candidate=ROOT/'.cache/agent/modrinth-candidate-queue'
    sp=safe(source/'progress.json');wp=safe(candidate/'progress.json');bp=safe(candidate/'binding.json')
    if not sp.is_file() or not wp.is_file() or not bp.is_file():return False
    source_progress=producer.read_json(sp,65536);watch_progress=producer.read_json(wp,65536);binding=producer.read_json(bp,65536)
    if not isinstance(source_progress,dict) or not isinstance(watch_progress,dict) or not isinstance(binding,dict):raise ValueError('invalid_phase_checkpoint')
    if source_progress.get('status')!='queue_exhausted' or watch_progress.get('status')!='capture_exited_final_scan_complete':return False
    queue=producer.read_json(safe(source/'queue.json'),16*1024*1024);producer.validate_queue(queue)
    if watcher.queue_binding(queue)!=binding:raise ValueError('source_queue_binding_changed')
    if sp.stat().st_mtime_ns<binding['queue_mtime_ns']:raise ValueError('source_checkpoint_stale')
    if wp.stat().st_mtime_ns<=sp.stat().st_mtime_ns:raise ValueError('candidate_checkpoint_stale')
    return True

def jar_safe():
    """A stopped JAR importer is fine; an outstanding transaction is not."""
    path=safe(coordinator.PROGRESS)
    if not path.exists():return True
    state=producer.read_json(path,1024*1024)
    if not isinstance(state,dict) or type(state.get('pending_transaction')) is not bool:raise ValueError('invalid_jar_checkpoint')
    if state['pending_transaction']:raise ValueError('jar_pending_reconciliation')
    return True

@contextlib.contextmanager
def source_phase(stop,status,sleep=time.sleep):
    """Take shared producer locks in one order, nonblocking; wait unlocked."""
    source=ROOT/'.cache/agent/modrinth-source-queue';candidate=ROOT/'.cache/agent/modrinth-candidate-queue'
    paths=(source/'supervisor.lock',candidate/'worker.lock',source/'worker.lock',
           coordinator.COORD/'coordinator.lock',coordinator.SCHEDULER_LOCK,STATE/'global-scheduler.lock')
    while True:
        if stop.exists():raise PhaseStopped()
        stack=contextlib.ExitStack()
        try:
            for path in paths:
                safe(path);path.parent.mkdir(parents=True,exist_ok=True)
                stack.enter_context(bridge.file_lock(path,wait=0))
            if stop.exists():raise PhaseStopped()
            if not source_complete():raise PhaseIncomplete()
            jar_safe()
        except TimeoutError:
            stack.close();atomic(status,{'schema':'eog-nvidia-job-progress/v1','state':'waiting_for_phase_locks','counts':{}})
        except PhaseIncomplete:
            stack.close();atomic(status,{'schema':'eog-nvidia-job-progress/v1','state':'waiting_for_source_phase','counts':{}})
        except BaseException:
            stack.close();raise
        else:
            try:yield
            finally:stack.close()
            return
        if stop.exists():raise PhaseStopped()
        sleep(2)

@contextlib.contextmanager
def canary_phase(stop,status,sleep=time.sleep,deadline=None):
    """Concurrent mode shares producers but excludes other deferred phases."""
    paths=(coordinator.COORD/'coordinator.lock',coordinator.SCHEDULER_LOCK,STATE/'global-scheduler.lock')
    while True:
        if stop.exists():raise PhaseStopped()
        if batch_expired(deadline):raise BatchPhaseExpired()
        stack=contextlib.ExitStack()
        try:
            for path in paths:
                safe(path);path.parent.mkdir(parents=True,exist_ok=True)
                stack.enter_context(bridge.file_lock(path,wait=0))
            if stop.exists():raise PhaseStopped()
            jar_safe()
        except TimeoutError:
            stack.close();atomic(status,{'schema':'eog-nvidia-job-progress/v1','state':'waiting_for_phase_locks','counts':{}})
        except BaseException:
            stack.close();raise
        else:
            try:yield
            finally:stack.close()
            return
        if stop.exists():raise PhaseStopped()
        sleep(2)

def _creation_time(handle):
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetProcessTimes.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.FILETIME),ctypes.POINTER(wintypes.FILETIME),ctypes.POINTER(wintypes.FILETIME),ctypes.POINTER(wintypes.FILETIME)]
    kernel.GetProcessTimes.restype=wintypes.BOOL
    created=wintypes.FILETIME();exited=wintypes.FILETIME();kernel_time=wintypes.FILETIME();user_time=wintypes.FILETIME()
    if not kernel.GetProcessTimes(handle,ctypes.byref(created),ctypes.byref(exited),ctypes.byref(kernel_time),ctypes.byref(user_time)):raise OSError('process_identity_unavailable')
    return (created.dwHighDateTime<<32)|created.dwLowDateTime

def process_identity(proc):
    if os.name!='nt':raise ValueError('process_liveness_unavailable')
    return int(proc.pid),_creation_time(int(proc._handle))

def worker_command(item,run_id):
    """Launch the actual interpreter, avoiding the Windows venv shim process."""
    venv=Path(sys.prefix).resolve();project=INSTALL_ROOT.resolve()
    interpreter=Path(getattr(sys,'_base_executable','')).resolve()
    if not venv.is_relative_to(project) or not (venv/'pyvenv.cfg').is_file() or not interpreter.is_file():raise ValueError('invalid_python_environment')
    coordinator.require_project_path(CHILD)
    bootstrap=("import os,runpy,sys; venv=sys.argv[1]; target=sys.argv[2]; "
      "sys.path.insert(0,os.path.join(venv,'Lib','site-packages')); sys.prefix=venv; "
      "sys.exec_prefix=venv; sys.argv=[target]+sys.argv[3:]; runpy.run_path(target,run_name='__main__')")
    return [str(interpreter),'-IS','-c',bootstrap,str(venv),str(CHILD),'--record-id',item['record_id'],
            '--receipt-sha256',item['receipt_sha256'],'--run-id',run_id]

def worker_environment():
    """Isolate Python packages and temporary files without changing the base interpreter."""
    temp=INSTALL_ROOT/'.tmp';coordinator.require_project_path(temp);temp.mkdir(parents=True,exist_ok=True)
    env=os.environ.copy()
    for key in ('PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','PYTHONPYCACHEPREFIX'):env.pop(key,None)
    env.update(PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1',TMP=str(temp),TEMP=str(temp),TMPDIR=str(temp))
    return env

def current_process_identity():
    if os.name!='nt':raise ValueError('process_liveness_unavailable')
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.GetCurrentProcess.restype=wintypes.HANDLE
    return os.getpid(),_creation_time(kernel.GetCurrentProcess())

def create_worker_lease(run_id,item,canary=False):
    token=secrets.token_hex(32);token_sha=child.sha(token.encode('ascii'));pid,created=current_process_identity()
    path=safe(STATE/run_id/'leases'/(token_sha+'.json'))
    value={'schema':'eog-nvidia-worker-lease/v1','run_id':run_id,'record_id':item['record_id'],
      'receipt_sha256':item['receipt_sha256'],'token_sha256':token_sha,'parent_pid':pid,'parent_created':created}
    if canary:value['phase_mode']='concurrent_canary_v1'
    child.importer.write_immutable(path,child.canonical(value)+b'\n')
    return token,path

def original_process_dead(pid,created):
    """True only when Windows proves the recorded process has exited."""
    if os.name!='nt' or type(pid) is not int or pid<=0 or type(created) is not int or created<=0:return False
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];kernel.WaitForSingleObject.restype=wintypes.DWORD
    handle=kernel.OpenProcess(0x100000|0x1000,False,pid)
    if not handle:return ctypes.get_last_error()==87
    try:
        if _creation_time(handle)!=created:return True  # PID was reused.
        return kernel.WaitForSingleObject(handle,0)==0
    except OSError:return False
    finally:kernel.CloseHandle(handle)

def static_audit_orphan_exists():
    """Called under the global lock; rollout first drains pre-lease workers."""
    path=safe(ROOT/'.cache/agent/static-jar-evidence-pass/active-child.json')
    if not path.exists():return False
    value=parse(child.builder.read(path,4096))
    if (not isinstance(value,dict) or set(value)!={'schema','pid','process_created'} or
        value.get('schema')!=STATIC_AUDIT_LEASE_CHECK or type(value.get('pid')) is not int or value['pid']<=0 or
        type(value.get('process_created')) is not int or value['process_created']<=0):raise ValueError('invalid_static_audit_lease')
    return not original_process_dead(value['pid'],value['process_created'])

def global_orphan_exists():
    """Called under the project-wide scheduler lock before any child launch."""
    if static_audit_orphan_exists():return True
    count=0
    try:entries=os.scandir(safe(STATE))
    except FileNotFoundError:return False
    with entries:
        for entry in entries:
            if not child.RUN_ID.fullmatch(entry.name):continue
            count+=1
            if count>10000:raise ValueError('too_many_jobs')
            if not entry.is_dir(follow_symlinks=False):raise ValueError('unsafe_job_directory')
            path=safe(Path(entry.path)/'checkpoint.json')
            if not path.exists():continue
            value=parse(child.builder.read(path,4*1024*1024))
            if not isinstance(value,dict) or value.get('schema')!='eog-nvidia-job-checkpoint/v1' or value.get('run_id')!=entry.name or not isinstance(value.get('records'),dict):raise ValueError('invalid_checkpoint')
            for rid,row in value['records'].items():
                if not isinstance(rid,str) or not child.builder.capture.RID.fullmatch(rid) or not isinstance(row,dict) or row.get('status') not in ('pending','started','candidate_unverified','deferred'):raise ValueError('invalid_checkpoint')
                if row['status']=='started' and not original_process_dead(row.get('pid'),row.get('process_created')):return True
    return False

def progress(path,state,records,**extra):
    counts={status:sum(v['status']==status for v in records.values()) for status in ('pending','started','candidate_unverified','deferred')}
    atomic(path,dict(schema='eog-nvidia-job-progress/v1',state=state,counts=counts,**extra))

def validate_cached(task,result):
    initial=child.source_snapshot(task['record_id'],task['receipt_sha256'])
    expected=child.cached_candidate(initial,child.request_id(initial))
    if not isinstance(expected,dict) or not isinstance(result,dict):raise ValueError('invalid_worker_result')
    for key in ('request_id','candidate_sha256','candidate'):
        if result.get(key)!=expected.get(key):raise ValueError('invalid_worker_result')
    return {key:expected[key] for key in ('request_id','candidate_sha256','candidate')}

def _work(run_id,resume=False,canary=False,batch=None):
    if not LIVE_ENABLED or not child.LIVE_ENABLED:raise RuntimeError('disabled_pending_independent_review')
    if not isinstance(run_id,str) or not child.RUN_ID.fullmatch(run_id):raise ValueError('invalid_job')
    if batch is not None and (canary or not isinstance(batch,tuple) or len(batch)!=2 or not isinstance(batch[0],str) or (batch[0] and not child.builder.capture.RID.fullmatch(batch[0])) or type(batch[1]) is not int or not 1<=batch[1]<=16):raise ValueError('invalid_batch_mode')
    concurrent=canary or batch is not None
    slice_deadline=time.monotonic()+BATCH_SLICE_SECONDS if batch is not None else None
    safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
    jobdir=safe(STATE/run_id);jobdir.mkdir(parents=True,exist_ok=True)
    stop=jobdir/'stop.requested';checkpoint=jobdir/'checkpoint.json';status=jobdir/'progress.json'
    active={};circuit=0
    if resume:
        with bridge.file_lock(safe(jobdir/'control.lock'),wait=30):
            with bridge.file_lock(safe(jobdir/'job.lock'),wait=0):
                if batch is not None:
                    expected={'schema':'eog-nvidia-batch/v1','mode':'concurrent_batch_v1','run_id':run_id,'after':batch[0],'limit':batch[1]}
                    if parse(child.builder.read(safe(jobdir/'canary-mode.json'),4096))!=expected:raise ValueError('invalid_batch_mode')
                stop.unlink(missing_ok=True)
    with (canary_phase(stop,status,time.sleep,slice_deadline) if batch is not None else canary_phase(stop,status) if canary else source_phase(stop,status)),bridge.file_lock(safe(jobdir/'job.lock'),wait=0):
        mode_path=safe(jobdir/'canary-mode.json')
        if concurrent:
            expected_mode={'schema':'eog-nvidia-canary/v1','mode':'concurrent_canary_v1','run_id':run_id} if canary else {'schema':'eog-nvidia-batch/v1','mode':'concurrent_batch_v1','run_id':run_id,'after':batch[0],'limit':batch[1]}
            if mode_path.exists():
                if parse(child.builder.read(mode_path,4096))!=expected_mode:raise ValueError('invalid_canary_mode')
            else:
                if checkpoint.exists() or any((child.WORK/'runs'/(run_id+suffix)).exists() for suffix in ('.json','.plan.json','.ready.json')):raise ValueError('invalid_canary_mode')
                atomic(mode_path,expected_mode)
        elif mode_path.exists():raise ValueError('invalid_canary_mode')
        if global_orphan_exists():
            atomic(status,{'schema':'eog-nvidia-job-progress/v1','state':'awaiting_global_orphan','counts':{}});return 'awaiting_global_orphan'
        def report_planning(value):
            atomic(status,dict(schema='eog-nvidia-job-progress/v1',state='planning',**value))
        report_planning({'phase':'discovery','checked':0,'total':0,'eligible':0,'deferred':0})
        batch_stop=lambda:stop.exists() or batch_expired(slice_deadline)
        try:tasks,plan_sha=prepare_job(run_id,batch_stop,report_planning,batch=batch) if batch is not None else prepare_job(run_id,stop.exists,report_planning,canary=True) if canary else prepare_job(run_id,stop.exists,report_planning)
        except PlanStopped:
            state='batch_slice_expired' if batch is not None and not stop.exists() and batch_expired(slice_deadline) else 'stopped'
            atomic(status,{'schema':'eog-nvidia-job-progress/v1','state':state,'counts':{}});return state
        except BatchScanComplete as done:
            atomic(status,{'schema':'eog-nvidia-job-progress/v1','state':'batch_scan_complete','counts':{},'next_after':done.next_after});return 'batch_scan_complete'
        except TimeoutError:
            if not concurrent:raise
            atomic(status,{'schema':'eog-nvidia-job-progress/v1','state':'source_busy_deferred','stage':'planning','counts':{}});return 'source_busy_deferred'
        if canary and len(tasks)!=1:raise ValueError('invalid_canary_plan')
        if batch is not None and (not 1<=len(tasks)<=batch[1] or any(item['record_id']<=batch[0] for item in tasks)):raise ValueError('invalid_batch_plan')
        if checkpoint.exists():
            ledger=parse(child.builder.read(checkpoint,4*1024*1024))
            if not isinstance(ledger,dict) or ledger.get('schema')!='eog-nvidia-job-checkpoint/v1' or ledger.get('run_id')!=run_id or ledger.get('plan_sha256')!=plan_sha:raise ValueError('invalid_checkpoint')
            records=ledger.get('records')
            circuit=ledger.get('consecutive_errors')
            if type(circuit) is not int or not 0<=circuit<=3:raise ValueError('invalid_checkpoint')
        else:records={item['record_id']:{'status':'pending','launches':0} for item in tasks}
        if not isinstance(records,dict) or set(records)!={item['record_id'] for item in tasks}:raise ValueError('invalid_checkpoint')
        for item in tasks:
            row=records[item['record_id']]
            if not isinstance(row,dict) or row.get('status') not in ('pending','started','candidate_unverified','deferred') or type(row.get('launches')) is not int or not 0<=row['launches']<=MAX_LAUNCHES:raise ValueError('invalid_checkpoint')
            if row['status']=='candidate_unverified':
                try:validate_cached(item,row)
                except (OSError,ValueError,TypeError,KeyError,child.SourceAbort):row.update(status='deferred',reason='cached_source_unavailable')
            elif row['status']=='started':
                if not original_process_dead(row.get('pid'),row.get('process_created')):
                    progress(status,'awaiting_orphan',records);return 'awaiting_orphan'
                row['status']='pending';row.pop('pid',None);row.pop('process_created',None)
        def save():atomic(checkpoint,{'schema':'eog-nvidia-job-checkpoint/v1','run_id':run_id,'plan_sha256':plan_sha,'records':records,'consecutive_errors':circuit})
        save()
        if circuit>=3:progress(status,'circuit_breaker',records,consecutive_errors=circuit);return 'circuit_breaker'
        try:
            for group in child.job_batches(tasks):
                pending=[item for item in group if records[item['record_id']]['status']=='pending']
                while pending or active:
                    if stop.exists():
                        progress(status,'stopped',records);return 'stopped'
                    if batch is not None and batch_expired(slice_deadline) and not active:
                        progress(status,'batch_slice_expired',records);return 'batch_slice_expired'
                    while pending and len(active)<(1 if canary else MAX_WORKERS) and not (batch is not None and batch_expired(slice_deadline)):
                        item=pending.pop(0);rid=item['record_id'];row=records[rid]
                        if row['launches']>=MAX_LAUNCHES:row.update(status='deferred',reason='launch_budget_exhausted');save();continue
                        row.update(status='started',launches=row['launches']+1);save()
                        fd,name=tempfile.mkstemp(prefix='.worker-',suffix='.out',dir=jobdir);out=os.fdopen(fd,'wb')
                        args=worker_command(item,run_id)
                        flags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0
                        token,lease_path=create_worker_lease(run_id,item,canary=True) if concurrent else create_worker_lease(run_id,item)
                        try:proc=subprocess.Popen(args,cwd=ROOT,env=worker_environment(),stdin=subprocess.PIPE,stdout=out,stderr=subprocess.DEVNULL,creationflags=flags)
                        except BaseException:out.close();Path(name).unlink(missing_ok=True);lease_path.unlink(missing_ok=True);raise
                        active[rid]=(proc,out,Path(name),time.monotonic()+TIMEOUT_SECONDS,item,lease_path)
                        row['pid'],row['process_created']=process_identity(proc);save()
                        proc.stdin.write(token.encode('ascii')+b'\n');proc.stdin.close();token=None
                    for rid,(proc,out,path,worker_deadline,item,lease_path) in list(active.items()):
                        if path.stat().st_size>MAX_OUTPUT or time.monotonic()>=worker_deadline:
                            coordinator.run_bounded.stop_tree(proc)
                        if proc.poll() is None:continue
                        out.close();raw=path.read_bytes() if path.stat().st_size<=MAX_OUTPUT else b'';path.unlink(missing_ok=True);lease_path.unlink(missing_ok=True);del active[rid]
                        row=records[rid];row.pop('pid',None);row.pop('process_created',None)
                        try:
                            result=parse(raw)
                            if concurrent and result=={'status':'deferred','reason':'source_busy_before_reservation'}:
                                busy=row.get('source_busy_count',0)
                                if type(busy) is not int or not 0<=busy<3:raise ValueError('invalid_checkpoint')
                                row['source_busy_count']=busy+1;row['launches']-=1
                                if row['source_busy_count']<3:
                                    row.update(status='pending',reason='source_busy_before_reservation');save()
                                    progress(status,'source_gate_cooldown',records,source_busy_count=row['source_busy_count'])
                                    for _ in range(3):
                                        if stop.exists():progress(status,'stopped',records);return 'stopped'
                                        time.sleep(1)
                                    pending.append(item);continue
                                row.update(status='deferred',reason='source_busy_before_reservation');save()
                                if batch is None:
                                    progress(status,'source_busy_deferred',records,source_busy_count=row['source_busy_count']);return 'source_busy_deferred'
                                progress(status,'working',records,source_busy_count=row['source_busy_count']);continue
                            if proc.returncode or not isinstance(result,dict) or result.get('status')!='candidate_unverified':raise ValueError('worker_failed')
                            row.update(status='candidate_unverified',**validate_cached(item,result));row.pop('reason',None);circuit=0
                        except (OSError,ValueError,TypeError,KeyError,child.SourceAbort):
                            row.update(status='deferred',reason='guarded_worker_failed');circuit+=1
                        save();progress(status,'working',records,consecutive_errors=circuit)
                        if circuit>=3:progress(status,'circuit_breaker',records,consecutive_errors=circuit);return 'circuit_breaker'
                    if pending or active:time.sleep(.1)
            if batch is not None:progress(status,'queue_processed',records,next_after=tasks[-1]['record_id'])
            else:progress(status,'queue_processed',records)
            return 'queue_processed'
        finally:
            for proc,out,path,_,_,lease_path in active.values():
                if proc.poll() is None:coordinator.run_bounded.stop_tree(proc)
                out.close();path.unlink(missing_ok=True);lease_path.unlink(missing_ok=True)

SAFE_BLOCK_REASONS=frozenset(('jar_pending_reconciliation','invalid_jar_checkpoint','invalid_phase_checkpoint',
    'source_queue_binding_changed','source_checkpoint_stale','candidate_checkpoint_stale','invalid_queue','invalid_item',
    'invalid_item_id','invalid_item_identity','invalid_candidate','invalid_deferral','no_useful_source_evidence',
    'plan_verification_timeout','invalid_job','invalid_checkpoint','invalid_python_environment','too_many_source_states',
    'unsafe_capture_state','too_many_jobs','unsafe_job_directory'))

def work(run_id,resume=False,canary=False,batch=None):
    if not isinstance(run_id,str) or not child.RUN_ID.fullmatch(run_id):raise ValueError('invalid_job')
    directory=safe(STATE/run_id);directory.mkdir(parents=True,exist_ok=True)
    # This private per-run entry lock is never acquired by source/README
    # producers. Acquire it alone, before any status write or stop clearing.
    ownership=contextlib.ExitStack()
    try:ownership.enter_context(bridge.file_lock(safe(directory/'entry.lock'),wait=0))
    except TimeoutError:
        ownership.close();return 'already_running'
    try:
        try:return _work(run_id,resume,batch=batch) if batch is not None else _work(run_id,resume,canary=True) if canary else _work(run_id,resume)
        except BatchPhaseExpired:
            atomic(directory/'progress.json',{'schema':'eog-nvidia-job-progress/v1','state':'batch_slice_expired','counts':{}});return 'batch_slice_expired'
        except PhaseStopped:
            atomic(directory/'progress.json',{'schema':'eog-nvidia-job-progress/v1','state':'stopped','counts':{}})
            return 'stopped'
        except Exception as exc:
            # Never alter the durable claim journal here; an orphan remains
            # visible and must still pass liveness proof.
            reason=str(exc) if isinstance(exc,(ValueError,child.SourceAbort)) and str(exc) in SAFE_BLOCK_REASONS else 'phase_or_planning_error'
            try:atomic(directory/'progress.json',{'schema':'eog-nvidia-job-progress/v1','state':'blocked','reason':reason})
            except (OSError,ValueError,TypeError):pass
            raise
    finally:ownership.close()

def request_stop(run_id):
    if not isinstance(run_id,str) or not child.RUN_ID.fullmatch(run_id):raise ValueError('invalid_job')
    directory=safe(STATE/run_id);directory.mkdir(parents=True,exist_ok=True)
    with bridge.file_lock(safe(directory/'control.lock'),wait=30):
        atomic(directory/'stop.requested',{'requested':True})


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--run-id',required=True);parser.add_argument('--canary',action='store_true');parser.add_argument('--batch-after');parser.add_argument('--batch-limit',type=int)
    modes=parser.add_mutually_exclusive_group(required=True)
    for flag in ('status','stop','work','resume'):modes.add_argument('--'+flag,action='store_true')
    args=parser.parse_args()
    if not child.RUN_ID.fullmatch(args.run_id):raise ValueError('invalid_job')
    directory=safe(STATE/args.run_id)
    if args.status:
        path=directory/'progress.json';print(json.dumps(parse(child.builder.read(path,65536)) if path.exists() else {'state':'not_started'}));return 0
    if args.stop:
        request_stop(args.run_id);print(json.dumps({'state':'stop_requested'}));return 0
    if not LIVE_ENABLED or not child.LIVE_ENABLED:
        print(json.dumps({'status':'disabled_pending_independent_review'}));return 2
    if args.canary and (args.batch_after is not None or args.batch_limit is not None):parser.error('canary and batch are exclusive')
    if (args.batch_after is None)!=(args.batch_limit is None):parser.error('batch-after and batch-limit must be used together')
    batch=(args.batch_after,args.batch_limit) if args.batch_after is not None else None
    try:print(json.dumps({'state':work(args.run_id,resume=args.resume,batch=batch) if batch is not None else work(args.run_id,resume=args.resume,canary=True) if args.canary else work(args.run_id,resume=args.resume)}));return 0
    except Exception:
        print(json.dumps({'state':'stopped_on_error'}));return 1

if __name__=='__main__':raise SystemExit(main())




