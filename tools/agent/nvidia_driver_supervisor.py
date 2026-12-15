"""Finite supervisor for the reviewed NVIDIA batch driver; no provider calls here."""
from __future__ import annotations
import argparse,hashlib,json,os,re,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import nvidia_batch_driver as driver
import nvidia_mcp as bridge
import nvidia_review_process as jobs
import nvidia_source_bound_scheduler as scheduler

STATE=ROOT/'.cache/agent/nvidia-driver-supervisor';JOURNAL=STATE/'journal.json';STOP=STATE/'stop.requested';CONTROL=STATE/'control.lock';WORKER=STATE/'worker.lock'
TARGET=ROOT/'tools/agent/nvidia_batch_driver.py';EXPECTED='fc2abb029a57b5c28b96e558c5cec376737c91cd3cfe2ddcca819624ba1f62c0'
SCHEMA='eog-nvidia-driver-supervisor/v1';MAX_CYCLES=100;MAX_SECONDS=86400;CHILD_SECONDS=10800;MAX_OUTPUT=4096
class Blocked(Exception):pass

def safe(p):driver.require_project_path(p);return p
def read(path):
 with safe(path).open('rb') as f:data=f.read(65537)
 if len(data)>65536:raise Blocked('journal_invalid')
 try:return scheduler.parse(data)
 except (ValueError,TypeError):raise Blocked('journal_invalid') from None

def save(value):scheduler.atomic(safe(JOURNAL),value)
def load():
 if not JOURNAL.exists():return {'schema':SCHEMA,'sequence':0,'pending':None,'state':'ready','last':None}
 j=read(JOURNAL)
 if not isinstance(j,dict) or set(j)!={'schema','sequence','pending','state','last'} or j['schema']!=SCHEMA or type(j['sequence']) is not int or not 0<=j['sequence']<=2**53 or j['state'] not in ('ready','running','stopped','blocked','reconciliation_required','budget_reached'):raise Blocked('journal_invalid')
 p=j['pending']
 if p is not None and (not isinstance(p,dict) or set(p)!={'sequence','pid','created','completed_before'} or p['sequence']!=j['sequence'] or type(p['completed_before']) is not int or p['completed_before']<0 or ((p['pid'] is None)!=(p['created'] is None)) or (p['pid'] is not None and (type(p['pid']) is not int or p['pid']<=0 or type(p['created']) is not int or p['created']<=0))):raise Blocked('journal_invalid')
 if j['last'] is not None and (not isinstance(j['last'],dict) or set(j['last'])!={'sequence','driver_state','completed_after'} or type(j['last']['sequence']) is not int or not 1<=j['last']['sequence']<=j['sequence'] or j['last']['driver_state'] not in ('budget_reached','stopped') or type(j['last']['completed_after']) is not int or j['last']['completed_after']<0):raise Blocked('journal_invalid')
 return j

def check_driver():
 path=safe(TARGET)
 if path.is_symlink() or not path.is_file() or Path(driver.__file__).resolve()!=path.resolve() or hashlib.sha256(path.read_bytes()).hexdigest()!=EXPECTED:raise Blocked('driver_revision_unreviewed')
 driver.verify_scheduler()

def driver_snapshot():
 j=driver.load()
 if driver.STOP.exists() or j.get('state') in ('stopped','stop_requested','blocked'):raise Blocked('driver_stopped_or_blocked')
 if j.get('active') is not None or j.get('state')=='working':raise Blocked('driver_claim_requires_reconciliation')
 completed=j.get('completed_batches')
 if type(completed) is not int or completed<0:raise Blocked('driver_checkpoint_invalid')
 return completed

def run_child(state,timeout):
 """The child waits for a private pipe byte until its durable PID is saved."""
 base=safe(Path(getattr(sys,'_base_executable',None) or sys.executable));venv=safe(Path(sys.prefix));target=safe(TARGET);temp=safe(ROOT/'.tmp');temp.mkdir(exist_ok=True)
 if not (venv/'pyvenv.cfg').is_file():raise Blocked('project_venv_required')
 helper="import os,sys,hashlib; token=sys.stdin.buffer.read(1); token==b'X' or sys.exit(125); v=sys.argv[1]; target=sys.argv[2]; expected=sys.argv[3]; f=open(target,'rb'); raw=f.read(1048577); f.close(); len(raw)<=1048576 and hashlib.sha256(raw).hexdigest()==expected or sys.exit(126); sys.path.insert(0,os.path.join(v,'Lib','site-packages')); sys.prefix=v; sys.exec_prefix=v; sys.argv=[target,'--work','--max-batches','1']; ns={'__name__':'__main__','__file__':target,'__package__':None,'__cached__':None}; exec(compile(raw,target,'exec'),ns)"
 env=os.environ.copy()
 for key in ('PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','PYTHONPYCACHEPREFIX'):env.pop(key,None)
 env.update(TEMP=str(temp),TMP=str(temp),TMPDIR=str(temp),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
 import tempfile
 fd,name=tempfile.mkstemp(prefix='.driver-',suffix='.out',dir=STATE);out=os.fdopen(fd,'wb');job=jobs.Job();proc=None
 try:
  proc=subprocess.Popen([str(base),'-I','-S','-u','-c',helper,str(venv),str(target),EXPECTED],cwd=ROOT,env=env,stdin=subprocess.PIPE,stdout=out,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  job.assign(proc);pid,created=scheduler.process_identity(proc)
  if type(pid) is not int or pid<=0 or type(created) is not int or created<=0:raise Blocked('child_identity_unavailable')
  state['pending'].update(pid=pid,created=created);save(state)
  with bridge.file_lock(safe(CONTROL),wait=30):
   if STOP.exists():
    proc.stdin.close()
    return 0,'stopped_before_authorization'
   check_driver()  # Recheck the exact reviewed child before authorizing it.
   proc.stdin.write(b'X');proc.stdin.close()
  deadline=time.monotonic()+timeout
  while proc.poll() is None and time.monotonic()<deadline:
   if os.fstat(out.fileno()).st_size>MAX_OUTPUT:raise Blocked('child_output_limit')
   time.sleep(.2)
  if proc.poll() is None:raise Blocked('child_timeout')
  out.flush();size=os.fstat(out.fileno()).st_size
  if size>MAX_OUTPUT:raise Blocked('child_output_limit')
  out.close()
  with safe(Path(name)).open('rb') as f:raw=f.read(MAX_OUTPUT+1)
  try:result=json.loads(raw)
  except (ValueError,UnicodeError):raise Blocked('child_output_invalid') from None
  if not isinstance(result,dict) or set(result)!={'state'} or result['state'] not in ('budget_reached','stopped','blocked'):raise Blocked('child_output_invalid')
  return proc.returncode,result['state']
 finally:
  job.close()
  if proc is not None and proc.poll() is None:
   try:proc.wait(timeout=10)
   except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=10)
  if not out.closed:out.close()
  Path(name).unlink(missing_ok=True)

def supervise(max_cycles,max_seconds,launch=run_child,clock=time.monotonic):
 if type(max_cycles) is not int or not 1<=max_cycles<=MAX_CYCLES or type(max_seconds) is not int or not 1<=max_seconds<=MAX_SECONDS:raise Blocked('invalid_budget')
 check_driver();deadline=clock()+max_seconds
 for _ in range(max_cycles):
  with bridge.file_lock(safe(CONTROL),wait=30):
   j=load()
   if j['pending'] is not None:
    j['state']='reconciliation_required';save(j);return 'reconciliation_required'
   if STOP.exists():j['state']='stopped';save(j);return 'stopped'
   if j['state'] in ('blocked','stopped','reconciliation_required'):return j['state']
   if clock()>=deadline:j['state']='budget_reached';save(j);return 'budget_reached'
   try:check_driver();before=driver_snapshot()
   except (Blocked,driver.Blocked):j['state']='blocked';save(j);return 'blocked'
   if clock()>=deadline:j['state']='budget_reached';save(j);return 'budget_reached'
   j['sequence']+=1;j['pending']={'sequence':j['sequence'],'pid':None,'created':None,'completed_before':before};j['state']='running';save(j)
  try:
   timeout=min(CHILD_SECONDS,max(1,deadline-clock()));code,status=launch(j,timeout)
   if code==0 and status=='stopped_before_authorization':
    with bridge.file_lock(safe(CONTROL),wait=30):
     current=load()
     if current['pending']!=j['pending'] or not STOP.exists():raise Blocked('journal_changed')
     current['pending']=None;current['state']='stopped';save(current)
    return 'stopped'
   if code!=0 or status not in ('budget_reached','stopped'):raise Blocked('child_result_unverified')
   if status=='budget_reached':
    after=driver_snapshot()
    if after!=before+1:raise Blocked('driver_progress_unverified')
   else:
    stopped_driver=driver.load();after=stopped_driver.get('completed_batches')
    if stopped_driver.get('state')!='stopped' or not driver.STOP.exists() or type(after) is not int or after<before:raise Blocked('driver_progress_unverified')
  except (OSError,ValueError,RuntimeError,TypeError,KeyError,TimeoutError,Blocked,driver.Blocked):
   with bridge.file_lock(safe(CONTROL),wait=30):
    current=load();current['state']='reconciliation_required';save(current)
   return 'reconciliation_required'
  with bridge.file_lock(safe(CONTROL),wait=30):
   current=load()
   if current['pending']!=j['pending']:raise Blocked('journal_changed')
   current['pending']=None;current['last']={'sequence':current['sequence'],'driver_state':status,'completed_after':after};current['state']='stopped' if status=='stopped' or STOP.exists() else 'ready';save(current)
   if current['state']=='stopped':return 'stopped'
 with bridge.file_lock(safe(CONTROL),wait=30):
  j=load();j['state']='budget_reached';save(j)
 return 'budget_reached'

def stop():
 with bridge.file_lock(safe(CONTROL),wait=30):scheduler.atomic(safe(STOP),{'requested':True})

def resume():
 with bridge.file_lock(safe(WORKER),wait=0),bridge.file_lock(safe(CONTROL),wait=30):
  j=load()
  if j['pending'] is not None or j['state'] in ('blocked','reconciliation_required'):raise Blocked('reconciliation_required')
  driver_snapshot();STOP.unlink(missing_ok=True);j['state']='ready';save(j)

def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
 for mode in ('work','stop','resume','status'):g.add_argument('--'+mode,action='store_true')
 p.add_argument('--max-cycles',type=int,default=8);p.add_argument('--max-seconds',type=int,default=86400);a=p.parse_args()
 try:
  safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
  if a.status:print(json.dumps(load(),sort_keys=True));return 0
  if a.stop:stop();print('stop_requested');return 0
  if a.resume:check_driver();resume();print('resume_enabled');return 0
  with bridge.file_lock(safe(WORKER),wait=0):result=supervise(a.max_cycles,a.max_seconds)
  print(result);return 0 if result in ('budget_reached','stopped') else 2
 except (Blocked,OSError,ValueError,RuntimeError,TimeoutError,driver.Blocked):print('supervisor_blocked');return 2
if __name__=='__main__':raise SystemExit(main())
