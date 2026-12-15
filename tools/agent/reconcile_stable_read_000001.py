"""Case-specific, guarded recovery of a stopped supervisor's read-check claim.

No record, overlay, retry budget, stop marker or lease is cleared. The exact
finding must independently match before the supervisor claim can be archived.
"""
import argparse,contextlib,hashlib,json,os,re,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import static_import_queue as q, static_import_reconcile as r
import static_evidence_lookup as lookup, nemotron_import as importer
import nvidia_source_bound_scheduler as scheduler, nvidia_mcp as bridge, mod_index
STATE=ROOT/'.cache/agent/static-import-queue';ARCHIVE=STATE/'read-check-reconciliations';RESEARCH=ROOT/'docs/research/research-findings.jsonl'
FILES={'supervisor':STATE/'supervisor-state.json','progress':STATE/'progress.json','ledger':STATE/'ledger.json','lease':STATE/'active-child.json','stop':STATE/'stop.requested'}
RID='manifest:000001';TOKEN='7505069f433f246fb0c52d5d22f51c1f';QUEUE_PID=23420;QUEUE_CREATED=134418441679542324;SUP_PID=26092;SUP_START_LOWER=134418441670000000;ADAPTER_PID=34360;ADAPTER_CREATED=134418440424700740
OLD_QUEUE=ROOT/'.tmp/before-stable-check-upgrade-20261215/static_import_queue.py';OLD_QUEUE_SHA='b9c216cefdd418939e89d78820184b347addb8011c77173ba39d3166c7b9fc2c'
OLD_SUP=ROOT/'tools/agent/static_import_supervisor.py';OLD_SUP_SHA='46af344c6eb5f8fcd41916e9439074062eb80e3f0fd812c161b47db5ffb07ca4'
SHA=re.compile(r'^[a-f0-9]{64}$')
def safe(path):r.safe(path);return path
def pid_absent(pid):
 if os.name!='nt' or pid!=SUP_PID:return False
 import ctypes
 from ctypes import wintypes
 k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];k.OpenProcess.restype=wintypes.HANDLE;k.CloseHandle.argtypes=[wintypes.HANDLE]
 h=k.OpenProcess(0x101000,False,pid)
 if h:k.CloseHandle(h);return False
 return ctypes.get_last_error()==87

def validate(raws):
 obj={name:r.parse(raw) for name,raw in raws.items()};sup=obj['supervisor'];progress=obj['progress'];ledger=obj['ledger'];lease=obj['lease'];stop=obj['stop']
 if not isinstance(sup,dict) or set(sup)!={'schema','sequence','pending','last','state'} or sup.get('schema')!='eog-static-import-supervisor/v1' or sup.get('state')!='reconciliation_required' or sup.get('sequence')!=4:raise ValueError('supervisor_mismatch')
 if sup.get('pending')!={'sequence':4,'token':TOKEN,'pid':QUEUE_PID,'created':QUEUE_CREATED}:raise ValueError('claim_mismatch')
 if progress!={'state':'reconciliation_required','record_id':RID,'reason':'imported_finding_unverified','run_token':TOKEN}:raise ValueError('progress_mismatch')
 if not isinstance(ledger,dict) or set(ledger)!={'schema','records','pending','discovery'} or ledger.get('schema')!='eog-static-import-queue/v1' or ledger.get('pending') is not None or not isinstance(ledger.get('records'),dict):raise ValueError('ledger_pending_or_invalid')
 rows=[v for v in ledger['records'].values() if isinstance(v,dict) and v.get('record_id')==RID and v.get('state') in ('imported','already_present')]
 if len(rows)!=1 or set(rows[0])!={'record_id','attempts','state','finding_hash'} or type(rows[0]['attempts']) is not int or not 1<=rows[0]['attempts']<=q.MAX_ATTEMPTS or not SHA.fullmatch(str(rows[0]['finding_hash'])):raise ValueError('stable_record_mismatch')
 if lease!={'schema':'eog-static-import-child/v1','pid':ADAPTER_PID,'process_created':ADAPTER_CREATED} or stop!={'requested':True}:raise ValueError('lease_or_stop_mismatch')
 return obj,rows[0]['finding_hash']

def verify_processes():
 if not pid_absent(SUP_PID) or not scheduler.original_process_dead(QUEUE_PID,QUEUE_CREATED) or not scheduler.original_process_dead(ADAPTER_PID,ADAPTER_CREATED):raise ValueError('process_live_or_unknown')
 if not r.no_related_processes():raise ValueError('related_process_live_or_unknown')
 for name,expected in r.PINNED.items():r.code_file(ROOT/'tools/agent'/name,expected)
 r.code_file(OLD_QUEUE,OLD_QUEUE_SHA,QUEUE_CREATED);r.code_file(OLD_SUP,OLD_SUP_SHA,SUP_START_LOWER)

def snapshot():
 raw={n:r.read(p,4*1024*1024) for n,p in FILES.items()};validate(raw)
 return {'state':'snapshot_only','files':{n:r.sha(v) for n,v in raw.items()},'baseline':q.baseline_hash()}

def execute(expected,baseline,apply=False):
 if set(expected)!=set(FILES) or any(not isinstance(v,str) or not SHA.fullmatch(v) for v in [*expected.values(),baseline]):raise ValueError('invalid_attestation')
 operation=r.sha(r.encoded({'files':expected,'baseline':baseline,'scope':'stable-read-check-000001-v1'}));directory=safe(ARCHIVE/operation);intent_path=directory/'intent.json'
 if intent_path.exists():
  intent=r.parse(r.read(intent_path,65536))
  if intent.get('operation')!=operation or intent.get('expected')!=expected:raise ValueError('intent_mismatch')
  original={n:r.read(directory/(n+'.before.json'),4*1024*1024) for n in FILES}
 else:original={n:r.read(p,4*1024*1024) for n,p in FILES.items()}
 if any(r.sha(original[n])!=expected[n] for n in FILES):raise ValueError('control_changed')
 data,finding_hash=validate(original);verify_processes()
 if q.baseline_hash()!=baseline:raise ValueError('baseline_changed')
 # Actual evidence read, not a lock probe; current policy is enforced by both calls.
 values=lookup.lookup(RID)
 if not values or q.imported_finding_hash(RID,values)!=finding_hash or lookup.lookup(RID)!=values:raise ValueError('finding_unverified')
 if q.baseline_hash()!=baseline:raise ValueError('baseline_changed')
 target=dict(data['supervisor']);target['pending']=None;target['state']='stopped';new_bytes=r.encoded(target);new_hash=r.sha(new_bytes)
 intent={'schema':'eog-stable-read-supervisor-reconciliation/v1','operation':operation,'expected':expected,'baseline':baseline,'supervisor_after':new_hash,'record_id':RID,'finding_hash':finding_hash,'limitation':'Supervisor start time is a transcript lower bound; absence is checked. Only the current finding is verified, not the historical failure cause.'}
 if intent_path.exists() and r.parse(r.read(intent_path,65536))!=intent:raise ValueError('intent_mismatch')
 for n,p in FILES.items():
  current=r.sha(r.read(p,4*1024*1024))
  if current!=expected[n] and not(n=='supervisor' and current==new_hash):raise ValueError('control_changed')
 if not apply:return {'state':'validated_preview','operation':operation}
 with bridge.file_lock(safe(STATE/'supervisor.lock'),wait=0),bridge.file_lock(safe(STATE/'control.lock'),wait=0),bridge.file_lock(safe(STATE/'worker.lock'),wait=0),mod_index.research_write_lock(RESEARCH,timeout=1):
  verify_processes()
  with contextlib.ExitStack() as stack:
   handles={n:stack.enter_context(r.exclusive_control(p,n=='supervisor')) for n,p in FILES.items()}
   for n,fd in handles.items():
    current=r.sha(r.read_held(fd))
    if current!=expected[n] and not(n=='supervisor' and current==new_hash):raise ValueError('control_changed')
   if q.baseline_hash()!=baseline:raise ValueError('baseline_changed')
   values=lookup.lookup(RID)
   if not values or q.imported_finding_hash(RID,values)!=finding_hash or lookup.lookup(RID)!=values or q.baseline_hash()!=baseline:raise ValueError('finding_or_baseline_changed')
   directory.mkdir(parents=True,exist_ok=True)
   for n,raw in original.items():importer.write_immutable(safe(directory/(n+'.before.json')),raw)
   importer.write_immutable(safe(intent_path),r.encoded(intent))
   for n,raw in original.items():
    fd=stack.enter_context(r.exclusive_control(directory/(n+'.before.json'),False))
    if r.read_held(fd)!=raw:raise ValueError('archive_changed')
   fd=stack.enter_context(r.exclusive_control(intent_path,False))
   if r.read_held(fd)!=r.encoded(intent):raise ValueError('intent_changed')
   current=r.sha(r.read_held(handles['supervisor']))
   if current==expected['supervisor']:r.write_held(handles['supervisor'],new_bytes)
   elif current!=new_hash:raise ValueError('supervisor_changed')
   for n in ('progress','ledger','lease','stop'):
    if r.sha(r.read_held(handles[n]))!=expected[n]:raise ValueError('control_changed')
   if q.baseline_hash()!=baseline:raise ValueError('baseline_changed')
   receipt={'schema':'eog-stable-read-supervisor-reconciliation-receipt/v1','operation':operation,'state':'supervisor_claim_archived','record_id':RID,'finding_hash':finding_hash,'limitation':intent['limitation']}
   importer.write_immutable(safe(directory/'receipt.json'),r.encoded(receipt))
 return {'state':'supervisor_claim_archived','operation':operation}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--snapshot',action='store_true');p.add_argument('--attestation');p.add_argument('--apply',action='store_true');a=p.parse_args()
 try:
  if a.snapshot:
   if a.attestation or a.apply:raise ValueError('invalid_mode')
   value=snapshot()
  else:
   if not a.attestation:raise ValueError('attestation_missing')
   data=r.parse(r.read(safe(Path(a.attestation)),65536))
   if not isinstance(data,dict) or set(data)!={'state','files','baseline'} or data['state']!='snapshot_only':raise ValueError('attestation_invalid')
   value=execute(data['files'],data['baseline'],a.apply)
  print(json.dumps(value,sort_keys=True));return 0
 except (OSError,ValueError,RuntimeError,TypeError,KeyError,TimeoutError,subprocess.SubprocessError):print(json.dumps({'state':'blocked','reason':'precondition_or_io'}));return 2
if __name__=='__main__':raise SystemExit(main())