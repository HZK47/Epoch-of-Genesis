"""Alternate bounded static-audit batches with source research without clearing owner stops.

Staged coordinator: a one-time quiescent handoff and independent review are required.
"""
from __future__ import annotations
import argparse, contextlib, hashlib, json, math, os, re, subprocess, sys, time, uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import modrinth_capture_queue as capture, nvidia_mcp as bridge, nvidia_source_bound_scheduler as scheduler
from nemotron_import_coordinator import require_project_path

STATE=ROOT/'.cache/agent/research-slice-coordinator'
JOURNAL=STATE/'journal.json';STOP=STATE/'stop.requested'
SOURCE=ROOT/'.cache/agent/modrinth-source-queue'; CANDIDATE=ROOT/'.cache/agent/modrinth-candidate-queue'
STATIC=ROOT/'.cache/agent/static-jar-evidence-pass'
PAUSES={'capture':SOURCE/'slice-stop.requested','candidate':CANDIDATE/'slice-stop.requested'}
OWNER={'capture':SOURCE/'stop.requested','candidate':CANDIDATE/'stop.requested','static':STATIC/'stop.requested'}
SCRIPTS={'capture':'modrinth_capture_queue.py','candidate':'modrinth_candidate_queue.py','supervisor':'modrinth_capture_supervisor.py'}
LOCKS={'capture':SOURCE/'worker.lock','candidate':CANDIDATE/'worker.lock','supervisor':SOURCE/'supervisor.lock','static':STATIC/'worker.lock'}
SOURCE_QUEUE=SOURCE/'queue.json'; STATIC_QUEUE=STATIC/'queue.json'
SCHEMA='eog-research-slices/v1'; ROLE_ORDER=('capture','candidate','supervisor')
POLL_SECONDS=3; DRAIN_SECONDS=900; STATIC_SECONDS=1800
BOOTSTRAP=("import os,runpy,sys;token=sys.stdin.buffer.read(1);token==b'X' or sys.exit(125);"
           "venv=sys.argv[1];target=sys.argv[2];sys.path.insert(0,os.path.join(venv,'Lib','site-packages'));"
           "sys.prefix=venv;sys.exec_prefix=venv;sys.argv=[target]+sys.argv[3:];runpy.run_path(target,run_name='__main__')")

def safe(path):require_project_path(path);return path

def read(path,limit=4*1024*1024):
 path=safe(path)
 with path.open('rb') as f:data=f.read(limit+1)
 if len(data)>limit:raise ValueError('metadata_oversized')
 return data

def digest(path):return hashlib.sha256(read(path,16*1024*1024)).hexdigest()

def atomic_checked(path,value):
 path=safe(path);original=read(path,65536) if path.exists() else None
 for attempt in range(3):
  try:capture.atomic(path,value);return
  except PermissionError as exc:
   if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32,33) or attempt==2:raise
   time.sleep((.1,.25)[attempt])
   current=read(path,65536) if path.exists() else None
   if current!=original:raise ValueError('checkpoint_changed_during_retry') from None

def strict_json(data):
 def pairs(values):
  out={}
  for key,value in values:
   if key in out:raise ValueError('duplicate_json_key')
   out[key]=value
  return out
 def invalid_constant(_):raise ValueError('nonfinite_json_number')
 return json.loads(data,object_pairs_hook=pairs,parse_constant=invalid_constant)
def save(state):
 safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
 atomic_checked(JOURNAL,state)

def load():
 value=strict_json(read(JOURNAL,65536))
 expected={'schema','token','source_sha256','static_sha256','roles','phase','deadline','processes','launching','static_done','research_done','static_before','static_before_index','static_retry','blocked_reason','round'}
 if not isinstance(value,dict) or set(value) not in (expected,expected|{'drain_started'},expected|{'drain_started','producers_drained'}) or value.get('schema')!=SCHEMA:raise ValueError('invalid_journal')
 if 'producers_drained' in value and (value.get('phase')!='draining' or value['producers_drained'] is not True):raise ValueError('invalid_drained_state')
 if 'drain_started' in value and (value.get('phase')!='draining' or not isinstance(value['drain_started'],(int,float)) or isinstance(value['drain_started'],bool) or not math.isfinite(value['drain_started']) or not 0<=value['drain_started']<=value['deadline']):raise ValueError('invalid_drain_origin')
 if not isinstance(value['token'],str) or not re.fullmatch(r'[a-f0-9]{32}',value['token']):raise ValueError('invalid_journal_token')
 if not isinstance(value['roles'],list) or not value['roles'] or len(set(value['roles']))!=len(value['roles']) or any(x not in ROLE_ORDER for x in value['roles']) or 'candidate' not in value['roles'] or not ({'capture','supervisor'} & set(value['roles'])):raise ValueError('invalid_roles')
 if value['phase'] not in ('research_start','research_launch','research','draining','static_start','static_launch','static','blocked','done'):raise ValueError('invalid_phase')
 if not isinstance(value['processes'],dict) or set(value['processes'])-set(ROLE_ORDER)-{'static'}:raise ValueError('invalid_processes')
 for v in value['processes'].values():
  if not isinstance(v,dict) or set(v)!={'pid','created'} or type(v['pid']) is not int or v['pid']<=0 or type(v['created']) is not int or v['created']<=0:raise ValueError('invalid_process_identity')
 if value['launching'] is not None and value['launching'] not in (*ROLE_ORDER,'static'):raise ValueError('invalid_launch_journal')
 if type(value['static_done']) is not bool or type(value['research_done']) is not bool or (value['static_before'] is not None and (not isinstance(value['static_before'],str) or not re.fullmatch(r'[a-f0-9]{64}',value['static_before']))) or (value['static_before_index'] is not None and (type(value['static_before_index']) is not int or value['static_before_index']<0)) or type(value['static_retry']) is not int or not 0<=value['static_retry']<=2 or type(value['round']) is not int or value['round']<0 or not isinstance(value['deadline'],(int,float)) or isinstance(value['deadline'],bool) or not math.isfinite(value['deadline']) or not 0<=value['deadline']<4102444800:raise ValueError('invalid_journal')
 reason=value['blocked_reason']
 if (value['phase']=='blocked' and (not isinstance(reason,str) or not re.fullmatch(r'[a-z_]{1,80}',reason))) or (value['phase']!='blocked' and reason is not None):raise ValueError('invalid_blocked_reason')
 for field in ('source_sha256','static_sha256'):
  if not isinstance(value[field],str) or not re.fullmatch(r'[a-f0-9]{64}',value[field]):raise ValueError('invalid_queue_identity')
 return value

def verify_queues(state):
 if digest(SOURCE_QUEUE)!=state['source_sha256'] or digest(STATIC_QUEUE)!=state['static_sha256']:raise ValueError('queue_changed')

def owned_marker(token):return {'schema':'eog-research-slice-pause/v1','token':token}

def set_pause(path,token):
 path=safe(path)
 if path.exists():
  if strict_json(read(path,4096))!=owned_marker(token):raise ValueError('foreign_slice_pause')
 else:atomic_checked(path,owned_marker(token))

def clear_pause(path,token):
 path=safe(path)
 if path.exists():
  if strict_json(read(path,4096))!=owned_marker(token):raise ValueError('foreign_slice_pause')
  path.unlink()

def windows_argv(command):
 if os.name!='nt' or not isinstance(command,str) or not command.strip():raise ValueError('process_commandline_unavailable')
 import ctypes
 from ctypes import wintypes
 shell=ctypes.WinDLL('shell32',use_last_error=True);kernel=ctypes.WinDLL('kernel32',use_last_error=True)
 shell.CommandLineToArgvW.argtypes=[wintypes.LPCWSTR,ctypes.POINTER(ctypes.c_int)];shell.CommandLineToArgvW.restype=ctypes.POINTER(wintypes.LPWSTR)
 kernel.LocalFree.argtypes=[ctypes.c_void_p];kernel.LocalFree.restype=ctypes.c_void_p
 argc=ctypes.c_int();args=shell.CommandLineToArgvW(command,ctypes.byref(argc))
 if not args:raise ValueError('process_commandline_unavailable')
 try:return [args[i] for i in range(argc.value)]
 finally:kernel.LocalFree(args)

def classify_process(executable,argv):
 """Adopt only exact project worker scripts and the known gated bootstrap."""
 if not isinstance(executable,str) or not isinstance(argv,list) or not argv:raise ValueError('process_identity_unavailable')
 for value in (executable,argv[0]):
  path=Path(value)
  if not path.is_absolute() or path.name.lower()!='python.exe' or not path.resolve(strict=False).is_relative_to((ROOT/'.tools').resolve(strict=False)):raise ValueError('untrusted_python_process')
 rest=argv[1:]
 while rest and rest[0] in ('-I','-S','-B','-u','-E','-s'):rest=rest[1:]
 if not rest:raise ValueError('ambiguous_producer_command')
 if rest[0]=='-c':
  if len(rest)<5 or rest[1]!=BOOTSTRAP:raise ValueError('ambiguous_producer_command')
  venv=Path(rest[2]);target=Path(rest[3]);arguments=rest[4:]
  if not venv.is_absolute() or not venv.resolve(strict=False).is_relative_to((ROOT/'.tools').resolve(strict=False)):raise ValueError('untrusted_python_process')
 else:target=Path(rest[0]);arguments=rest[1:]
 if not target.is_absolute():raise ValueError('ambiguous_producer_command')
 matching=[role for role,name in SCRIPTS.items() if target.resolve(strict=False)==(ROOT/'tools/agent'/name).resolve(strict=False)]
 if len(matching)!=1:raise ValueError('untrusted_producer_path')
 role=matching[0];allowed=(['--work'],) if role=='supervisor' else (['--work'],['--resume'])
 if arguments not in allowed:raise ValueError('ambiguous_producer_command')
 return role

def inventory_roles():
 """Parse matched process arguments privately; return only role, PID and parent."""
 script=("$ErrorActionPreference='Stop';[Console]::OutputEncoding=[Text.UTF8Encoding]::new(); $out=@(); foreach($p in Get-CimInstance Win32_Process) { "
         "if($p.Name -ne 'python.exe'){continue}; if([string]::IsNullOrWhiteSpace($p.CommandLine)){throw 'unknown_python_process'}; "
         "if($p.CommandLine -match 'modrinth_capture_queue[.]py|modrinth_candidate_queue[.]py|modrinth_capture_supervisor[.]py|static_jar_batch[.]py|snapshot_jar_audit[.]py') "
         "{$out+=@{command=[string]$p.CommandLine;exe=[string]$p.ExecutablePath;pid=[int]$p.ProcessId;parent=[int]$p.ParentProcessId}} }; "
         "[Console]::Out.Write((ConvertTo-Json -Compress -InputObject @($out)))")
 result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],cwd=ROOT,capture_output=True,timeout=20,check=True,text=True,encoding='utf8')
 value=strict_json(result.stdout)
 if not isinstance(value,list):raise ValueError('process_inventory_invalid')
 output=[]
 for row in value:
  if not isinstance(row,dict) or set(row)!={'command','exe','pid','parent'} or type(row['pid']) is not int or row['pid']<=0 or type(row['parent']) is not int or row['parent']<0:raise ValueError('process_inventory_invalid')
  argv=windows_argv(row['command'])
  if any('static_jar_batch.py' in str(arg).lower() or 'snapshot_jar_audit.py' in str(arg).lower() for arg in argv):role='static'
  else:role=classify_process(row['exe'],argv)
  output.append({'role':role,'pid':row['pid'],'parent':row['parent']})
 return output
def live_identity(pid):
 if os.name!='nt' or type(pid) is not int or pid<=0:raise ValueError('process_identity_unavailable')
 import ctypes
 from ctypes import wintypes
 kernel=ctypes.WinDLL('kernel32',use_last_error=True)
 kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
 kernel.CloseHandle.argtypes=[wintypes.HANDLE]
 handle=kernel.OpenProcess(0x100000|0x1000,False,pid)
 if not handle:raise ValueError('process_identity_unavailable')
 try:created=scheduler._creation_time(handle)
 finally:kernel.CloseHandle(handle)
 identity={'pid':pid,'created':created}
 if process_dead(identity):raise ValueError('process_exited_during_adoption')
 return identity

def adopt_roles(roles,inventory):
 if any(row['role']=='static' for row in inventory):raise ValueError('static_already_running')
 active={}
 for role in ROLE_ORDER:
  rows=[row for row in inventory if row['role']==role]
  if rows and role not in roles:raise ValueError('unmanaged_producer_running')
  if not rows:continue
  pids={row['pid'] for row in rows}
  if len(pids)!=len(rows) or len(rows)>3:raise ValueError('ambiguous_producer_tree')
  roots=[row for row in rows if row['parent'] not in pids]
  parents={row['parent'] for row in rows}
  leaves=[row for row in rows if row['pid'] not in parents]
  if len(roots)!=1 or len(leaves)!=1:raise ValueError('ambiguous_producer_tree')
  parents_by_pid={row['pid']:row['parent'] for row in rows}
  for pid in pids:
   seen=set();current=pid
   while current in pids:
    if current in seen:raise ValueError('ambiguous_producer_tree')
    seen.add(current);current=parents_by_pid[current]
   if roots[0]['pid'] not in seen:raise ValueError('ambiguous_producer_tree')
  active[role]=live_identity(leaves[0]['pid'])
 return active
RELATED_WORKER_PATTERN=(r'modrinth_[a-z0-9_]+[.]py|static_[a-z0-9_]+[.]py|snapshot_jar_audit[.]py'
 r'|nvidia_[a-z0-9_]+[.]py|nemotron_[a-z0-9_]+[.]py|nonmod_[a-z0-9_]+[.]py'
 r'|github_[a-z0-9_]+[.]py|resume_stable_handoff_000001[.]py|reconcile_stable_read_000001[.]py')

def no_matching_processes():
 # Command lines never leave this process; only a count is returned. Unknown
 # Python command lines and related project workers block phase admission.
 script=("$ErrorActionPreference='Stop'; $p=@(Get-CimInstance Win32_Process | "
         "Where-Object { $_.Name -eq 'python.exe' -and ([string]::IsNullOrWhiteSpace($_.CommandLine) -or "
         "$_.CommandLine -match '"+RELATED_WORKER_PATTERN+"') }); [Console]::Out.Write($p.Count)")
 result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],cwd=ROOT,capture_output=True,timeout=20,check=True,text=True)
 if not result.stdout.strip().isdigit():raise ValueError('process_inventory_unavailable')
 return int(result.stdout.strip())==0

def free_locks():
 with contextlib.ExitStack() as stack:
  try:
   for path in LOCKS.values():stack.enter_context(bridge.file_lock(safe(path),wait=0))
   return True
  except TimeoutError:return False

def static_child_clear():
 try:
  with bridge.file_lock(safe(scheduler.STATE/'global-scheduler.lock'),wait=0):
   return not scheduler.global_orphan_exists()
 except TimeoutError:return False

def process_dead(identity):return scheduler.original_process_dead(identity['pid'],identity['created'])

def process_state(identity):
 """Distinguish confirmed live, dead/reused and inaccessible identities."""
 if os.name!='nt':return 'unknown'
 import ctypes
 from ctypes import wintypes
 kernel=ctypes.WinDLL('kernel32',use_last_error=True)
 kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
 kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.WaitForSingleObject.argtypes=[wintypes.HANDLE,wintypes.DWORD];kernel.WaitForSingleObject.restype=wintypes.DWORD
 handle=kernel.OpenProcess(0x100000|0x1000,False,identity['pid'])
 if not handle:return 'dead' if ctypes.get_last_error()==87 else 'unknown'
 try:
  if scheduler._creation_time(handle)!=identity['created']:return 'dead'
  status=kernel.WaitForSingleObject(handle,0)
  return 'dead' if status==0 else 'live' if status==258 else 'unknown'
 except OSError:return 'unknown'
 finally:kernel.CloseHandle(handle)

def block(state,reason):
 state['phase']='blocked';state['blocked_reason']=reason;save(state);return 'blocked'

def launch(state,role):
 # Durable intent precedes spawn; a crash before PID persistence blocks rather
 # than guessing whether a new worker was launched. Private stdin gates work.
 state['launching']=role;save(state)
 temp=safe(ROOT/'.tmp');temp.mkdir(parents=True,exist_ok=True)
 venv=Path(sys.prefix).resolve();base=Path(getattr(sys,'_base_executable','')).resolve()
 if not venv.is_relative_to(ROOT) or not (venv/'pyvenv.cfg').is_file():raise ValueError('project_python_required')
 safe(base);safe(venv)
 if role=='static':
  target=ROOT/'tools/agent/run_bounded.py'
  inner=ROOT/'tools/agent/static_jar_batch.py'
  args=['--seconds',str(STATIC_SECONDS),'--',sys.executable,'-I','-B',str(inner),'--batch','--batch-size','8']
 else:target=ROOT/'tools/agent'/SCRIPTS[role];args=['--work']
 safe(target)
 helper=BOOTSTRAP
 logs=safe(STATE/'logs');logs.mkdir(parents=True,exist_ok=True)
 log=safe(logs/(role+'-'+uuid.uuid4().hex+'.log'))
 env=os.environ.copy()
 for key in ('PYTHONHOME','PYTHONPATH','PYTHONUSERBASE','PYTHONPYCACHEPREFIX'):env.pop(key,None)
 env.update(TEMP=str(temp),TMP=str(temp),TMPDIR=str(temp),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
 with log.open('xb') as out:
  proc=subprocess.Popen([str(base),'-I','-S','-u','-c',helper,str(venv),str(target),*args],cwd=ROOT,env=env,stdin=subprocess.PIPE,stdout=out,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
 try:
  pid,created=scheduler.process_identity(proc)
  state['processes'][role]={'pid':pid,'created':created};state['launching']=None;save(state)
  proc.stdin.write(b'X');proc.stdin.close()
 except BaseException:
  if proc.poll() is None:proc.kill();proc.wait(timeout=10)
  raise

def checkpoint(path,terminal,drain_started):
 data=strict_json(read(path,65536));status=data.get('status') if isinstance(data,dict) else None
 if status in terminal:return True
 return status=='stopped' and path.stat().st_mtime_ns>=int(drain_started*1_000_000_000)

def source_complete(state):
 path=SOURCE/'progress.json'
 if not path.exists() or path.stat().st_mtime_ns<SOURCE_QUEUE.stat().st_mtime_ns:return False
 return strict_json(read(path,65536)).get('status')=='queue_exhausted'

def candidate_binding_current(state):
 binding=CANDIDATE/'binding.json'
 if not binding.exists():return False
 value=strict_json(read(binding,65536))
 if value!={'schema':'eog-capture-binding/v1','queue_sha256':state['source_sha256'],'queue_mtime_ns':SOURCE_QUEUE.stat().st_mtime_ns}:raise ValueError('candidate_binding_changed')
 return True

def candidate_terminal_after_source(state,status):
 """Accept only a stable terminal candidate checkpoint newer than the source."""
 source=SOURCE/'progress.json';candidate=CANDIDATE/'progress.json'
 try:
  before_queue=SOURCE_QUEUE.stat();before_source=source.stat();before_candidate=candidate.stat()
  source_data=strict_json(read(source,65536));candidate_data=strict_json(read(candidate,65536))
  after_queue=SOURCE_QUEUE.stat();after_source=source.stat();after_candidate=candidate.stat()
 except FileNotFoundError:return False
 stamp=lambda st:(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
 if any(stamp(x)!=stamp(y) for x,y in ((before_queue,after_queue),(before_source,after_source),(before_candidate,after_candidate))):return False
 if not isinstance(source_data,dict) or not isinstance(candidate_data,dict):raise ValueError('candidate_or_source_progress_invalid')
 if source_data.get('status')!='queue_exhausted' or candidate_data.get('status')!=status:return False
 if before_source.st_mtime_ns<before_queue.st_mtime_ns or before_candidate.st_mtime_ns<=before_source.st_mtime_ns:return False
 return candidate_binding_current(state)

def candidate_complete(state):
 return candidate_terminal_after_source(state,'capture_exited_final_scan_complete')

def static_position(state):
 queue=strict_json(read(STATIC_QUEUE,16*1024*1024))
 if not isinstance(queue,dict) or queue.get('schema')!='eog-static-evidence-queue/v1' or not isinstance(queue.get('items'),list):raise ValueError('static_queue_invalid')
 total=len(queue['items']);path=STATIC/'batch-checkpoint.json'
 if not path.exists():return 0,total
 value=strict_json(read(path,65536));expected={'schema','queue_sha256','next_index','audited','deferred','interrupted'}
 if (not isinstance(value,dict) or set(value)!=expected or value.get('schema')!='eog-static-batch/v1' or value.get('queue_sha256')!=state['static_sha256'] or
     any(type(value.get(k)) is not int or value[k]<0 for k in ('next_index','audited','deferred','interrupted')) or value['next_index']>total or
     sum(value[k] for k in ('audited','deferred','interrupted'))!=value['next_index']):raise ValueError('static_checkpoint_invalid')
 return value['next_index'],total
def prepare(roles):
 if JOURNAL.exists():raise ValueError('journal_already_exists')
 if not roles or len(set(roles))!=len(roles) or any(r not in ROLE_ORDER for r in roles) or 'candidate' not in roles or not ({'capture','supervisor'} & set(roles)):raise ValueError('invalid_roles')
 if any(p.exists() for p in PAUSES.values()) or any(OWNER[r].exists() for r in ('capture','candidate','static')):raise ValueError('owner_or_foreign_stop_present')
 inventory=inventory_roles();active=adopt_roles(roles,inventory)
 if active:raise ValueError('active_worker_adoption_not_supported')
 if not no_matching_processes() or not free_locks() or not static_child_clear():raise ValueError('initial_workers_or_orphans_present')
 state={'schema':SCHEMA,'token':uuid.uuid4().hex,'source_sha256':digest(SOURCE_QUEUE),'static_sha256':digest(STATIC_QUEUE),
        'roles':[r for r in ROLE_ORDER if r in roles],'phase':'research' if active else 'research_start','deadline':time.time()+600 if active else 0,'processes':active,'launching':None,'static_done':False,'research_done':False,'static_before':None,'static_before_index':None,'static_retry':0,'blocked_reason':None,'round':0}
 save(state);return state

def step(state,now=None):
 now=time.time() if now is None else now
 verify_queues(state)
 if state['launching'] is not None:raise ValueError('ambiguous_launch_requires_reconciliation')
 phase=state['phase']
 if phase=='research_start':
  if not no_matching_processes() or not free_locks() or not static_child_clear():return 'waiting_for_quiescence'
  for path in PAUSES.values():clear_pause(path,state['token'])
  state['processes']={};state['round']+=1;state['phase']='research_launch';save(state);return 'research_launching'
 if phase=='research_launch':
  source_done=source_complete(state);candidate_done=candidate_complete(state)
  for role in state['roles']:
   complete=(source_done if role in ('capture','supervisor') else candidate_done)
   if not complete and role not in state['processes'] and not OWNER['capture' if role=='supervisor' else role].exists():launch(state,role)
  if source_done and candidate_done:
   state['research_done']=True;state['phase']='done' if state['static_done'] else 'static_start';save(state)
   return 'done' if state['static_done'] else 'research_complete'
  state['deadline']=now+600;state['phase']='research';save(state);return 'research_started'
 if phase=='research':
  if state['static_done']:
   source_done=source_complete(state);candidate_done=candidate_complete(state)
   if source_done and candidate_done:state['research_done']=True;state['phase']='done';save(state);return 'done'
   for role in state['roles']:
    complete=source_done if role in ('capture','supervisor') else candidate_done
    if complete:continue
    owner='capture' if role=='supervisor' else role
    if OWNER[owner].exists():return block(state,'owner_stop_'+owner)
    identity=state['processes'].get(role)
    if identity is None:return block(state,'producer_not_running_'+role)
    observed=process_state(identity)
    if observed=='dead':return block(state,'producer_exited_'+role)
    if observed!='live':return block(state,'producer_liveness_unknown_'+role)
   if now>=state['deadline']:
    paths=[SOURCE/'progress.json'] if not source_done else []
    if not candidate_done:paths.append(CANDIDATE/'progress.json')
    if not any(path.exists() and path.stat().st_mtime_ns>=int((now-900)*1_000_000_000) for path in paths):return block(state,'producer_checkpoints_stale')
    state['deadline']=now+600;save(state)
   return 'research_running'
  if now<state['deadline']-660:raise ValueError('clock_regressed')
  if now<state['deadline']:return 'research_running'
  state['phase']='draining';state['deadline']=now+DRAIN_SECONDS;save(state)
  for path in PAUSES.values():set_pause(path,state['token'])
  return 'draining'
 if phase=='draining':
  drain_started=state.get('drain_started',state['deadline']-DRAIN_SECONDS)
  if now<drain_started-60:raise ValueError('clock_regressed')
  for path in PAUSES.values():set_pause(path,state['token'])
  confirmed=state.get('producers_drained',False)
  if not confirmed and now>state['deadline']:raise ValueError('producer_drain_timeout')
  if any(not process_dead(v) for k,v in state['processes'].items() if k!='static'):
   if confirmed:raise ValueError('drained_producer_identity_unverified')
   return 'draining'
  capture_path=SOURCE/'progress.json';candidate_path=CANDIDATE/'progress.json'
  capture_ok=('capture' not in state['processes'] and 'supervisor' not in state['processes']) or (capture_path.exists() and (checkpoint(capture_path,(),drain_started) or source_complete(state)))
  candidate_ok='candidate' not in state['processes'] or (candidate_path.exists() and candidate_binding_current(state) and (checkpoint(candidate_path,(),drain_started) or candidate_complete(state)))
  if not capture_ok or not candidate_ok:
   # A producer's recorded parent may have exited while its child still writes
   # the stopped checkpoint. Do not mistake that transient for drained work.
   if not confirmed and not no_matching_processes():return 'draining'
   raise ValueError('capture_checkpoint_unverified' if not capture_ok else 'candidate_checkpoint_unverified')
  if not confirmed:
   # Durable producer completion has its own deadline. Admission to the shared
   # static phase can wait longer; every poll rechecks identities and freshness.
   state['drain_started']=drain_started;state['producers_drained']=True;save(state)
  if not no_matching_processes() or not free_locks() or not static_child_clear():return 'waiting_for_phase_admission'
  state.pop('drain_started',None);state.pop('producers_drained',None);state['phase']='static_start';save(state);return 'drained'
 if phase=='static_start':
  if OWNER['static'].exists():raise ValueError('static_owner_stop_present')
  if not no_matching_processes() or not free_locks() or not static_child_clear():return 'waiting_for_quiescence'
  path=STATIC/'batch-checkpoint.json';state['static_before']=digest(path) if path.exists() else None;state['static_before_index'],_=static_position(state);state['static_retry']=0
  state['phase']='static_launch';save(state);return 'static_launching'
 if phase=='static_launch':
  if OWNER['static'].exists():raise ValueError('static_owner_stop_present')
  if 'static' not in state['processes']:
   if not no_matching_processes() or not free_locks() or not static_child_clear():return 'waiting_for_quiescence'
   state['deadline']=now+STATIC_SECONDS+60;save(state);launch(state,'static')
  state['phase']='static';save(state);return 'static_started'
 if phase=='static':
  if now<state['deadline']-STATIC_SECONDS-120:raise ValueError('clock_regressed')
  proc=state['processes'].get('static')
  if not proc:raise ValueError('static_identity_missing')
  if not process_dead(proc):
   if now>state['deadline']:raise ValueError('static_deadline_unverified')
   return 'static_running'
  if not no_matching_processes() or not free_locks() or not static_child_clear():return 'static_draining'
  progress_path=STATIC/'progress.json';progress=strict_json(read(progress_path,65536));status=progress.get('state') if isinstance(progress,dict) else None
  if (not isinstance(progress,dict) or progress.get('queue_sha256')!=state['static_sha256'] or
      progress_path.stat().st_mtime_ns<int((state['deadline']-STATIC_SECONDS-60)*1_000_000_000)):raise ValueError('static_checkpoint_unverified')
  if status=='waiting_for_phase_locks':
   path=STATIC/'batch-checkpoint.json';current=digest(path) if path.exists() else None
   if current!=state['static_before'] or (STATIC/'progress.json').stat().st_mtime_ns<int((state['deadline']-STATIC_SECONDS-60)*1_000_000_000):raise ValueError('static_checkpoint_unverified')
   if state['static_retry']>=2:raise ValueError('static_phase_retry_exhausted')
   state['static_retry']+=1;state['processes'].pop('static',None);state['phase']='static_launch';save(state);return 'static_retry_pending'
  if status not in ('batch_complete','queue_exhausted'):raise ValueError('static_checkpoint_unverified')
  current,total=static_position(state);before=state['static_before_index']
  if type(before) is not int or current<before or (status=='batch_complete' and not before<current<total) or (status=='queue_exhausted' and current!=total):raise ValueError('static_checkpoint_unverified')
  state['static_done']=(status=='queue_exhausted');state['static_before']=None;state['static_before_index']=None;state['static_retry']=0;state['processes']={};state['phase']=('done' if state['static_done'] and state['research_done'] else 'static_start' if state['research_done'] else 'research_start');save(state);return 'static_finished'
 if phase=='blocked':return 'blocked'
 if phase=='done':return 'done'
 raise ValueError('invalid_phase')

def extend_paused_drain(expected_journal,expected_stop,now=None):
 """Extend a stopped coordinator's drain while retaining its original freshness bound.

 Caller holds the coordinator's control and worker locks. No marker, process,
 source checkpoint, or shared phase lock is changed by this operation.
 """
 if any(not isinstance(x,str) or not re.fullmatch(r'[a-f0-9]{64}',x) for x in (expected_journal,expected_stop)):raise ValueError('expected_hash_invalid')
 if not STOP.exists() or digest(STOP)!=expected_stop or strict_json(read(STOP,4096))!={'requested':True}:raise ValueError('coordinator_stop_mismatch')
 if digest(JOURNAL)!=expected_journal:raise ValueError('journal_changed')
 state=load()
 if state['phase']!='draining' or state['launching'] is not None or 'static' in state['processes']:raise ValueError('not_paused_in_drain')
 if any(path.exists() for path in OWNER.values()):raise ValueError('owner_stop_present')
 for path in PAUSES.values():
  if not path.exists() or strict_json(read(path,4096))!=owned_marker(state['token']):raise ValueError('pause_ownership_unverified')
 verify_queues(state)
 now=time.time() if now is None else now
 if not isinstance(now,(int,float)) or isinstance(now,bool) or not math.isfinite(now) or not 0<=now<4102444800-DRAIN_SECONDS:raise ValueError('invalid_time')
 origin=state.get('drain_started',state['deadline']-DRAIN_SECONDS)
 if now<origin-60:raise ValueError('clock_regressed')
 new_deadline=now+DRAIN_SECONDS
 if new_deadline<=state['deadline']:raise ValueError('extension_not_needed')
 if digest(JOURNAL)!=expected_journal or digest(STOP)!=expected_stop:raise ValueError('recovery_inputs_changed')
 state['drain_started']=origin;state['deadline']=new_deadline;save(state)
 return {'status':'drain_extended','original_drain_started':origin,'deadline':new_deadline,'coordinator_stop_preserved':True}

def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
 for flag in ('prepare','work','status','stop','resume','extend-drain'):g.add_argument('--'+flag,action='store_true')
 p.add_argument('--roles',nargs='*',choices=ROLE_ORDER);p.add_argument('--expected-journal-sha256');p.add_argument('--expected-stop-sha256');a=p.parse_args()
 safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
 if a.status:print(json.dumps(load()));return 0
 if a.stop:
  with bridge.file_lock(safe(STATE/'control.lock'),wait=30):atomic_checked(STOP,{'requested':True})
  print('stop_requested');return 0
 with bridge.file_lock(safe(STATE/'control.lock'),wait=0):
  with bridge.file_lock(safe(STATE/'worker.lock'),wait=0):
   if a.prepare:print(json.dumps(prepare(a.roles)));return 0
   if a.extend_drain:print(json.dumps(extend_paused_drain(a.expected_journal_sha256,a.expected_stop_sha256)));return 0
   if a.resume:STOP.unlink(missing_ok=True)
 if STOP.exists():print('stopped');return 0
 with bridge.file_lock(safe(STATE/'worker.lock'),wait=0):
  state=load()
  while not STOP.exists():
   result=step(state)
   if result=='done':print('done');return 0
   if result=='blocked':print('blocked');return 2
   time.sleep(POLL_SECONDS)
 print('stopped');return 0
if __name__=='__main__':raise SystemExit(main())