"""Finite circuit-breaker supervision for the existing Modrinth source queue.

No provider or model calls are made directly. A queue run is a finite child,
and the child's per-item deadlines remain authoritative. Never clears stop.
Interrupted launch bookkeeping fails closed, without launching a second child.
"""
from __future__ import annotations
import argparse, ctypes, hashlib, json, os, subprocess, sys, threading, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import modrinth_capture_queue as queue
import nvidia_mcp, run_bounded

STATE=ROOT/'.cache/agent/modrinth-source-queue'
WORKER=ROOT/'tools/agent/modrinth_capture_queue.py'
JOURNAL=STATE/'supervisor-state.json'
LOCK=STATE/'supervisor.lock'
WORKER_LOCK=STATE/'worker.lock'
STOP=STATE/'stop.requested'
PROGRESS=STATE/'progress.json'
QUEUE=STATE/'queue.json'
COOLDOWNS=(30,60,120)
MAX_LAUNCHES=1+len(COOLDOWNS)
MAX_QUEUE=16*1024*1024

def sha(data):return hashlib.sha256(data).hexdigest()
def read_bytes(path,limit):
    queue.safe(path)
    if not path.is_file() or path.stat().st_size>limit:raise ValueError('missing_or_oversize')
    with path.open('rb') as f:data=f.read(limit+1)
    if len(data)>limit:raise ValueError('missing_or_oversize')
    return data
def fingerprint(path,limit):return sha(read_bytes(path,limit)) if path.exists() else None
def queue_digest():
    raw=read_bytes(QUEUE,MAX_QUEUE);obj=json.loads(raw)
    queue.validate_queue(obj)
    return sha(raw)
def write(obj):queue.atomic(JOURNAL,obj)
def default_state(digest):
    return {'schema':'eog-modrinth-circuit-supervisor/v1','queue_sha256':digest,'launches':0,
            'pending':None,'not_before_epoch':None,'status':'new','last_checkpoint':None}
def validate(state,digest):
    if not isinstance(state,dict) or state.get('schema')!='eog-modrinth-circuit-supervisor/v1' or state.get('queue_sha256')!=digest:raise ValueError('supervisor_queue_changed')
    launches=state.get('launches');pending=state.get('pending');due=state.get('not_before_epoch')
    if type(launches) is not int or not 0<=launches<=MAX_LAUNCHES:raise ValueError('invalid_supervisor_state')
    if pending is not None and (not isinstance(pending,dict) or pending.get('sequence')!=launches or launches<1):raise ValueError('invalid_supervisor_state')
    if due is not None and (not isinstance(due,(int,float)) or isinstance(due,bool) or not 0<=due<4102444800):raise ValueError('invalid_supervisor_state')
    if type(state.get('external_pending',False)) is not bool or (state.get('status')=='waiting_external' and not state.get('external_pending')):raise ValueError('invalid_supervisor_state')
    if state.get('status') not in ('new','running','waiting_external','cooldown','stopped','completed','exhausted','interrupted','error'):raise ValueError('invalid_supervisor_state')
    return state
def load_or_init(digest):
    if JOURNAL.exists():return validate(queue.read_json(JOURNAL,65536),digest)
    state=default_state(digest);write(state);return state
def fresh_progress(before):
    raw=read_bytes(PROGRESS,65536);digest=sha(raw)
    if digest==before:raise ValueError('stale_child_checkpoint')
    body=json.loads(raw)
    if not isinstance(body,dict) or body.get('status') not in ('stopped','queue_exhausted','circuit_breaker'):raise ValueError('invalid_child_checkpoint')
    return body,digest
def wait_cooldown(state,now=time.time,sleep=time.sleep):
    while state['not_before_epoch'] is not None:
        if (STOP.exists() or (STATE / 'slice-stop.requested').exists()):return False
        if queue_digest()!=state['queue_sha256']:raise ValueError('supervisor_queue_changed')
        remaining=state['not_before_epoch']-now()
        if remaining<=0:return True
        sleep(min(.5,remaining))
    return True
def launch():
    return subprocess.Popen([sys.executable,str(WORKER),'--work'],stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE,stderr=subprocess.PIPE)

def worker_busy():
    try:
        with nvidia_mcp.file_lock(queue.safe(WORKER_LOCK),wait=0):return False
    except TimeoutError:return True

def wait_external(state,now=time.time,sleep=time.sleep):
    """Wait for the actual worker lock and adopt only a fresh terminal checkpoint."""
    if not state.get('external_pending',False):
        state['external_before_sha256']=fingerprint(PROGRESS,65536)
        state['external_pending']=True
        state['status']='waiting_external';write(state)
    while True:
        if (STOP.exists() or (STATE / 'slice-stop.requested').exists()):state['status']='stopped';write(state);return 'stopped'
        try:
            with nvidia_mcp.file_lock(queue.safe(WORKER_LOCK),wait=0):
                if queue_digest()!=state['queue_sha256']:raise ValueError('supervisor_queue_changed')
                progress,digest=fresh_progress(state.get('external_before_sha256'))
                if queue_digest()!=state['queue_sha256']:raise ValueError('supervisor_queue_changed')
                status=progress['status'];state['last_checkpoint']={'status':status,'progress_sha256':digest,'exit_code':None,'source':'external_worker_lock'}
                state.pop('external_before_sha256',None)
                state.pop('external_pending',None)
                if status=='queue_exhausted':state['status']='completed';write(state);return 'completed'
                if status=='stopped':state['status']='stopped';write(state);return 'stopped'
                if status=='circuit_breaker':
                    index=min(max(state['launches']-1,0),len(COOLDOWNS)-1)
                    state['not_before_epoch']=max(state.get('not_before_epoch') or 0,now()+COOLDOWNS[index])
                    state['status']='cooldown';write(state);return 'cooldown'
                raise ValueError('invalid_child_checkpoint')
        except TimeoutError:sleep(.5)

def collect_child(child,sleep=time.sleep):
    """Drain both trusted worker streams while running; kill the tree on overflow."""
    output=bytearray();errors=bytearray();overflow=threading.Event()
    def drain(pipe,dest,limit):
        try:
            while True:
                block=pipe.read(4096)
                if not block:return
                remain=limit-len(dest);dest.extend(block[:remain])
                if len(block)>remain:overflow.set();return
        except OSError:return
    threads=[threading.Thread(target=drain,args=(child.stdout,output,128),daemon=True),
             threading.Thread(target=drain,args=(child.stderr,errors,512),daemon=True)]
    for thread in threads:thread.start()
    while child.poll() is None and not overflow.is_set():sleep(.1)
    if overflow.is_set():run_bounded.stop_tree(child)
    for thread in threads:thread.join(timeout=2)
    if os.name=='nt':
        kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        kernel.OpenThread.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];kernel.OpenThread.restype=ctypes.c_void_p
        kernel.CancelSynchronousIo.argtypes=[ctypes.c_void_p];kernel.CloseHandle.argtypes=[ctypes.c_void_p]
        for thread in threads:
            if thread.is_alive():
                handle=kernel.OpenThread(1,False,thread.native_id)
                if handle:kernel.CancelSynchronousIo(handle);kernel.CloseHandle(handle)
                thread.join(timeout=2)
    for pipe,thread in zip((child.stdout,child.stderr),threads):
        if not thread.is_alive():pipe.close()
    if overflow.is_set() or any(t.is_alive() for t in threads):raise ValueError('child_output_limit')
    return bytes(output),bytes(errors)
def supervise(start=launch,now=time.time,sleep=time.sleep):
    digest=queue_digest();state=load_or_init(digest)
    if state['pending'] is not None:
        # The old parent may have died before recording or observing the child.
        # The child could still run; never assume it exited or launch a duplicate.
        state['status']='interrupted';write(state);return 'interrupted_unverified_child'
    if state['status'] in ('completed','exhausted','error'):return state['status']
    while True:
        if (STOP.exists() or (STATE / 'slice-stop.requested').exists()):state['status']='stopped';write(state);return 'stopped'
        if state.get('external_pending',False) or worker_busy():
            try:adopted=wait_external(state,now,sleep)
            except (OSError,ValueError,TypeError,json.JSONDecodeError):state['status']='error';write(state);return 'external_checkpoint_unverified'
            if adopted!='cooldown':return adopted
        if state['launches']>=MAX_LAUNCHES:
            state['status']='exhausted';write(state);return 'exhausted'
        if not wait_cooldown(state,now,sleep):state['status']='stopped';write(state);return 'stopped'
        if queue_digest()!=digest:raise ValueError('supervisor_queue_changed')
        before=fingerprint(PROGRESS,65536)
        state['launches']+=1
        state['pending']={'sequence':state['launches'],'prior_progress_sha256':before}
        state['not_before_epoch']=None;state['status']='running';write(state)
        if (STOP.exists() or (STATE / 'slice-stop.requested').exists()):
            state['pending']=None;state['status']='stopped';write(state);return 'stopped'
        try:child=start()
        except (OSError,ValueError):
            state['pending']=None;state['status']='error';write(state);return 'child_start_failed'
        try:output,errors=collect_child(child,sleep)
        except (OSError,ValueError,TypeError):
            state['pending']=None;state['status']='error';write(state);return 'child_output_limit'
        code=child.returncode
        if queue_digest()!=digest:raise ValueError('supervisor_queue_changed')
        lock_error=b'Queue deferred: Timed out waiting for a NVIDIA request slot.'
        if code==2 and not output.strip() and errors.strip()==lock_error:
            # The exact queue CLI diagnostic proves its worker-lock acquisition
            # failed before work began. Refund only this unstarted launch.
            state['pending']=None;state['launches']-=1;state['status']='new';write(state)
            try:adopted=wait_external(state,now,sleep)
            except (OSError,ValueError,TypeError,json.JSONDecodeError):state['status']='error';write(state);return 'external_checkpoint_unverified'
            if adopted!='cooldown':return adopted
            continue
        try:
            output=output.decode('ascii').strip()
            progress,after=fresh_progress(before)
            if output!=progress['status']:raise ValueError('child_checkpoint_mismatch')
        except (OSError,ValueError,TypeError,UnicodeError,json.JSONDecodeError):
            state['pending']=None;state['status']='error';write(state);return 'child_exit_without_fresh_checkpoint'
        status=progress['status'];state['pending']=None
        state['last_checkpoint']={'status':status,'progress_sha256':after,'exit_code':code}
        # Preserve the cooldown even if the owner stops just as the child
        # reports a circuit break; resuming must not bypass the backoff.
        if status=='circuit_breaker' and code==2 and state['launches']<MAX_LAUNCHES:
            state['not_before_epoch']=now()+COOLDOWNS[state['launches']-1]
        if (STOP.exists() or (STATE / 'slice-stop.requested').exists()) or (status=='stopped' and code==0):state['status']='stopped';write(state);return 'stopped'
        if status=='queue_exhausted' and code==0:state['status']='completed';write(state);return 'completed'
        if status!='circuit_breaker' or code!=2:state['status']='error';write(state);return 'child_exit_mismatch'
        if state['launches']>=MAX_LAUNCHES:state['status']='exhausted';write(state);return 'exhausted'
        state['status']='cooldown';write(state)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',action='store_true',required=True);p.parse_args()
    try:
        queue.safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
        with nvidia_mcp.file_lock(queue.safe(LOCK),wait=1):result=supervise()
        print(json.dumps({'status':result},sort_keys=True))
        return 0 if result in ('completed','stopped') else 2
    except (OSError,ValueError,TypeError,KeyError,TimeoutError) as exc:
        reason=str(exc) if isinstance(exc,ValueError) and str(exc).replace('_','').isalnum() else 'supervisor_error'
        print(json.dumps({'status':'deferred','reason':reason},sort_keys=True));return 2
if __name__=='__main__':raise SystemExit(main())
