"""Quarantine one operator-attested ambiguous static-import timeout.

No JARs or model output are read. The recorded stage label is historical,
mutable evidence, not proof of the actual failure point. STOP is retained.
Historical code loading and removed outputs cannot be cryptographically proven.
"""
from __future__ import annotations
import argparse,contextlib,hashlib,json,os,re,stat,subprocess,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import static_import_queue as q
import static_import_supervisor as supervisor
import nemotron_import as importer
import mod_index
import nvidia_mcp as bridge
import nvidia_source_bound_scheduler as scheduler

STATE=ROOT/'.cache/agent/static-import-queue';RESEARCH=ROOT/'docs/research/research-findings.jsonl';INSPECTIONS=ROOT/'docs/research/inspections';ARCHIVE=STATE/'reconciliations'
FILES={'ledger':STATE/'ledger.json','progress':STATE/'progress.json','supervisor':STATE/'supervisor-state.json','lease':STATE/'active-child.json','stop':STATE/'stop.requested'}
SHA=re.compile(r'^[a-f0-9]{64}$');RID=re.compile(r'^(manifest|reserve|excluded):[0-9]{6}$')
PINNED={'static_import_adapter.py':'8efa0ed6662208e02798b276a059a6f45408e7af1fab152e34bd2038751f4e6d','nemotron_import.py':'4f11dc9d1d876c16109303b1b8909cefc86a539e1294600833839673f67117aa','mod_index.py':'4a3b19ae0ecc6b4eee7d3c007e6fdd2385906d95330617636850b8ca06635a6d','static_import_queue.py':'23817aa957830b01bd893c75c67655f21dac8b7846b4694dd04dd92cfbd274b9','nvidia_review_process.py':'72ca1d6b0321d51065e278db629bbc0bd6b8c489bcb0759c5ba76f3d2892b872','static_import_supervisor.py':'46af344c6eb5f8fcd41916e9439074062eb80e3f0fd812c161b47db5ffb07ca4'}
OLD={'adapter':'2e0aed5f436d0b08325fc60a74ce3a36ade3c0e752d0be2aee359d8312acd5f8','importer':'cba3ef7003aa10f031bdfe14260cbea7eddad9a5b7e89de7bdc49af2e695c1e5','index':'4a3b19ae0ecc6b4eee7d3c007e6fdd2385906d95330617636850b8ca06635a6d','queue':'efcbb505dc5cffc9b4bd21ffd6d6807e8b24f77c151bafa8a9ace0aa8d6dad9d','supervisor':'af83226b4107453cf2095db206b1f61a375716de8ca23ad96401fdb3d0aadcbf'}
LIMIT=16*1024*1024
SCOPE_RECORD='manifest:000012';SCOPE_BASELINE='923d7c43f28fe54b0444814fdf3aa74113805d0dd1783343e33f087cf243aea8'

def safe(path):q.safe(path);return Path(path)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path,limit=LIMIT):return q.read(safe(path),limit)
def parse(raw):return q.parse(raw)
def encoded(value):return (json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n').encode('ascii')
@contextlib.contextmanager
def exclusive_control(path,writable):
 """Hold a non-inheritable Windows share-mode-zero handle for one file."""
 if os.name!='nt':raise ValueError('exclusive_controls_require_windows')
 import ctypes,msvcrt
 path=safe(path);before=os.stat(path,follow_symlinks=False)
 if not stat.S_ISREG(before.st_mode) or getattr(before,'st_file_attributes',0)&0x400:raise ValueError('unsafe_control_path')
 kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p];kernel.CreateFileW.restype=ctypes.c_void_p;kernel.CloseHandle.argtypes=[ctypes.c_void_p]
 handle=kernel.CreateFileW(str(path),0xC0000000 if writable else 0x80000000,0,None,3,0x00200080,None)
 if handle==ctypes.c_void_p(-1).value:raise OSError('exclusive_control_unavailable')
 fd=None
 try:
  fd=msvcrt.open_osfhandle(handle,(os.O_RDWR if writable else os.O_RDONLY)|os.O_BINARY);handle=None
  opened=os.fstat(fd);current=os.stat(path,follow_symlinks=False);stamp=lambda st:(st.st_dev,st.st_ino)
  if not opened.st_ino or stamp(before)!=stamp(opened) or stamp(opened)!=stamp(current) or getattr(current,'st_file_attributes',0)&0x400:raise ValueError('control_identity_changed')
  yield fd
 finally:
  if fd is not None:os.close(fd)
  if handle is not None:kernel.CloseHandle(handle)

def read_held(fd):
 os.lseek(fd,0,os.SEEK_SET);parts=[];total=0
 while True:
  block=os.read(fd,min(65536,LIMIT+1-total))
  if not block:break
  total+=len(block)
  if total>LIMIT:raise ValueError('control_file_too_large')
  parts.append(block)
 return b''.join(parts)

def write_held(fd,data):
 os.lseek(fd,0,os.SEEK_SET);offset=0
 while offset<len(data):
  written=os.write(fd,data[offset:])
  if written<=0:raise OSError('control_write_failed')
  offset+=written
 os.ftruncate(fd,len(data));os.fsync(fd)
 if read_held(fd)!=data:raise ValueError('control_write_unverified')
def code_file(path,expected,created=None):
 path=safe(path);st=path.stat();raw=read(path,4*1024*1024)
 if sha(raw)!=expected:raise ValueError('reviewed_code_mismatch')
 if created is not None and st.st_mtime_ns//100+116444736000000000>created:raise ValueError('code_newer_than_recorded_child')
def code_check(adapter_created,queue_created,supervisor_created,archives):
 for name,expected in PINNED.items():
  created=adapter_created if name=='nvidia_review_process.py' else None
  code_file(ROOT/'tools/agent'/name,expected,created)
 for name,expected in OLD.items():code_file(archives[name],expected,supervisor_created if name=='supervisor' else queue_created if name=='queue' else adapter_created)

def inventory():
 """Fingerprint only immutable output names and stat metadata, never content."""
 path=safe(INSPECTIONS);rows=[]
 if path.exists():
  for f in path.iterdir():
   if not f.name.startswith('verified-static-') or f.suffix not in ('.json','.jsonl'):continue
   if len(rows)>=10000:raise ValueError('too_many_immutable_outputs')
   safe(f);st=f.stat();rows.append((f.name,st.st_size,st.st_mtime_ns,st.st_ino))
 return sha(encoded(sorted(rows)))

def no_related_processes():
 # Command lines are used only inside the child; only the count is returned.
 script=("$ErrorActionPreference='Stop';$n=@(Get-CimInstance Win32_Process | Where-Object {"
         " $_.Name -eq 'python.exe' -and ([string]::IsNullOrWhiteSpace($_.CommandLine) -or "
         "$_.CommandLine -match 'static_import_(queue|supervisor|adapter)[.]py|static_jar_batch[.]py|snapshot_jar_audit[.]py|research_slice_coordinator[.]py|modrinth_(capture_queue|candidate_queue|capture_supervisor|source_capture|source_candidates|source_only_merge|source_merge_coordinator)[.]py|nvidia_source_bound_(scheduler|child)[.]py|nvidia_(batch_driver|driver_supervisor)[.]py|nonmod_(github_bulk|github_canary|lead_ledger)[.]py|github_readme_(phase|triage|capture)[.]py') });"
         "[Console]::Out.Write($n.Count)")
 result=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20,check=True,text=True)
 if not result.stdout.strip().isdigit():raise ValueError('process_inventory_unavailable')
 return int(result.stdout.strip())==0

def pid_reused_by_cim(pid,created):
 """Supplement an inaccessible handle only with an unambiguously newer PID.

 Windows CIM is a separate OS source. Never infer absence from a failed query,
 missing output, a same/older timestamp or a malformed result. The one-minute
 margin exceeds timestamp precision differences between CIM and GetProcessTimes.
 """
 if os.name!='nt' or type(pid) is not int or pid<=0 or type(created) is not int or created<=0:return False
 script=("$ErrorActionPreference='Stop';$p=Get-CimInstance Win32_Process -Filter 'ProcessId="+str(pid)+"';"
         "if($null -ne $p -and $p.ProcessId -eq "+str(pid)+" -and $null -ne $p.CreationDate){"
         "[Console]::Out.Write(([long]$p.CreationDate.ToUniversalTime().ToFileTimeUtc()).ToString())}")
 try:r=subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-Command',script],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=20,check=True,text=True)
 except (OSError,subprocess.SubprocessError):return False
 value=r.stdout.strip()
 return bool(re.fullmatch(r'[0-9]{15,20}',value)) and int(value)>created+600000000

def recorded_process_dead(pid,created):
 return scheduler.original_process_dead(pid,created) or pid_reused_by_cim(pid,created)

def supervisor_pid_absent(pid):
 """For this incident only, require the observed supervisor PID to be absent.

 The transcript records its start only to the second. Never infer an exact
 historical creation time or treat PID reuse/access denied as proof of absence.
 """
 if os.name!='nt' or type(pid) is not int or pid!=23844:return False
 import ctypes
 from ctypes import wintypes
 kernel=ctypes.WinDLL('kernel32',use_last_error=True)
 kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
 kernel.CloseHandle.argtypes=[wintypes.HANDLE]
 handle=kernel.OpenProcess(0x100000|0x1000,False,pid)
 if handle:kernel.CloseHandle(handle);return False
 return ctypes.get_last_error()==87

def process_checks(args,supervisor_state,lease):
 p=supervisor_state.get('pending')
 if not isinstance(p,dict):raise ValueError('supervisor_claim_missing')
 identities=((args.supervisor_pid,args.supervisor_created),(p.get('pid'),p.get('created')),(lease.get('pid'),lease.get('process_created')))
 if any(type(pid) is not int or pid<=0 or type(created) is not int or created<=0 for pid,created in identities):raise ValueError('identity_invalid')
 if len({pid for pid,_ in identities})!=3:raise ValueError('identity_not_distinct')
 if args.supervisor_pid!=23844 or args.supervisor_created!=134418415850000000 or not supervisor_pid_absent(args.supervisor_pid):raise ValueError('supervisor_absence_unverified')
 if any(not recorded_process_dead(pid,created) for pid,created in identities[1:]):raise ValueError('process_live_or_unknown')
 if not no_related_processes():raise ValueError('related_process_live_or_unknown')
 return identities

def original_values(raws,args):
 ledger=parse(raws['ledger']);progress=parse(raws['progress']);sup=parse(raws['supervisor']);lease=parse(raws['lease']);stop=parse(raws['stop'])
 if not isinstance(ledger,dict) or ledger.get('schema')!='eog-static-import-queue/v1' or not isinstance(ledger.get('records'),dict):raise ValueError('ledger_invalid')
 pending=ledger.get('pending')
 if not isinstance(pending,dict) or set(pending)!={'record_id','fingerprint','baseline_sha256'} or pending['record_id']!=args.record_id or pending['baseline_sha256']!=args.baseline or not SHA.fullmatch(str(pending['fingerprint'])):raise ValueError('pending_mismatch')
 record=ledger['records'].get(pending['fingerprint'])
 if not isinstance(record,dict) or set(record)!={'record_id','attempts','state'} or record['record_id']!=args.record_id or record['state']!='deferred' or type(record['attempts']) is not int or not 1<=record['attempts']<=q.MAX_ATTEMPTS:raise ValueError('claim_mismatch')
 if not isinstance(sup,dict) or set(sup)!={'schema','sequence','pending','last','state'} or sup.get('schema')!=supervisor.SCHEMA or sup.get('state')!='reconciliation_required' or type(sup.get('sequence')) is not int or not isinstance(sup.get('pending'),dict):raise ValueError('supervisor_claim_mismatch')
 sp=sup['pending']
 if set(sp)!={'sequence','token','pid','created'} or sp['sequence']!=sup['sequence'] or not isinstance(sp['token'],str) or not re.fullmatch('[a-f0-9]{32}',sp['token']):raise ValueError('supervisor_claim_mismatch')
 if not isinstance(progress,dict) or progress.get('state')!='reconciliation_required' or progress.get('record_id')!=args.record_id or progress.get('run_token')!=sup['pending'].get('token') or progress.get('diagnostic')!={'stage':'import_prepare_initial','exception_class':'TimeoutError'}:raise ValueError('diagnostic_mismatch')
 if not isinstance(lease,dict) or set(lease)!={'schema','pid','process_created'} or lease.get('schema')!='eog-static-import-child/v1':raise ValueError('lease_invalid')
 if not isinstance(stop,dict) or stop!={'requested':True}:raise ValueError('owner_stop_missing')
 return ledger,progress,sup,lease

def targets(raws,args):
 ledger,progress,sup,lease=original_values(raws,args);claim=ledger['pending'];record=ledger['records'][claim['fingerprint']]
 record['state']='quarantined';record['diagnostic']=progress['diagnostic'];ledger['pending']=None
 sup['pending']=None;sup['state']='stopped'
 new_progress={'state':'operator_quarantined','record_id':args.record_id,'run_token':progress['run_token'],'diagnostic':progress['diagnostic'],'note':'Original pending claims archived; no automatic retry or claim of historical outcome.'}
 return {'ledger':encoded(ledger),'progress':encoded(new_progress),'supervisor':encoded(sup)}

def require_hashes(args):
 values={name:getattr(args,name+'_sha256') for name in FILES}
 if args.record_id!=SCOPE_RECORD or args.baseline!=SCOPE_BASELINE or any(not isinstance(x,str) or not SHA.fullmatch(x) for x in (*values.values(),args.baseline,args.inventory_sha256)):raise ValueError('invalid_attestation')
 return values

def snapshot():
 """Unprivileged read-only attestation inputs; apply rechecks every value."""
 return {'state':'snapshot_only','record_id':SCOPE_RECORD,'baseline_sha256':q.baseline_hash(),
         'inventory_sha256':inventory(),'control_sha256':{name:sha(read(path)) for name,path in FILES.items()},
         'limitation':'No locks are taken; values can change immediately and do not prove historical process attribution.'}

def reconcile(args):
 expected=require_hashes(args);operation=sha(encoded({'expected':expected,'baseline':args.baseline,'inventory':args.inventory_sha256,'record_id':args.record_id,'supervisor_pid':args.supervisor_pid,'supervisor_created':args.supervisor_created}))
 directory=safe(ARCHIVE/operation);intent_path=directory/'intent.json';archives={name:safe(Path(getattr(args,'old_'+name))) for name in OLD}
 # Determine whether an interrupted, already-intended transaction is being resumed.
 if intent_path.exists():
  intent=parse(read(intent_path,65536))
  if not isinstance(intent,dict) or intent.get('operation')!=operation or intent.get('expected')!=expected:raise ValueError('intent_mismatch')
  originals={name:read(directory/(name+'.before.json')) for name in FILES}
 else:
  originals={name:read(path) for name,path in FILES.items()}
 if any(sha(originals[n])!=expected[n] for n in FILES):raise ValueError('attestation_mismatch')
 ledger,progress,sup,lease=original_values(originals,args)
 identities=process_checks(args,sup,lease);code_check(identities[2][1],identities[1][1],identities[0][1],archives)
 if inventory()!=args.inventory_sha256 or q.baseline_hash()!=args.baseline:raise ValueError('baseline_or_inventory_changed')
 desired=targets(originals,args);new_hashes={name:sha(raw) for name,raw in desired.items()}
 intent={'schema':'eog-static-operator-quarantine-intent/v1','operation':operation,'expected':expected,'targets':new_hashes,'baseline':args.baseline,'inventory':args.inventory_sha256,'record_id':args.record_id,'supervisor_attestation':{'pid':args.supervisor_pid,'start_lower_bound':args.supervisor_created,'precision':'second','evidence':'operator transcript and PID absence; exact creation unproven'},'limitation':'Old stage tag was mutable; historical cause, loaded code and removed outputs cannot be cryptographically excluded.'}
 if intent_path.exists() and parse(read(intent_path,65536))!=intent:raise ValueError('intent_mismatch')
 for name,path in FILES.items():
  current=sha(read(path))
  if current!=expected[name] and (name not in new_hashes or current!=new_hashes[name]):raise ValueError('control_file_changed')
 if not args.apply:return {'state':'validated_preview','record_id':args.record_id,'operation':operation}
 # The caller must arrange a quiescent handoff before these bounded lock attempts.
 with bridge.file_lock(safe(STATE/'supervisor.lock'),wait=0),bridge.file_lock(safe(STATE/'control.lock'),wait=0),bridge.file_lock(safe(STATE/'worker.lock'),wait=0),mod_index.research_write_lock(RESEARCH,timeout=1):
  process_checks(args,sup,lease);code_check(identities[2][1],identities[1][1],identities[0][1],archives)
  if inventory()!=args.inventory_sha256 or q.baseline_hash()!=args.baseline:raise ValueError('baseline_or_inventory_changed')
  with contextlib.ExitStack() as stack:
   handles={name:stack.enter_context(exclusive_control(path,name in desired)) for name,path in FILES.items()}
   for name,fd in handles.items():
    current=sha(read_held(fd))
    if current!=expected[name] and (name not in new_hashes or current!=new_hashes[name]):raise ValueError('control_file_changed')
   for name,raw in originals.items():importer.write_immutable(safe(directory/(name+'.before.json')),raw)
   importer.write_immutable(safe(intent_path),encoded(intent))
   for name,raw in originals.items():
    backup=stack.enter_context(exclusive_control(directory/(name+'.before.json'),False))
    if read_held(backup)!=raw:raise ValueError('backup_changed')
   intent_handle=stack.enter_context(exclusive_control(intent_path,False))
   if read_held(intent_handle)!=encoded(intent):raise ValueError('intent_mismatch')
   # Supervisor is updated last; STOP and lease handles are never written.
   for name in ('ledger','progress','supervisor'):
    current=sha(read_held(handles[name]))
    if current==expected[name]:write_held(handles[name],desired[name])
    elif current!=new_hashes[name]:raise ValueError('control_file_changed')
    if sha(read_held(handles['stop']))!=expected['stop'] or sha(read_held(handles['lease']))!=expected['lease'] or q.baseline_hash()!=args.baseline or inventory()!=args.inventory_sha256:raise ValueError('state_changed_during_reconcile')
   receipt={'schema':'eog-static-operator-quarantine/v1','operation':operation,'record_id':args.record_id,'state':'quarantined','attempts_preserved':ledger['records'][ledger['pending']['fingerprint']]['attempts'],'intent_sha256':sha(encoded(intent)),'limitation':intent['limitation']}
   receipt_path=safe(directory/'receipt.json');receipt_bytes=encoded(receipt);importer.write_immutable(receipt_path,receipt_bytes)
   receipt_handle=stack.enter_context(exclusive_control(receipt_path,False))
   if read_held(receipt_handle)!=receipt_bytes:raise ValueError('receipt_changed')
 return {'state':'operator_quarantined','record_id':args.record_id,'operation':operation}

def expand_argument_file(argv):
 """Read attestation arguments without placing archive names on process lines."""
 if not argv or argv[0]!='--arguments-json':return argv
 if len(argv) not in (2,3) or (len(argv)==3 and argv[2]!='--apply'):raise ValueError('invalid_argument_file_invocation')
 path=Path(argv[1]);values=parse(read(path,65536))
 if (not isinstance(values,list) or len(values)>64 or len(values)%2 or
     any(not isinstance(x,str) or len(x)>4096 for x in values) or
     any(not values[i].startswith('--') or values[i] in ('--arguments-json','--apply','--snapshot') for i in range(0,len(values),2))):raise ValueError('invalid_argument_file')
 return values+(['--apply'] if len(argv)==3 else [])

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--snapshot',action='store_true');p.add_argument('--record-id');p.add_argument('--baseline');p.add_argument('--inventory-sha256');p.add_argument('--supervisor-pid',type=int);p.add_argument('--supervisor-created',type=int)
 for name in OLD:p.add_argument('--old-'+name)
 for name in FILES:p.add_argument('--'+name+'-sha256')
 p.add_argument('--apply',action='store_true')
 try:
  args=p.parse_args(expand_argument_file(sys.argv[1:]))
  if args.snapshot:
   if args.apply:raise ValueError('incompatible_modes')
   result=snapshot()
  else:
   if any(getattr(args,'old_'+name) is None for name in OLD) or args.supervisor_pid is None or args.supervisor_created is None:raise ValueError('missing_attestation')
   result=reconcile(args)
  print(json.dumps(result,sort_keys=True));return 0
 except (OSError,ValueError,RuntimeError,TypeError,KeyError,TimeoutError,subprocess.SubprocessError):print(json.dumps({'state':'blocked','reason':'reconciliation_precondition_or_io'}));return 2
if __name__=='__main__':raise SystemExit(main())
