"""Continue finite static-import passes until stopped or reconciliation is needed.

Never clears an owner stop request; ambiguous child state is never relaunched.
The queue and this supervisor perform no NVIDIA requests or network calls.
"""
from __future__ import annotations
import argparse, hashlib, os, re, secrets, subprocess, sys, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import static_import_queue as queue
import nvidia_mcp as bridge
import nvidia_review_process as jobs
import nvidia_source_bound_scheduler as scheduler

STATE=queue.STATE;JOURNAL=STATE/'supervisor-state.json';LOCK=STATE/'supervisor.lock'
WORKER=ROOT/'tools/agent/static_import_queue.py'
SCHEMA='eog-static-import-supervisor/v1';MAX_CYCLES=1000000;CHILD_SECONDS=5100;POLL_SECONDS=.5;COOLDOWN=30
TOKEN=re.compile(r'^[a-f0-9]{32}$')

def write(value):queue.atomic(JOURNAL,value)
def load():
 if not JOURNAL.exists():return {'schema':SCHEMA,'sequence':0,'pending':None,'last':None,'state':'new'}
 v=queue.parse(queue.read(JOURNAL,65536))
 if not isinstance(v,dict) or set(v)!={'schema','sequence','pending','last','state'} or v['schema']!=SCHEMA or type(v['sequence']) is not int or not 0<=v['sequence']<=2**53 or v['state'] not in ('new','running','ready','stopped','reconciliation_required','cycle_limit'):raise ValueError('journal_invalid')
 p=v['pending']
 if p is not None and (not isinstance(p,dict) or set(p)!={'sequence','token','pid','created'} or p['sequence']!=v['sequence'] or not isinstance(p['token'],str) or not TOKEN.fullmatch(p['token']) or ((p['pid'] is None)!=(p['created'] is None)) or (p['pid'] is not None and (type(p['pid']) is not int or p['pid']<=0 or type(p['created']) is not int or p['created']<=0))):raise ValueError('journal_pending_invalid')
 return v

def run_child(token,state):
 """Persist identity before authorizing a child in a kill-on-close Job."""
 base=queue.safe(Path(getattr(sys,'_base_executable',None) or sys.executable));venv=queue.safe(Path(sys.prefix));target=queue.safe(WORKER);temp=queue.safe(ROOT/'.tmp');temp.mkdir(exist_ok=True)
 if not (venv/'pyvenv.cfg').is_file():raise ValueError('project_venv_required')
 helper="import os,runpy,sys; token=sys.stdin.buffer.read(1); token==b'X' or sys.exit(125); v=sys.argv[1]; target=sys.argv[2]; sys.path.insert(0,os.path.join(v,'Lib','site-packages')); sys.prefix=v; sys.argv=sys.argv[2:]; runpy.run_path(target,run_name='__main__')"
 env=os.environ.copy()
 for key in ('PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','PYTHONPYCACHEPREFIX'):env.pop(key,None)
 env.update(TEMP=str(temp),TMP=str(temp),TMPDIR=str(temp),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
 job=jobs.Job();proc=None
 try:
  proc=subprocess.Popen([str(base),'-I','-S','-u','-c',helper,str(venv),str(target),'--work','--max-records','16','--watch-seconds','3600','--run-token',token],cwd=ROOT,env=env,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  job.assign(proc);pid,created=scheduler.process_identity(proc)
  if type(pid) is not int or pid<=0 or type(created) is not int or created<=0:raise RuntimeError('child_identity_unavailable')
  state['pending'].update(pid=pid,created=created);write(state)
  proc.stdin.write(b'X');proc.stdin.close();deadline=time.monotonic()+CHILD_SECONDS
  while proc.poll() is None and time.monotonic()<deadline:time.sleep(POLL_SECONDS)
  if proc.poll() is None:raise TimeoutError('child_deadline')
  return proc.returncode
 finally:
  job.close()
  if proc is not None and proc.poll() is None:
   try:proc.wait(timeout=10)
   except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=10)

def checkpoint(token):
 body=queue.parse(queue.read(queue.PROGRESS,65536))
 if not isinstance(body,dict) or body.get('run_token')!=token:raise ValueError('child_checkpoint_unbound')
 status=body.get('state')
 if status not in ('pass_finished','batch_limit_reached','watch_deadline','stopped','snapshot_retry_exhausted'):raise ValueError('child_checkpoint_unverified')
 if status=='snapshot_retry_exhausted' and (queue.ledger_read().get('pending') is not None or not queue.prior_child_dead()):raise ValueError('contention_claim_unverified')
 return status

def supervise(cycles=MAX_CYCLES,launch=run_child,sleep=time.sleep):
 if type(cycles) is not int or not 1<=cycles<=MAX_CYCLES:raise ValueError('invalid_cycle_limit')
 state=load()
 if state['pending'] is not None:
  state['state']='reconciliation_required';write(state);return 'reconciliation_required'
 for _ in range(cycles):
  if queue.STOP.exists():state['state']='stopped';write(state);return 'stopped'
  token=secrets.token_hex(16);state['sequence']+=1;state['pending']={'sequence':state['sequence'],'token':token,'pid':None,'created':None};state['state']='running';write(state)
  try:
   code=launch(token,state)
   result=checkpoint(token)
   if code!=0 and (code!=2 or result!='snapshot_retry_exhausted'):raise ValueError('child_exit_unverified')
  except (OSError,ValueError,RuntimeError,TypeError,KeyError,TimeoutError):
   state['state']='reconciliation_required';write(state);return 'reconciliation_required'
  state['pending']=None;state['last']={'token':token,'state':result};state['state']='ready';write(state)
  if result=='stopped' or queue.STOP.exists():state['state']='stopped';write(state);return 'stopped'
  if result in ('pass_finished','watch_deadline','snapshot_retry_exhausted'):
   until=time.monotonic()+COOLDOWN
   while time.monotonic()<until:
    if queue.STOP.exists():state['state']='stopped';write(state);return 'stopped'
    sleep(min(POLL_SECONDS,max(0,until-time.monotonic())))
 state['state']='cycle_limit';write(state);return 'cycle_limit'

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--work',action='store_true',required=True);p.add_argument('--max-cycles',type=int,default=MAX_CYCLES);a=p.parse_args()
 try:
  queue.safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
  with bridge.file_lock(queue.safe(LOCK),wait=1):result=supervise(a.max_cycles)
  print(result);return 0 if result in ('stopped','cycle_limit') else 2
 except (OSError,ValueError,RuntimeError,TypeError,KeyError,TimeoutError):print('supervisor_blocked');return 2
if __name__=='__main__':raise SystemExit(main())
