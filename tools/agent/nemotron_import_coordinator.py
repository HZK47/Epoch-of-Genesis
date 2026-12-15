"""Coordinate bounded, verified static imports while the enrichment scheduler runs.

No NVIDIA calls, game processes, Git commits or automatic source/LLM imports.
An unfinished merge/checkpoint is a hard stop requiring explicit reconciliation.
"""
from __future__ import annotations
import contextlib, datetime, errno, hashlib, inspect, json, os, re, subprocess, sys, tempfile, threading, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import run_bounded

RUN=ROOT/'.cache/agent/nemotron-research'
RESULTS=RUN/'enriched-results'
COORD=RUN/'import-coordinator'
PROGRESS=COORD/'progress.json'
LEDGER=COORD/'processed.json'
SCHEDULER_LOCK=ROOT/'.cache/agent/nvidia-private/limits/research-scheduler.lock'
STOP=RUN/'stop.requested'
MAX_RESULT=8*1024*1024
MAX_CHILD_OUTPUT=1024*1024
RID=re.compile(r'^(manifest|reserve|excluded):[0-9]{6}$')
NAME=re.compile(r'^(manifest|reserve|excluded)-([0-9]{6})\.json$')
BATCH=4
POLL=3
QUARANTINE_CATEGORIES=frozenset(('rights_held','evidence_missing','evidence_io_error','hash_or_integrity_mismatch',
    'identity_or_provenance_mismatch','unsafe_or_invalid_input','invalid_evidence','audit_contains_errors'))
CONTROL='__quarantine_control__'
QUARANTINE_LIMIT=3

def utc(): return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
def digest(data): return hashlib.sha256(data).hexdigest()
def overlay_sha():
    value=operation('overlay_fingerprint',bounded,[sys.executable,str(Path(__file__).resolve()),'--overlay-worker'],60,True)
    sha=value.get('sha256')
    if not isinstance(sha,str) or not re.fullmatch(r'[0-9a-f]{64}',sha): raise RuntimeError('invalid_overlay_fingerprint')
    return sha

def require_project_path(path):
    if not path.resolve(strict=False).is_relative_to(ROOT.resolve(strict=True)):
        raise RuntimeError('path_outside_project')
    for part in (path,*path.parents):
        if part==ROOT: break
        try: info=part.lstat()
        except FileNotFoundError: continue
        if part.is_symlink() or bool(getattr(info,'st_file_attributes',0)&0x400):
            raise RuntimeError('unsafe_reparse_path')

def atomic(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.checkpoint-',suffix='.tmp',dir=path.parent)
    tmp=Path(name)
    try:
        with os.fdopen(fd,'w',encoding='utf-8',newline='\n') as f:
            json.dump(value,f,ensure_ascii=True,sort_keys=True,indent=2); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp.exists(): tmp.unlink()

@contextlib.contextmanager
def coordinator_lock():
    COORD.mkdir(parents=True,exist_ok=True); path=COORD/'coordinator.lock'
    if path.is_symlink(): raise RuntimeError('unsafe_coordinator_lock')
    with path.open('a+b') as f:
        f.seek(0,2)
        if f.tell()==0: f.write(b'0'); f.flush()
        f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc: raise RuntimeError('coordinator_already_running') from exc
        try: yield
        finally:
            f.seek(0)
            if os.name=='nt': msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(f.fileno(),fcntl.LOCK_UN)

def scheduler_active():
    """Observe the scheduler's actual interprocess lock; never trust its status file."""
    if SCHEDULER_LOCK.is_symlink(): raise RuntimeError('unsafe_scheduler_lock')
    try: f=SCHEDULER_LOCK.open('r+b')
    except FileNotFoundError: return False
    with f:
        f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno in (errno.EACCES,errno.EAGAIN,errno.EDEADLK) or getattr(exc,'winerror',None) in (32,33,36): return True
            raise
        if os.name=='nt': msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
        else: fcntl.flock(f.fileno(),fcntl.LOCK_UN)
        return False

def inspect_result(path):
    match=NAME.fullmatch(path.name)
    if not match or path.is_symlink() or not path.resolve().is_relative_to(RESULTS.resolve()): raise ValueError('unsafe_result')
    with path.open('rb') as f: raw=f.read(MAX_RESULT+1)
    if len(raw)>MAX_RESULT: raise ValueError('oversized_result')
    def pairs(values):
        result={}
        for key,val in values:
            if key in result: raise ValueError('duplicate_json_key')
            result[key]=val
        return result
    result=json.loads(raw,object_pairs_hook=pairs)
    rid=match.group(1)+':'+match.group(2)
    if not isinstance(result,dict) or result.get('record_id')!=rid: raise ValueError('result_identity_mismatch')
    status=result.get('status')
    if status=='queue_identity_changed': raise RuntimeError('queue_identity_changed')
    if status in ('rights_held','rights_held_alias'):
        return rid,digest(raw),True,'deferred_rights_held'
    evidence=result.get('evidence',{})
    artifacts=evidence.get('artifacts',[]) if isinstance(evidence,dict) else []
    if not isinstance(artifacts,list): raise ValueError('invalid_artifact_list')
    eligible=any(isinstance(x,dict) and x.get('status') in ('audited_static_only','reused_static_outer_audit','rights_held') for x in artifacts)
    return rid,digest(raw),eligible,'deferred_no_eligible_static_audit'

def scan(ledger):
    """Return at most BATCH changed audit candidates; remember non-audit results."""
    pending=[]; skipped={}
    if not RESULTS.exists(): return pending,skipped
    if RESULTS.is_symlink() or not RESULTS.resolve().is_relative_to(RUN.resolve()): raise ValueError('unsafe_results_dir')
    for path in sorted(RESULTS.glob('*.json')):
        rid,sha,eligible,reason=inspect_result(path)
        previous=ledger.get(rid)
        if (previous.get('sha256') if isinstance(previous,dict) else previous)==sha: continue
        if eligible:
            pending.append((rid,sha))
            if len(pending)>=BATCH: break
        else: skipped[rid]={'sha256':sha,'outcome':reason}
    return pending,skipped

def quarantine_count(ledger):
    control=ledger.get(CONTROL,{'consecutive':0})
    if not isinstance(control,dict) or type(control.get('consecutive')) is not int or not 0<=control['consecutive']<=QUARANTINE_LIMIT:
        raise RuntimeError('invalid_checkpoint')
    return control['consecutive']

def progress_summary(ledger):
    quarantined=[(rid,value) for rid,value in ledger.items() if rid!=CONTROL and isinstance(value,dict) and value.get('outcome')=='quarantined_evidence']
    last=max(quarantined,key=lambda pair:(pair[1].get('observed_at',''),pair[0]),default=None)
    return {'quarantine_total':len(quarantined),'consecutive_quarantines':quarantine_count(ledger),
            'last_quarantine':({'record_id':last[0],'categories':last[1].get('categories',[])} if last else None)}

def quarantine_outcome(categories):
    if not isinstance(categories,list) or not categories or len(categories)>len(QUARANTINE_CATEGORIES):
        raise RuntimeError('audit_rights_or_integrity_error')
    if any(not isinstance(category,str) or category not in QUARANTINE_CATEGORIES for category in categories):
        raise RuntimeError('audit_rights_or_integrity_error')
    return {'outcome':'quarantined_evidence','categories':sorted(set(categories)),'observed_at':utc()}

def worker(mode,ids,expected=None):
    import nemotron_import as importer
    if getattr(importer,'IMMUTABLE_SNAPSHOT_ENFORCED',False) is not True:
        raise RuntimeError('snapshot_audit_not_ready')
    check=getattr(importer,'snapshot_safety_self_check',None)
    if not callable(check) or check() is not True:
        raise RuntimeError('snapshot_self_check_failed')
    if 'expected_sha256' not in inspect.signature(importer.merge_verified).parameters:
        raise RuntimeError('expected_baseline_interface_missing')
    if mode=='snapshot': return {'status':'snapshot_ready'}
    if mode=='prepare':
        payload,manifest=importer.prepare(ids)
        return {'status':'prepared','payload_sha256':digest(payload),'manifest':manifest}
    if mode=='merge': return importer.merge_verified(ids,expected_sha256=expected)
    raise ValueError('unknown_worker_mode')

SAFE_WORKER_EXCEPTIONS=frozenset(('PermissionError','FileNotFoundError','OSError','ValueError',
                                  'TypeError','KeyError','RuntimeError','TimeoutExpired'))

SAFE_WORKER_STAGES=frozenset(('import_prepare_initial','research_lock','import_baseline_check',
    'import_prepare_locked','inspection_batch_write','inspection_manifest_write','merge_unspecified',
    'merge_baseline_read','merge_input_read','merge_overlay_reread','merge_temp_create','merge_temp_write',
    'merge_replace','merge_retry_baseline_read','merge_temp_cleanup'))

class WorkerFailure(RuntimeError):
    def __init__(self,reason,category=None,stage=None):
        super().__init__(reason)
        self.category=category if isinstance(category,str) and category in SAFE_WORKER_EXCEPTIONS else None
        self.stage=stage if self.category=='PermissionError' and isinstance(stage,str) and stage in SAFE_WORKER_STAGES else None

def bounded(args,seconds,expect_json=False):
    proc=subprocess.Popen(args,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
      start_new_session=os.name!='nt',creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0)
    data=bytearray(); overflow=threading.Event(); failed=threading.Event()
    def collect():
        try:
            while True:
                chunk=proc.stdout.read(65536)
                if not chunk: break
                if len(data)+len(chunk)>MAX_CHILD_OUTPUT: overflow.set(); break
                data.extend(chunk)
        except (OSError,ValueError): failed.set()
        finally: proc.stdout.close()
    reader=threading.Thread(target=collect,daemon=True); reader.start(); deadline=time.monotonic()+seconds
    try:
        while proc.poll() is None:
            if overflow.is_set(): raise RuntimeError('operation_output_oversized')
            if failed.is_set(): raise RuntimeError('operation_output_error')
            if time.monotonic()>=deadline: raise RuntimeError('operation_timeout_or_interrupted')
            try: proc.wait(timeout=0.1)
            except subprocess.TimeoutExpired: pass
        reader.join(timeout=10)
        if reader.is_alive(): raise RuntimeError('operation_output_error')
        if overflow.is_set(): raise RuntimeError('operation_output_oversized')
        if failed.is_set(): raise RuntimeError('operation_output_error')
    except BaseException:
        if proc.poll() is None: run_bounded.stop_tree(proc)
        reader.join(timeout=10)
        raise
    out=bytes(data)
    if proc.returncode:
        try: failure=json.loads(out.decode('utf-8'))
        except (ValueError,UnicodeError): failure={}
        code=failure.get('error_code') if isinstance(failure,dict) else None
        safe={'snapshot_audit_not_ready','snapshot_self_check_failed','expected_baseline_interface_missing'}
        category=failure.get('category') if isinstance(failure,dict) and code=='worker_error' else None
        stage=failure.get('stage') if isinstance(failure,dict) and code=='worker_error' else None
        raise WorkerFailure(code if isinstance(code,str) and code in safe else 'operation_failed',category,stage)
    if not expect_json: return None
    try: value=json.loads(out.decode('utf-8'))
    except (ValueError,UnicodeError) as exc: raise RuntimeError('operation_invalid_json') from exc
    if not isinstance(value,dict): raise RuntimeError('operation_invalid_result')
    return value

class OperationError(RuntimeError):
    def __init__(self,operation,reason,worker_category=None,worker_stage=None):
        super().__init__(reason)
        self.operation=operation
        self.worker_category=worker_category if isinstance(worker_category,str) and worker_category in SAFE_WORKER_EXCEPTIONS else None
        self.worker_stage=worker_stage if self.worker_category=='PermissionError' and isinstance(worker_stage,str) and worker_stage in SAFE_WORKER_STAGES else None

def operation(label,function,*args,**kwargs):
    try: return function(*args,**kwargs)
    except (OSError,ValueError,RuntimeError) as exc:
        allowed={'snapshot_audit_not_ready','snapshot_self_check_failed','expected_baseline_interface_missing',
                 'operation_failed','operation_output_oversized','operation_output_error',
                 'operation_timeout_or_interrupted','operation_invalid_json','operation_invalid_result'}
        reason=str(exc) if isinstance(exc,RuntimeError) and str(exc) in allowed else 'operation_failed'
        category=exc.category if isinstance(exc,WorkerFailure) else None
        stage=exc.stage if isinstance(exc,WorkerFailure) else None
        raise OperationError(label,reason,category,stage) from None

def call_worker(mode,ids=(),expected=None):
    request={'mode':mode,'ids':list(ids),'expected':expected}
    encoded=json.dumps(request,ensure_ascii=True,separators=(',',':'))
    return operation('import_'+mode,bounded,[sys.executable,str(Path(__file__).resolve()),'--worker',encoded],3600 if mode=='merge' else 1800,True)

def scan_bounded():
    result=operation('result_scan',bounded,[sys.executable,str(Path(__file__).resolve()),'--scan-worker'],120,True)
    batch=result.get('batch'); skipped=result.get('skipped')
    if not isinstance(batch,list) or len(batch)>BATCH or not isinstance(skipped,dict):
        raise RuntimeError('invalid_scan_result')
    for pair in batch:
        if not isinstance(pair,list) or len(pair)!=2 or not isinstance(pair[0],str) or not RID.fullmatch(pair[0]) or not isinstance(pair[1],str) or not re.fullmatch(r'[0-9a-f]{64}',pair[1]):
            raise RuntimeError('invalid_scan_result')
    for rid,info in skipped.items():
        if not isinstance(rid,str) or not RID.fullmatch(rid) or not isinstance(info,dict) or not re.fullmatch(r'[0-9a-f]{64}',str(info.get('sha256',''))) or info.get('outcome') not in ('deferred_no_eligible_static_audit','deferred_rights_held'):
            raise RuntimeError('invalid_scan_result')
    return batch,skipped

def check_index():
    operation('index_check',bounded,[sys.executable,str(ROOT/'tools/agent/mod_index.py'),'build','--check'],180)
    operation('coverage_check',bounded,[sys.executable,str(ROOT/'tools/agent/artifact_cache_coverage.py'),'--check'],300)

def refresh_index(expected):
    if overlay_sha()!=expected: raise RuntimeError('overlay_changed_before_rebuild')
    operation('index_rebuild',bounded,[sys.executable,str(ROOT/'tools/agent/mod_index.py'),'build','--force'],180)
    if overlay_sha()!=expected: raise RuntimeError('overlay_changed_during_rebuild')
    operation('index_check',bounded,[sys.executable,str(ROOT/'tools/agent/mod_index.py'),'build','--check'],180)
    operation('coverage_refresh',bounded,[sys.executable,str(ROOT/'tools/agent/artifact_cache_coverage.py'),'--write'],300)
    if overlay_sha()!=expected: raise RuntimeError('overlay_changed_during_coverage')
    operation('coverage_check',bounded,[sys.executable,str(ROOT/'tools/agent/artifact_cache_coverage.py'),'--check'],300)
    if overlay_sha()!=expected: raise RuntimeError('overlay_changed_after_checks')

def eligible_ids(batch):
    ids=[rid for rid,_ in batch]
    prepared=call_worker('prepare',ids)
    if prepared.get('status')!='prepared' or not isinstance(prepared.get('manifest'),dict): raise RuntimeError('prepare_failed')
    manifest=prepared['manifest']; baseline=manifest.get('canonical_research_sha256')
    if not isinstance(baseline,str) or not re.fullmatch(r'[0-9a-f]{64}',baseline): raise RuntimeError('missing_expected_baseline')
    outcomes={}; expected_digests=dict(batch)
    for skipped in manifest.get('skipped',[]):
        rid=skipped.get('record_id'); reason=skipped.get('reason'); categories=skipped.get('categories',[])
        if rid not in ids or rid in outcomes or skipped.get('result_sha256')!=expected_digests.get(rid):
            raise RuntimeError('invalid_snapshot_provenance')
        if reason=='audit_already_in_canonical_findings': outcomes[rid]='already_imported'
        elif reason=='invalid_or_unavailable_evidence' and categories==['no_static_audit']:
            outcomes[rid]='deferred_no_eligible_static_audit'
        elif reason=='invalid_or_unavailable_evidence': outcomes[rid]=quarantine_outcome(categories)
        else: raise RuntimeError('audit_rights_or_integrity_error')
    provenance=manifest.get('provenance',[])
    if not isinstance(provenance,list) or any(not isinstance(p,dict) or p.get('record_id') not in expected_digests or p.get('result_sha256')!=expected_digests[p['record_id']] for p in provenance):
        raise RuntimeError('invalid_snapshot_provenance')
    proven={p.get('record_id') for p in provenance}
    if not proven.issubset(set(ids)) or proven.intersection(outcomes) or len(proven)!=manifest.get('records') or proven.union(outcomes)!=set(ids):
        raise RuntimeError('invalid_snapshot_provenance')
    return sorted(proven),baseline,outcomes

def main():
    for path in (RUN,COORD,PROGRESS,LEDGER,RESULTS,SCHEDULER_LOCK,STOP): require_project_path(path)
    COORD.mkdir(parents=True,exist_ok=True)
    with coordinator_lock():
        if PROGRESS.exists():
            old=json.loads(PROGRESS.read_text(encoding='utf-8'))
            if old.get('pending_transaction'): raise RuntimeError('pending_transaction_requires_reconciliation')
        ledger=json.loads(LEDGER.read_text(encoding='utf-8')) if LEDGER.exists() else {}
        if not isinstance(ledger,dict): raise RuntimeError('invalid_checkpoint')
        if quarantine_count(ledger)>=QUARANTINE_LIMIT: raise RuntimeError('quarantine_circuit_open')
        if STOP.exists(): atomic(PROGRESS,{'state':'stopped','updated_at':utc(),'pending_transaction':False}); return 0
        if not scheduler_active(): atomic(PROGRESS,{'state':'scheduler_not_running','updated_at':utc(),'pending_transaction':False}); return 0
        ready=call_worker('snapshot')
        if ready.get('status')!='snapshot_ready': raise RuntimeError('snapshot_audit_not_ready')
        check_index()
        while True:
            if STOP.exists(): atomic(PROGRESS,{'state':'stopped','updated_at':utc(),'pending_transaction':False}); return 0
            active=scheduler_active()
            batch,skipped=scan_bounded()
            if skipped:
                ledger.update(skipped); atomic(LEDGER,ledger)
            if batch:
                ids,baseline,outcomes=eligible_ids(batch)
                quarantined={rid:value for rid,value in outcomes.items() if isinstance(value,dict) and value.get('outcome')=='quarantined_evidence'}
                consecutive=quarantine_count(ledger)+len(quarantined)
                if consecutive>=QUARANTINE_LIMIT:
                    for rid,sha in batch:
                        if rid in quarantined: ledger[rid]={'sha256':sha,**quarantined[rid]}
                    ledger[CONTROL]={'consecutive':QUARANTINE_LIMIT}; atomic(LEDGER,ledger)
                    atomic(PROGRESS,{'state':'error','pending_transaction':False,'reason':'quarantine_circuit_open','updated_at':utc(),**progress_summary(ledger)})
                    raise RuntimeError('quarantine_circuit_open')
                if ids:
                    if overlay_sha()!=baseline: raise RuntimeError('overlay_changed_before_merge')
                    # Preserve the entire batch and deferred outcomes for crash reconciliation.
                    journal={'pending_transaction':True,'baseline_sha256':baseline,'record_ids':ids,
                             'batch':batch,'deferred_outcomes':outcomes,'updated_at':utc(),**progress_summary(ledger)}
                    atomic(PROGRESS,{'state':'merging',**journal})
                    merged=call_worker('merge',ids,baseline)
                    if merged.get('status')!='verified_merge' or merged.get('baseline_sha256')!=baseline:
                        raise RuntimeError('merge_failed_or_baseline_mismatch')
                    after=overlay_sha()
                    atomic(PROGRESS,{'state':'refreshing',**journal,'post_merge_sha256':after})
                    refresh_index(after)
                for rid,sha in batch:
                    outcome={'outcome':'merged_verified_static'} if rid in ids else outcomes[rid]
                    if isinstance(outcome,str): outcome={'outcome':outcome}
                    ledger[rid]={'sha256':sha,**outcome}
                ledger[CONTROL]={'consecutive':0 if ids else consecutive}
                atomic(LEDGER,ledger)
                atomic(PROGRESS,{'state':'waiting' if active else 'final_scan','pending_transaction':False,'processed_results':len(ledger)-1,'updated_at':utc(),**progress_summary(ledger)})
                continue
            if not active:
                # A second scan after confirmed lock release is the final scan.
                final,extra=scan_bounded()
                if extra: ledger.update(extra); atomic(LEDGER,ledger)
                if final: continue
                check_index()
                atomic(PROGRESS,{'state':'finished','pending_transaction':False,'processed_results':len(ledger)-(1 if CONTROL in ledger else 0),'updated_at':utc(),**progress_summary(ledger)}); return 0
            atomic(PROGRESS,{'state':'waiting','pending_transaction':False,'processed_results':len(ledger)-(1 if CONTROL in ledger else 0),'updated_at':utc(),**progress_summary(ledger)})
            time.sleep(POLL)

def record_error(exc):
    # A second rejected coordinator must never clobber the live owner's state.
    if isinstance(exc,RuntimeError) and str(exc)=='coordinator_already_running': return
    old=json.loads(PROGRESS.read_text(encoding='utf-8')) if PROGRESS.exists() else {}
    if not isinstance(old,dict): raise ValueError('invalid_progress')
    safe={'snapshot_audit_not_ready','snapshot_self_check_failed','expected_baseline_interface_missing',
          'pending_transaction_requires_reconciliation','audit_rights_or_integrity_error','overlay_changed_before_merge',
          'overlay_changed_before_rebuild','overlay_changed_during_rebuild','overlay_changed_during_coverage',
          'overlay_changed_after_checks','merge_failed_or_baseline_mismatch','operation_timeout_or_interrupted',
          'operation_failed','operation_output_oversized','operation_output_error','operation_invalid_json',
          'operation_invalid_result','queue_identity_changed','quarantine_circuit_open'}
    reason=str(exc) if isinstance(exc,RuntimeError) and str(exc) in safe else 'internal_error'
    old.update(state='error',pending_transaction=bool(old.get('pending_transaction')),
               category=type(exc).__name__,reason=reason,updated_at=utc())
    if isinstance(exc,OperationError): old['operation']=exc.operation
    else: old.pop('operation',None)
    if isinstance(exc,OperationError) and exc.worker_category: old['worker_exception_type']=exc.worker_category
    else: old.pop('worker_exception_type',None)
    if isinstance(exc,OperationError) and exc.worker_stage: old['worker_exception_stage']=exc.worker_stage
    else: old.pop('worker_exception_stage',None)
    atomic(PROGRESS,old)


if __name__=='__main__':
    if sys.argv[1:]==['--overlay-worker']:
        try:
            path=ROOT/'docs/research/research-findings.jsonl'; require_project_path(path)
            with path.open('rb') as source: raw=source.read(128*1024*1024+1)
            if len(raw)>128*1024*1024: raise ValueError('oversized_overlay')
            print(json.dumps({'sha256':digest(raw)}))
        except (OSError,ValueError,TypeError,RuntimeError):
            print(json.dumps({'status':'error','error_code':'overlay_failed'})); raise SystemExit(1)
    elif sys.argv[1:]==['--scan-worker']:
        try:
            for path in (RUN,RESULTS,LEDGER): require_project_path(path)
            if LEDGER.exists() and LEDGER.stat().st_size>2*1024*1024: raise ValueError('oversized_ledger')
            ledger=json.loads(LEDGER.read_text(encoding='utf-8')) if LEDGER.exists() else {}
            if not isinstance(ledger,dict): raise ValueError('invalid_ledger')
            batch,skipped=scan(ledger)
            print(json.dumps({'batch':batch,'skipped':skipped},ensure_ascii=True,sort_keys=True))
        except (OSError,ValueError,TypeError,KeyError,RuntimeError):
            print(json.dumps({'status':'error','error_code':'scan_failed'})); raise SystemExit(1)
    elif len(sys.argv)==3 and sys.argv[1]=='--worker':
        try:
            request=json.loads(sys.argv[2]); result=worker(request['mode'],request.get('ids',[]),request.get('expected'))
            print(json.dumps(result,ensure_ascii=True,sort_keys=True))
        except Exception as exc:
            safe={'snapshot_audit_not_ready','snapshot_self_check_failed','expected_baseline_interface_missing'}
            code=str(exc) if isinstance(exc,RuntimeError) and str(exc) in safe else 'worker_error'
            category=type(exc).__name__ if type(exc).__name__ in SAFE_WORKER_EXCEPTIONS else 'Other'
            stage=getattr(exc,'eog_stage',None) if category=='PermissionError' else None
            if not isinstance(stage,str) or stage not in SAFE_WORKER_STAGES: stage=None
            print(json.dumps({'status':'error','category':category,'stage':stage,'error_code':code})); raise SystemExit(1)
    else:
        if len(sys.argv)!=1: raise SystemExit('Usage: nemotron_import_coordinator.py')
        try: raise SystemExit(main())
        except (OSError,ValueError,TypeError,KeyError,RuntimeError) as exc:
            try: record_error(exc)
            except (OSError,ValueError,TypeError): pass
            print('Coordinator stopped:',type(exc).__name__,flush=True); raise SystemExit(1)
