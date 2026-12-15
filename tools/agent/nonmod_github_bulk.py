"""Finite, resumable non-Modrinth candidate discovery; no JARs or model calls."""
from __future__ import annotations
import argparse,contextlib,hashlib,json,os,re,secrets,subprocess,sys,time
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import nonmod_github_canary as core,nvidia_source_bound_scheduler as scheduler,nvidia_review_process as process_guard
from nemotron_import_coordinator import require_project_path

STATE=ROOT/'.cache/agent/nonmod-github-discovery-bulk'
QUEUE=STATE/'queue.json';STOP=STATE/'stop.requested';PROGRESS=STATE/'progress.json';LEASE=STATE/'active-child.json'
CANARY_STATE=ROOT/'.cache/agent/nonmod-github-discovery-canary';CANARY_LOCK=CANARY_STATE/'worker.lock'
SCHEMA='eog-nonmod-github-bulk/v1';ORDER={'manifest':0,'reserve':1,'excluded':2}
MAX_ROWS=10000;CHILD_SECONDS=2400

def safe(path):require_project_path(path);return path
def canonical(value):return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode('ascii')
def digest(value):return hashlib.sha256(value).hexdigest()
def read(path,limit):
 with safe(path).open('rb') as stream:data=stream.read(limit+1)
 if len(data)>limit:raise ValueError('input_too_large')
 return data
def atomic(path,value):
 path=safe(path);baseline=read(path,8*1024*1024) if path.exists() else None
 for attempt in range(3):
  try:core.atomic(path,value);return
  except OSError as exc:
   if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32,33) or attempt==2:raise
   time.sleep((.1,.25)[attempt])
   current=read(path,8*1024*1024) if path.exists() else None
   if current!=baseline:raise ValueError('checkpoint_changed_during_retry') from None

def prepare():
 """Keep every original non-Modrinth row, including explicit held deferrals."""
 with core.state.hold(wait=30),core.rights.guarded_metadata(ROOT) as gate:
  rows=[];seen=set()
  for line in read(core.RESEARCH,64*1024*1024).splitlines():
   if not line.strip():continue
   row=core.importer.strict_json(line)
   if not isinstance(row,dict):raise ValueError('invalid_research')
   item={key:row.get(key) for key in ('record_id','name','research_list','source_link')}
   rid=item['record_id'];kind=item['research_list']
   if (not isinstance(rid,str) or not core.RID.fullmatch(rid) or rid in seen or kind not in ORDER or
       rid.split(':',1)[0]!=kind or not isinstance(item['name'],str) or not 1<=len(item['name'])<=512 or
       not isinstance(item['source_link'],str)):raise ValueError('invalid_record_identity')
   seen.add(rid)
   host=(urlsplit(item['source_link']).hostname or '').lower()
   if host not in ('modrinth.com','www.modrinth.com','api.modrinth.com'):rows.append(item)
   if len(rows)>MAX_ROWS:raise ValueError('queue_too_large')
  core.rights.check_unchanged(ROOT,gate)
 rows.sort(key=lambda row:ORDER[row['research_list']])
 queue={'schema':SCHEMA,'items':rows,'total':len(rows),
        'scope':'Unselected non-Modrinth candidate leads; no identity assertion or research completion.'}
 validate_queue(queue);return queue

def validate_queue(queue):
 if (not isinstance(queue,dict) or set(queue)!={'schema','items','total','scope'} or queue.get('schema')!=SCHEMA or
     not isinstance(queue.get('items'),list) or type(queue.get('total')) is not int or
     queue['total']!=len(queue['items']) or len(queue['items'])>MAX_ROWS or
     queue.get('scope')!='Unselected non-Modrinth candidate leads; no identity assertion or research completion.'):raise ValueError('invalid_queue')
 seen=set();last=-1
 for item in queue['items']:
  if not isinstance(item,dict) or set(item)!={'record_id','name','research_list','source_link'}:raise ValueError('invalid_queue_item')
  rid=item['record_id'];kind=item['research_list']
  if (not isinstance(rid,str) or not core.RID.fullmatch(rid) or rid in seen or kind not in ORDER or
      rid.split(':',1)[0]!=kind or not isinstance(item['name'],str) or not 1<=len(item['name'])<=512 or
      not isinstance(item['source_link'],str)):raise ValueError('invalid_queue_item')
  if (urlsplit(item['source_link']).hostname or '').lower() in ('modrinth.com','www.modrinth.com','api.modrinth.com'):raise ValueError('invalid_queue_item')
  if ORDER[kind]<last:raise ValueError('invalid_queue_order')
  last=ORDER[kind];seen.add(rid)
 return queue

def current_queue():
 data=read(QUEUE,8*1024*1024);queue=core.importer.strict_json(data);validate_queue(queue)
 return queue,digest(data)

def prior_child_dead():
 if not LEASE.exists():return True
 value=core.importer.strict_json(read(LEASE,4096))
 if (not isinstance(value,dict) or set(value)!={'schema','pid','created','parent_pid','parent_created','record_id','queue_sha256','token_sha256'} or
     value.get('schema')!='eog-nonmod-bulk-child/v1' or not isinstance(value.get('record_id'),str) or
     not core.RID.fullmatch(value['record_id']) or not re.fullmatch(r'[a-f0-9]{64}',str(value.get('queue_sha256',''))) or
     not re.fullmatch(r'[a-f0-9]{64}',str(value.get('token_sha256','')))):raise ValueError('invalid_child_lease')
 return scheduler.original_process_dead(value['pid'],value['created'])

def finished_child_dead(rid,qhash):
 if not LEASE.exists():return False
 value=core.importer.strict_json(read(LEASE,4096))
 if (not isinstance(value,dict) or set(value)!={'schema','pid','created','parent_pid','parent_created','record_id','queue_sha256','token_sha256'} or
     value.get('schema')!='eog-nonmod-bulk-child/v1' or value.get('record_id')!=rid or value.get('queue_sha256')!=qhash or
     not re.fullmatch(r'[a-f0-9]{64}',str(value.get('token_sha256','')))):return False
 return scheduler.original_process_dead(value.get('pid'),value.get('created'))

def run_child_record(rid,qhash,token):
 queue,current=current_queue()
 if current!=qhash or not isinstance(token,str) or not re.fullmatch(r'[a-f0-9]{64}',token):raise ValueError('child_identity_invalid')
 item=next((item for item in queue['items'] if item['record_id']==rid),None)
 if item is None:raise ValueError('child_identity_invalid')
 lease=core.importer.strict_json(read(LEASE,4096));pid,created=scheduler.current_process_identity()
 if (not isinstance(lease,dict) or set(lease)!={'schema','pid','created','parent_pid','parent_created','record_id','queue_sha256','token_sha256'} or lease.get('schema')!='eog-nonmod-bulk-child/v1' or lease.get('pid')!=pid or
     lease.get('created')!=created or lease.get('record_id')!=rid or lease.get('queue_sha256')!=qhash or
     lease.get('token_sha256')!=digest(token.encode('ascii')) or not scheduler.child.parent_process_live(lease.get('parent_pid'),lease.get('parent_created'))):raise ValueError('child_lease_invalid')
 try:
  with core.nvidia_mcp.file_lock(safe(STATE/'worker.lock'),wait=0):raise ValueError('parent_lock_missing')
 except TimeoutError:pass
 core.STATE=STATE;core.QUEUE=QUEUE;core.STOP=STOP;core.PROGRESS=STATE/'child-progress.json'
 subset={'schema':'eog-nonmod-github-canary/v1','record_limit':1,'items':[item]}
 result=core.work(subset)
 progress=core.importer.strict_json(read(core.PROGRESS,65536))
 if not isinstance(progress,dict) or progress.get('state')!=result or progress.get('queue_sha256')!=qhash:raise ValueError('child_checkpoint_mismatch')
 atomic(STATE/'child-result.json',{'schema':'eog-nonmod-bulk-child-result/v1','record_id':rid,
  'queue_sha256':qhash,'state':result,'counts':progress.get('counts')})
 return result

def start_child(item,qhash):
 if not prior_child_dead():raise RuntimeError('child_live_or_unknown')
 base=safe(Path(getattr(sys,'_base_executable','')).resolve());temp=safe(ROOT/'.tmp');temp.mkdir(exist_ok=True)
 token=secrets.token_hex(32);script=safe(Path(__file__).resolve());pid,created=scheduler.current_process_identity()
 helper="import sys,runpy; token=sys.stdin.buffer.read(1); token==b'X' or sys.exit(125); sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0],run_name='__main__')"
 env=os.environ.copy()
 for key in ('PYTHONPATH','PYTHONHOME','PYTHONUSERBASE','PYTHONPYCACHEPREFIX'):env.pop(key,None)
 env.update(TEMP=str(temp),TMP=str(temp),TMPDIR=str(temp),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
 job=process_guard.Job();proc=None
 try:
  proc=subprocess.Popen([str(base),'-I','-S','-u','-c',helper,str(script),'--child','--record-id',item['record_id'],'--queue-sha256',qhash],cwd=ROOT,env=env,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
  job.assign(proc);child_pid,child_created=scheduler.process_identity(proc)
  atomic(LEASE,{'schema':'eog-nonmod-bulk-child/v1','pid':child_pid,'created':child_created,'parent_pid':pid,'parent_created':created,
                'record_id':item['record_id'],'queue_sha256':qhash,'token_sha256':digest(token.encode('ascii'))})
  proc.stdin.write(b'X'+token.encode('ascii')+b'\n');proc.stdin.close()
  deadline=time.monotonic()+CHILD_SECONDS
  while proc.poll() is None and not STOP.exists() and time.monotonic()<deadline:time.sleep(.1)
  if proc.poll() is None:
   job.close();proc.wait(timeout=15)
   return 'stopped' if STOP.exists() else 'child_timeout'
  if proc.returncode!=0:return 'child_failed'
  return 'finished'
 finally:
  job.close()
  if proc is not None and proc.poll() is None:
   proc.kill();proc.wait(timeout=15)

def valid_counts(value):
 return (isinstance(value,dict) and set(value)=={'total','candidate_only','deferred','interrupted'} and
         all(type(x) is int and 0<=x<=1 for x in value.values()) and value['total']==1 and
         value['candidate_only']+value['deferred']+value['interrupted']==1)

def bulk_circuit_open(qhash):
 path=STATE/'provider-circuit.json'
 if not path.exists():return False
 circuit=core.importer.strict_json(read(path,4096))
 if (not isinstance(circuit,dict) or circuit.get('schema')!='eog-github-search-circuit/v1' or
     circuit.get('queue_sha256')!=qhash or type(circuit.get('consecutive')) is not int or
     not 0<=circuit['consecutive']<=core.MAX_PROVIDER_ERRORS):raise ValueError('invalid_bulk_circuit')
 return circuit['consecutive']>=core.MAX_PROVIDER_ERRORS

def standalone_gate():
 """Caller owns the standalone worker lock; preserve actual denials and ambiguous row."""
 path=CANARY_STATE/'queue.json'
 if not path.exists():return None,None
 data=read(path,8*1024*1024);queue=core.importer.strict_json(data);core.valid_queue(queue);qhash=digest(data)
 item=queue['items'][0];rid=item['record_id']
 circuit_path=CANARY_STATE/'provider-circuit.json'
 if circuit_path.exists():
  circuit=core.importer.strict_json(read(circuit_path,4096))
  if (not isinstance(circuit,dict) or circuit.get('schema')!='eog-github-search-circuit/v1' or
      circuit.get('queue_sha256')!=qhash or type(circuit.get('consecutive')) is not int or
      not 0<=circuit['consecutive']<=core.MAX_PROVIDER_ERRORS):raise ValueError('invalid_standalone_circuit')
  if circuit['consecutive']>=core.MAX_PROVIDER_ERRORS:return 'standalone_provider_circuit_open',None
 progress_path=CANARY_STATE/'progress.json'
 if progress_path.exists():
  progress=core.importer.strict_json(read(progress_path,65536))
  if not isinstance(progress,dict) or progress.get('queue_sha256') not in (None,qhash):raise ValueError('invalid_standalone_progress')
  if progress.get('state')=='provider_circuit_open':return 'standalone_provider_circuit_open',None
  if progress.get('state') in ('interrupted_requires_reconciliation','circuit_persist_failed_requires_reconciliation'):return 'standalone_interrupted_unverified',rid
 result_path=CANARY_STATE/'results'/(rid.replace(':','-')+'.json')
 try:result=core.saved_result(item,result_path)
 except (OSError,ValueError,RuntimeError,TimeoutError):return 'standalone_evidence_unverified',rid
 attempts=result['attempts']
 if attempts and attempts[-1].get('status')=='started':return 'standalone_interrupted_unverified',rid
 if attempts and attempts[-1].get('reason') in ('http_403','http_429'):return 'standalone_provider_circuit_open',None
 return None,None

def work(queue,launch=start_child):
 validate_queue(queue);current,qhash=current_queue()
 if current!=queue:raise ValueError('queue_changed')
 standalone,skip_rid=standalone_gate()
 if standalone=='standalone_provider_circuit_open':atomic(PROGRESS,{'state':standalone,'queue_sha256':qhash});return standalone
 ledger_path=STATE/'ledger.json'
 ledger=core.importer.strict_json(read(ledger_path,4*1024*1024)) if ledger_path.exists() else {'schema':'eog-nonmod-bulk-ledger/v1','queue_sha256':qhash,'completed':{}}
 if (not isinstance(ledger,dict) or set(ledger)!={'schema','queue_sha256','completed'} or ledger.get('schema')!='eog-nonmod-bulk-ledger/v1' or ledger.get('queue_sha256')!=qhash or not isinstance(ledger.get('completed'),dict)):raise ValueError('invalid_ledger')
 keys=set(ledger['completed']);expected={item['record_id'] for item in queue['items'][:len(keys)]}
 if keys!=expected or any(not isinstance(value,dict) or set(value)!={'state','counts'} or value.get('state') not in ('observed_or_deferred','interrupted_requires_reconciliation','standalone_interrupted_unverified','standalone_evidence_unverified') or not valid_counts(value.get('counts')) for value in ledger['completed'].values()):raise ValueError('invalid_ledger')
 for item in queue['items']:
  if STOP.exists():atomic(PROGRESS,{'state':'stopped','queue_sha256':qhash,'completed':len(ledger['completed']),'total':queue['total']});return 'stopped'
  if current_queue()[1]!=qhash:raise ValueError('queue_changed')
  if bulk_circuit_open(qhash):atomic(PROGRESS,{'state':'provider_circuit_open','queue_sha256':qhash});return 'provider_circuit_open'
  rid=item['record_id']
  if rid in ledger['completed']:continue
  if rid==skip_rid:
   ledger['completed'][rid]={'state':standalone,'counts':{'total':1,'candidate_only':0,'deferred':1,'interrupted':0}}
   atomic(ledger_path,ledger);continue
  if not prior_child_dead():atomic(PROGRESS,{'state':'child_live_or_unknown','record_id':rid,'queue_sha256':qhash});return 'child_live_or_unknown'
  child_progress=STATE/'child-result.json';child_progress.unlink(missing_ok=True)
  atomic(PROGRESS,{'state':'running','record_id':rid,'queue_sha256':qhash,'completed':len(ledger['completed']),'total':queue['total']})
  outcome=launch(item,qhash)
  if outcome!='finished':atomic(PROGRESS,{'state':outcome,'record_id':rid,'queue_sha256':qhash});return outcome
  if not finished_child_dead(rid,qhash):atomic(PROGRESS,{'state':'child_live_or_unknown','record_id':rid,'queue_sha256':qhash});return 'child_live_or_unknown'
  if current_queue()[1]!=qhash:raise ValueError('queue_changed')
  if not child_progress.exists():raise ValueError('missing_child_checkpoint')
  child=core.importer.strict_json(read(child_progress,65536))
  if (not isinstance(child,dict) or set(child)!={'schema','record_id','queue_sha256','state','counts'} or
      child.get('schema')!='eog-nonmod-bulk-child-result/v1' or child.get('record_id')!=rid or child.get('queue_sha256')!=qhash):raise ValueError('child_checkpoint_mismatch')
  status=child.get('state')
  if status not in ('queue_exhausted','stopped','provider_circuit_open','interrupted_requires_reconciliation','circuit_persist_failed_requires_reconciliation'):raise ValueError('invalid_child_status')
  if status=='interrupted_requires_reconciliation':
   if bulk_circuit_open(qhash):atomic(PROGRESS,{'state':'provider_circuit_open','record_id':rid,'queue_sha256':qhash});return 'provider_circuit_open'
   if not valid_counts(child.get('counts')) or child['counts']['interrupted']!=1:raise ValueError('invalid_child_counts')
   ledger['completed'][rid]={'state':'interrupted_requires_reconciliation','counts':child['counts']}
   atomic(ledger_path,ledger);continue
  if status!='queue_exhausted':atomic(PROGRESS,{'state':status,'record_id':rid,'queue_sha256':qhash});return status
  if not valid_counts(child.get('counts')):raise ValueError('invalid_child_counts')
  ledger['completed'][rid]={'state':'observed_or_deferred','counts':child.get('counts')}
  atomic(ledger_path,ledger)
 if current_queue()[1]!=qhash:raise ValueError('queue_changed')
 atomic(PROGRESS,{'state':'queue_exhausted','queue_sha256':qhash,'completed':len(ledger['completed']),'total':queue['total'],
  'scope':'Candidate evidence or explicit deferral only; not full research or mod failure.'})
 return 'queue_exhausted'

def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
 for name in ('prepare','work','resume','stop','status','child'):g.add_argument('--'+name,action='store_true')
 p.add_argument('--record-id');p.add_argument('--queue-sha256');a=p.parse_args()
 safe(STATE);STATE.mkdir(parents=True,exist_ok=True);safe(STATE)
 if a.child:
  raw=sys.stdin.buffer.read(66)
  if not re.fullmatch(rb'[a-f0-9]{64}\n',raw):raise ValueError('child_token_invalid')
  run_child_record(a.record_id,a.queue_sha256,raw[:-1].decode('ascii'));return 0
 if a.status:print(read(PROGRESS,65536).decode() if PROGRESS.exists() else '{"state":"not_started"}');return 0
 if a.stop:atomic(STOP,{'requested':True});print('stop_requested');return 0
 with core.nvidia_mcp.file_lock(safe(STATE/'worker.lock'),wait=0):
  if a.prepare:
   if QUEUE.exists():raise ValueError('queue_already_exists')
   queue=prepare();atomic(QUEUE,queue);print(json.dumps({'state':'prepared','total':queue['total']}));return 0
  if a.resume:STOP.unlink(missing_ok=True)
  safe(CANARY_LOCK);CANARY_LOCK.parent.mkdir(parents=True,exist_ok=True);safe(CANARY_LOCK)
  while not STOP.exists():
   lock=core.nvidia_mcp.file_lock(CANARY_LOCK,wait=0)
   try:
    lock.__enter__()
   except TimeoutError:
    atomic(PROGRESS,{'state':'waiting_for_canary'});time.sleep(3);continue
   try:
    try:print(work(current_queue()[0]));return 0
    except (OSError,ValueError,RuntimeError,TimeoutError,TypeError,KeyError) as exc:
     atomic(PROGRESS,{'state':'blocked','category':type(exc).__name__});print('blocked');return 2
   finally:lock.__exit__(None,None,None)
  atomic(PROGRESS,{'state':'stopped'});return 0
if __name__=='__main__':raise SystemExit(main())
