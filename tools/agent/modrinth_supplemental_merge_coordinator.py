"""Finite, isolated adapter merging verified supplemental Modrinth candidates.

The primary merge engine is configured only in this process and its bounded
children. No running worker or its files are modified. No model/network calls.
"""
from __future__ import annotations
import argparse, contextlib, hashlib, json, os, re, sys, tempfile, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import modrinth_source_merge_coordinator as engine
import modrinth_supplemental_queue as supp_source
import modrinth_supplemental_candidates as supp_watch
import nvidia_mcp

STATE=ROOT/'.cache/agent/modrinth-supplemental-merge'
PROGRESS=STATE/'progress.json';LEDGER=STATE/'processed.json';STOP=STATE/'stop.requested'
PRIMARY_STATE=ROOT/'.cache/agent/modrinth-source-merge'
PRIMARY_PROGRESS=PRIMARY_STATE/'progress.json';PRIMARY_LEDGER=PRIMARY_STATE/'processed.json'
MAX_INPUT=16*1024*1024
_SNAPSHOT=None
MODULE_PATHS=(Path(__file__).resolve(),)+tuple(Path(module.__file__).resolve() for module in (
    engine,engine.builder,engine.builder.capture,
    engine.builder.capture.artifact_rights,engine.mod_index,engine.importer,
    engine.jar_coord,engine.watcher,engine.producer,supp_source,supp_watch,nvidia_mcp,
    engine.builder.capture.discovery,engine.builder.capture.discovery.release,
    engine.builder.capture.discovery.profiles,engine.jar_coord.run_bounded))

def digest(raw): return hashlib.sha256(raw).hexdigest()
def safe(path): engine.jar_coord.require_project_path(path); return path
def read(path,limit=MAX_INPUT): return engine.builder.read(safe(path),limit)
def parse(raw): return engine.builder.capture.parse(raw)
def atomic(path,value): engine.jar_coord.atomic(safe(path),value)

def module_manifest():
    return {path.relative_to(ROOT).as_posix():digest(read(path,2*1024*1024)) for path in MODULE_PATHS}

def require_code(snapshot):
    try: valid=isinstance(snapshot,dict) and module_manifest()==snapshot.get('module_sha256')
    except (OSError,ValueError): valid=False
    if not valid:raise ValueError('validation_code_changed')

def supplemental_completed():
    source=safe(supp_watch.SOURCE/'progress.json');watch=safe(supp_watch.STATE/'progress.json')
    if not source.exists() or not watch.exists(): return False
    p=parse(read(source,65536));w=parse(read(watch,65536))
    if not isinstance(p,dict) or not isinstance(w,dict): raise ValueError('invalid_producer_progress')
    return (p.get('status')=='queue_exhausted' and w.get('status')=='producer_exited_final_scan_complete'
            and watch.stat().st_mtime_ns>source.stat().st_mtime_ns)

def primary_snapshot(expected_modules=None):
    """Establish that the primary finite queue really finished under its locks."""
    current_modules=module_manifest()
    if expected_modules is not None and current_modules!=expected_modules:raise ValueError('validation_code_changed')
    if not PRIMARY_PROGRESS.exists(): return None
    raw_progress=read(PRIMARY_PROGRESS,1024*1024);progress=parse(raw_progress)
    if not isinstance(progress,dict): raise ValueError('invalid_primary_checkpoint')
    if progress.get('state')!='finished' or progress.get('pending_transaction') is not False: return None
    frozen,queue_sha=engine.frozen_candidates()
    if not PRIMARY_LEDGER.exists():
        if frozen['candidates'] or frozen.get('prequarantined') or progress.get('queue_sha256')!=queue_sha: return None
        return {'progress_sha256':digest(raw_progress),'ledger_sha256':None,'queue_sha256':queue_sha,'module_sha256':current_modules}
    raw_ledger=read(PRIMARY_LEDGER,MAX_INPUT);ledger=parse(raw_ledger)
    if not isinstance(ledger,dict): raise ValueError('invalid_primary_checkpoint')
    if progress.get('queue_sha256')!=queue_sha or ledger.get('queue_sha256')!=queue_sha: return None
    completed=ledger.get('completed');quarantined=ledger.get('quarantined')
    if not isinstance(completed,dict) or not isinstance(quarantined,dict): raise ValueError('invalid_primary_checkpoint')
    expected={entry['item']['record_id'] for entry in frozen['candidates']}|set(frozen.get('prequarantined',{}))
    if set(completed).intersection(quarantined) or set(completed).union(quarantined)!=expected:return None
    for entry in frozen['candidates']:
        rid=entry['item']['record_id'];sha=entry['result']['candidate_sha256']
        if completed.get(rid)==sha: continue
        hold=quarantined.get(rid)
        if not isinstance(hold,dict) or hold.get('status')!='quarantined' or hold.get('candidate_sha256')!=sha or hold.get('result_sha256')!=entry['result_sha256']: return None
    for rid,hold in frozen.get('prequarantined',{}).items():
        if quarantined.get(rid)!=hold: return None
    return {'progress_sha256':digest(raw_progress),'ledger_sha256':digest(raw_ledger),'queue_sha256':queue_sha,'module_sha256':current_modules}

def producer_snapshot_ok(snapshot):
    if not isinstance(snapshot,dict) or not supplemental_completed() or not engine.capture_completed() or not engine.jar_completed(): return False
    require_code(snapshot)
    try:
        expected=snapshot.get('ledger_sha256')
        ledger_ok=(not PRIMARY_LEDGER.exists()) if expected is None else digest(read(PRIMARY_LEDGER,MAX_INPUT))==expected
        if digest(read(PRIMARY_PROGRESS,1024*1024))!=snapshot.get('progress_sha256') or not ledger_ok:return False
        _,current_queue_sha=engine.frozen_candidates()
        return current_queue_sha==snapshot.get('queue_sha256')
    except (OSError,ValueError): return False

def check_supplemental_result(entry):
    item=entry['item']; original=item.get('supplemental_item'); source_sha=item.get('capture_receipt_sha256')
    if not isinstance(original,dict) or not isinstance(source_sha,str) or not engine.SHA.fullmatch(source_sha): raise ValueError('watcher_result_changed')
    queue=parse(read(supp_watch.SOURCE/'queue.json'));supp_source.validate(queue)
    if supp_watch.binding(queue)!=item.get('supplemental_binding') or original not in queue['items']: raise ValueError('watcher_result_changed')
    source_raw=read(supp_watch.source_path(original),65536)
    if digest(source_raw)!=source_sha: raise ValueError('watcher_result_changed')
    lead=supp_watch.captured(parse(source_raw),original)
    if lead!={'record_id':item['record_id'],'project_id':item['project_id'],'version_id':item['version_id']}: raise ValueError('watcher_result_changed')
    raw=read(supp_watch.result_path(original),65536)
    if digest(raw)!=entry['result_sha256']: raise ValueError('watcher_result_changed')
    rec=parse(raw)
    if not isinstance(rec,dict) or rec.get('item')!=original or rec.get('capture')!=lead: raise ValueError('watcher_result_changed')
    attempts=rec.get('attempts')
    if not isinstance(attempts,list) or not 1<=len(attempts)<=2 or not isinstance(attempts[-1],dict): raise ValueError('watcher_result_changed')
    if any(attempts[-1].get(k)!=v for k,v in entry['result'].items()): raise ValueError('watcher_result_changed')

def configure(snapshot):
    global _SNAPSHOT
    _SNAPSHOT=snapshot
    engine.STATE=STATE;engine.PROGRESS=PROGRESS;engine.LEDGER=LEDGER;engine.STOP=STOP
    engine.check_result_binding=check_supplemental_result
    engine.producers_completed=lambda: producer_snapshot_ok(snapshot)
    engine.call_worker=call_worker

def call_worker(mode,entries,baseline=None,queue_sha=None):
    require_code(_SNAPSHOT)
    request={'mode':mode,'entries':entries,'baseline':baseline,'queue_sha256':queue_sha,'upstream_snapshot':_SNAPSHOT}
    raw=json.dumps(request,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')
    if len(raw)>128*1024: raise ValueError('worker_request_too_large')
    safe(STATE);STATE.mkdir(parents=True,exist_ok=True);safe(STATE)
    fd,name=tempfile.mkstemp(prefix='.supp-worker-',suffix='.json',dir=STATE);path=Path(name)
    try:
        with os.fdopen(fd,'wb') as out:out.write(raw);out.flush();os.fsync(out.fileno())
        try:
            result=engine.jar_coord.operation('source_'+mode,engine.jar_coord.bounded,
              [sys.executable,str(Path(__file__).resolve()),'--worker-file',str(path),digest(raw)],1800,True)
        except engine.jar_coord.OperationError:
            require_code(_SNAPSHOT)
            raise
        require_code(_SNAPSHOT)
        if mode=='merge':
            provenance=result.get('supplemental_provenance');provenance_sha=result.get('supplemental_provenance_sha256');batch_sha=result.get('batch_sha256')
            if (not isinstance(provenance,str) or not isinstance(provenance_sha,str) or not engine.SHA.fullmatch(provenance_sha)
                or not isinstance(batch_sha,str) or not engine.SHA.fullmatch(batch_sha)):
                raise ValueError('supplemental_provenance_missing')
            expected='docs/research/inspections/verified-supplemental-'+batch_sha+'--'+provenance_sha+'.json'
            if provenance!=expected or digest(read(ROOT/provenance,128*1024))!=provenance_sha:raise ValueError('supplemental_provenance_invalid')
        return result
    finally:path.unlink(missing_ok=True)

def run_worker(request):
    snapshot=request.get('upstream_snapshot');configure(snapshot)
    require_code(snapshot)
    result=engine.run_worker(request)
    if request.get('mode')=='merge':
        # The parent journal is still pending. If binding/provenance fails after
        # the overlay write, return an error so recovery remains manual.
        if not producer_snapshot_ok(snapshot): raise ValueError('producer_completion_changed')
        records=[]
        for entry in request['entries']:
            check_supplemental_result(entry)
            item=entry['item'];r=entry['result']
            records.append({'record_id':item['record_id'],'project_id':item['project_id'],'version_id':item['version_id'],
              'capture_receipt_sha256':item['capture_receipt_sha256'],'watcher_result_sha256':entry['result_sha256'],
              'capture_receipt':supp_watch.source_path(item['supplemental_item']).relative_to(ROOT).as_posix(),
              'watcher_result':supp_watch.result_path(item['supplemental_item']).relative_to(ROOT).as_posix(),
              'candidate_sha256':r['candidate_sha256'],'candidate_manifest_sha256':r['manifest_sha256'],
              'candidate_manifest':r['manifest'],
              'supplemental_queue_sha256':item['supplemental_binding']['queue_sha256']})
        provenance={'schema':'eog-supplemental-source-provenance/v1','batch_sha256':result['batch_sha256'],
          'baseline_sha256':result['baseline_sha256'],'post_merge_sha256':result['post_merge_sha256'],
          'primary_queue_sha256':snapshot['queue_sha256'],'module_sha256':snapshot['module_sha256'],'records':records,
          'scope':'Literal source declarations only; not selection, runtime behavior or compatibility.'}
        data=(json.dumps(provenance,sort_keys=True,ensure_ascii=True,separators=(',',':'))+'\n').encode('ascii')
        path=safe(engine.INSPECTIONS/('verified-supplemental-'+result['batch_sha256']+'--'+digest(data)+'.json'))
        engine.importer.write_immutable(path,data)
        result['supplemental_provenance_sha256']=digest(data)
        result['supplemental_provenance']=path.relative_to(ROOT).as_posix()
    return result

def frozen_candidates():
    queue=parse(read(supp_watch.SOURCE/'queue.json'));supp_source.validate(queue)
    binding=parse(read(supp_watch.STATE/'binding.json',65536))
    if supp_watch.binding(queue)!=binding: raise ValueError('producer_queue_changed')
    candidates=[];prequarantined={};deferred=0
    for original in queue['items']:
        rid=original['record_id'];source=safe(supp_watch.source_path(original));result_path=safe(supp_watch.result_path(original))
        if not source.exists() or source.stat().st_mtime_ns<binding['queue_mtime_ns']:deferred+=1;continue
        source_raw=read(source,65536)
        try: source_data=parse(source_raw);lead=supp_watch.captured(source_data,original)
        except (ValueError,UnicodeError): lead=None
        if lead is None:
            prequarantined[rid]={'status':'quarantined','category':'upstream_deferred','reason_code':'supplemental_capture_unavailable',
                                 'result_sha256':digest(source_raw),'candidate_sha256':None};continue
        if not result_path.exists() or result_path.stat().st_mtime_ns<binding['queue_mtime_ns']:deferred+=1;continue
        raw=read(result_path,65536)
        try:record=parse(raw)
        except (ValueError,UnicodeError):record=None
        if (not isinstance(record,dict) or record.get('item')!=original or record.get('capture')!=lead or
            not isinstance(record.get('attempts'),list) or not 1<=len(record['attempts'])<=2 or not isinstance(record['attempts'][-1],dict)):
            prequarantined[rid]={'status':'quarantined','category':'integrity_mismatch','reason_code':'watcher_result_changed',
                                 'result_sha256':digest(raw),'candidate_sha256':None};continue
        result=record['attempts'][-1]
        if result.get('status')=='deferred':
            reason=result.get('reason');category=engine.QUARANTINE.get(reason) if isinstance(reason,str) else None
            prequarantined[rid]={'status':'quarantined','category':category or 'upstream_deferred','reason_code':reason if category else 'upstream_deferred',
                                 'result_sha256':digest(raw),'candidate_sha256':None};continue
        item={'record_id':rid,'name':original['name'],'research_list':original['research_list'],'source_link':original['source_link'],
              'project_id':lead['project_id'],'version_id':lead['version_id'],'scope':'supplemental_candidate_only','deferred_reason':None,
              'supplemental_item':original,'capture_receipt_sha256':digest(source_raw),'supplemental_binding':binding}
        if not engine.valid_result(result,item):
            prequarantined[rid]={'status':'quarantined','category':'integrity_mismatch','reason_code':'invalid_candidate_result',
                                 'result_sha256':digest(raw),'candidate_sha256':None};continue
        result={k:result[k] for k in ('status','candidate','candidate_sha256','manifest','manifest_sha256','research_baseline_sha256')}
        candidates.append({'item':item,'result':result,'result_sha256':digest(raw)})
    frozen={'binding':binding,'candidates':candidates,'prequarantined':prequarantined,'deferred_count':deferred}
    return frozen,digest(json.dumps(frozen,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii'))

def run(resume=False):
    for path in (STATE,PROGRESS,LEDGER,STOP,supp_watch.STATE,supp_watch.SOURCE,PRIMARY_STATE):safe(path)
    STATE.mkdir(parents=True,exist_ok=True)
    with nvidia_mcp.file_lock(safe(STATE/'worker.lock'),wait=0):
        configure(None)
        try:
            startup_modules=module_manifest()
            if engine.existing_pending(PROGRESS):raise ValueError('pending_transaction_requires_review')
            if resume:STOP.unlink(missing_ok=True)
            atomic(PROGRESS,{'state':'waiting_for_producers','pending_transaction':False,'updated_at':engine.jar_coord.utc()})
            while True:
                if module_manifest()!=startup_modules:raise ValueError('validation_code_changed')
                if STOP.exists():atomic(PROGRESS,{'state':'stopped','pending_transaction':False});return 'stopped'
                stack=contextlib.ExitStack()
                try:
                    try:
                        # Release immediately when a producer has not finished so it can resume.
                        stack.enter_context(nvidia_mcp.file_lock(safe(supp_watch.STATE/'worker.lock'),wait=0))
                        stack.enter_context(nvidia_mcp.file_lock(safe(supp_watch.SOURCE/'worker.lock'),wait=0))
                        if not supplemental_completed():stack.close();time.sleep(2);continue
                        stack.enter_context(nvidia_mcp.file_lock(safe(PRIMARY_STATE/'worker.lock'),wait=0))
                        stack.enter_context(nvidia_mcp.file_lock(safe(engine.watcher.STATE/'worker.lock'),wait=0))
                        stack.enter_context(nvidia_mcp.file_lock(safe(engine.watcher.CAPTURE_STATE/'worker.lock'),wait=0))
                        if not engine.capture_completed():stack.close();time.sleep(2);continue
                        stack.enter_context(engine.jar_coord.coordinator_lock())
                        if engine.jar_coord.scheduler_active():stack.close();time.sleep(2);continue
                        stack.enter_context(nvidia_mcp.file_lock(safe(engine.jar_coord.SCHEDULER_LOCK),wait=0))
                        if not engine.jar_completed():stack.close();time.sleep(2);continue
                        pending,skipped=engine.jar_coord.scan_bounded()
                        if pending or skipped:stack.close();time.sleep(2);continue
                        snapshot=primary_snapshot(startup_modules)
                        if snapshot is None:stack.close();time.sleep(2);continue
                    except TimeoutError:
                        stack.close();time.sleep(2);continue
                    except RuntimeError as exc:
                        stack.close()
                        if str(exc)=='coordinator_already_running':time.sleep(2);continue
                        raise
                    configure(snapshot)
                    frozen,queue_sha=frozen_candidates()
                    return engine.process(frozen,queue_sha)
                finally:stack.close()
        except (OSError,ValueError,TypeError,KeyError,RuntimeError,TimeoutError) as exc:
            try:
                engine.checkpoint_error(exc)
                if isinstance(exc,ValueError) and str(exc)=='validation_code_changed':
                    old=parse(read(PROGRESS,1024*1024));old['reason']='validation_code_changed';atomic(PROGRESS,old)
            except (OSError,ValueError,TypeError):pass
            raise

def main():
    parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group(required=True)
    for flag in ('work','resume','status','stop'):group.add_argument('--'+flag,action='store_true')
    args=parser.parse_args();safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
    if args.status:print(json.dumps(parse(read(PROGRESS,1024*1024)) if PROGRESS.exists() else {'state':'not_started'}));return 0
    if args.stop:atomic(STOP,{'requested_at':engine.jar_coord.utc()});print('Stop requested.');return 0
    try:print(run(resume=args.resume));return 0
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,TimeoutError) as exc:
        print(json.dumps({'status':'stopped_on_error','category':type(exc).__name__}));return 1

if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--worker-file':
        try:
            path=Path(sys.argv[2]);safe(path)
            if not path.resolve().is_relative_to(STATE.resolve()) or not path.name.startswith('.supp-worker-') or path.suffix!='.json' or not engine.SHA.fullmatch(sys.argv[3]):raise ValueError('invalid_worker_request')
            raw=read(path,128*1024)
            if digest(raw)!=sys.argv[3]:raise ValueError('invalid_worker_request')
            request=parse(raw)
            print(json.dumps(run_worker(request),sort_keys=True))
        except Exception as exc:
            print(json.dumps({'status':'error','error_code':'worker_error','category':type(exc).__name__}));raise SystemExit(1)
    else:raise SystemExit(main())
