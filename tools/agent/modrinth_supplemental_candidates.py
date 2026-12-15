"""Watch supplemental source captures and build unmerged candidates only."""
from __future__ import annotations
import argparse, hashlib, json, re, sys, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import modrinth_supplemental_queue as producer
import modrinth_candidate_queue as candidates
import modrinth_capture_queue as common
import modrinth_source_capture as capture
import nvidia_mcp
from nemotron_import_coordinator import require_project_path

STATE=ROOT/'.cache/agent/modrinth-supplemental-candidates'
SOURCE=ROOT/'.cache/agent/modrinth-supplemental-queue'
MAX_INPUT=16*1024*1024;POLL=2


def safe(path):
    require_project_path(path)
    if path.is_symlink():raise ValueError('unsafe_path')
    return path
def read(path,limit=65536):return common.read_json(path,limit)
def atomic(path,value):common.atomic(path,value)
def result_path(item):return STATE/'results'/(item['record_id'].replace(':','-')+'.json')
def source_path(item):return SOURCE/'results'/(item['record_id'].replace(':','-')+'.json')


def binding(expected):
    path=safe(SOURCE/'queue.json');before=path.stat()
    if before.st_size>MAX_INPUT:raise ValueError('invalid_source_queue')
    raw=path.read_bytes();parsed=read(path,MAX_INPUT);after=path.stat()
    if before.st_size!=after.st_size or before.st_mtime_ns!=after.st_mtime_ns or parsed!=expected or json.loads(raw)!=expected:raise ValueError('source_queue_changed')
    producer.validate(parsed)
    return {'schema':'eog-supplemental-candidate-binding/v1','queue_sha256':hashlib.sha256(raw).hexdigest(),'queue_mtime_ns':after.st_mtime_ns}


def captured(receipt,item):
    if not isinstance(receipt,dict) or receipt.get('item')!=item:return None
    attempts=receipt.get('attempts')
    if not isinstance(attempts,list) or not 0<len(attempts)<=2 or not isinstance(attempts[-1],dict):return None
    last=attempts[-1]
    if last.get('status')!='captured' or last.get('record_id')!=item['record_id']:return None
    pid,vid=last.get('project_id'),last.get('version_id')
    if not isinstance(pid,str) or not capture.ID.fullmatch(pid) or not isinstance(vid,str) or not capture.ID.fullmatch(vid):return None
    if item.get('project_id') is not None and (pid!=item['project_id'] or vid!=item['version_id']):return None
    return {'record_id':item['record_id'],'project_id':pid,'version_id':vid}


def tally(queue,min_mtime):
    counts={'total':len(queue['items']),'producer_captured':0,'producer_deferred':0,
            'candidate_attempted':0,'candidate_only':0,'candidate_deferred':0}
    found={}
    for item in queue['items']:
        src=source_path(item)
        if src.exists() and safe(src).stat().st_mtime_ns>=min_mtime:
            receipt=read(src);lead=captured(receipt,item)
            if lead:counts['producer_captured']+=1;found[item['record_id']]=lead
            elif isinstance(receipt,dict) and receipt.get('item')==item and isinstance(receipt.get('attempts'),list) and receipt['attempts'] and isinstance(receipt['attempts'][-1],dict) and receipt['attempts'][-1].get('status')=='deferred':counts['producer_deferred']+=1
        path=result_path(item)
        if path.exists():
            rec=read(path)
            if rec.get('item')!=item or not isinstance(rec.get('attempts'),list) or len(rec['attempts'])>2:raise ValueError('result_identity_changed')
            if rec['attempts']:
                status=rec['attempts'][-1].get('status')
                if status not in ('candidate_only','deferred'):raise ValueError('invalid_candidate_result')
                counts['candidate_attempted']+=1;counts['candidate_only' if status=='candidate_only' else 'candidate_deferred']+=1
    return counts,found


def progress(counts,status,rid=None,reason=None):
    atomic(STATE/'progress.json',{'status':status,'observed_at':common.utc(),'counts':dict(counts),'last_record_id':rid,'last_reason':reason})


def scan(queue,min_mtime,call=candidates.invoke):
    counts,found=tally(queue,min_mtime)
    for item in queue['items']:
        if (STATE/'stop.requested').exists():return 'stopped'
        rid=item['record_id'];lead=found.get(rid)
        if lead is None:continue
        path=result_path(item)
        rec=read(path) if path.exists() else {'item':item,'capture':lead,'attempts':[]}
        if rec.get('item')!=item or rec.get('capture')!=lead or not isinstance(rec.get('attempts'),list):raise ValueError('capture_identity_changed')
        attempts=rec['attempts']
        if len(attempts)>=2 or (attempts and attempts[-1].get('reason') not in ('input_changed_during_build','too_many_scope_labels')):continue
        outcome=call(lead)
        if attempts:counts['candidate_deferred']-=1
        else:counts['candidate_attempted']+=1
        attempts.append({'observed_at':common.utc(),**outcome});atomic(path,rec)
        counts['candidate_only' if outcome['status']=='candidate_only' else 'candidate_deferred']+=1
        progress(counts,'running',rid,outcome.get('reason'))
    return 'scanned'


def work(queue,call=candidates.invoke):
    producer.validate(queue);expected=binding(queue);bp=STATE/'binding.json'
    if bp.exists():
        if read(bp)!=expected:raise ValueError('source_queue_changed')
    else:atomic(bp,expected)
    min_mtime=expected['queue_mtime_ns'];lock=safe(SOURCE/'worker.lock')
    counts,_=tally(queue,min_mtime);progress(counts,'waiting_for_producer')
    while True:
        if binding(queue)!=expected:raise ValueError('source_queue_changed')
        if (STATE/'stop.requested').exists():
            counts,_=tally(queue,min_mtime);progress(counts,'stopped');return 'stopped'
        src_progress=SOURCE/'progress.json'
        if lock.exists() and src_progress.exists() and safe(src_progress).stat().st_mtime_ns>=min_mtime:
            pp=read(src_progress)
            if pp.get('status') not in ('running','stopped','queue_exhausted','circuit_breaker'):raise ValueError('invalid_producer_progress')
            try:
                # A held producer lock defines the final-scan boundary; a new
                # producer cannot resume until both final passes finish.
                with nvidia_mcp.file_lock(lock,wait=0):
                    for _ in range(2):
                        if binding(queue)!=expected:raise ValueError('source_queue_changed')
                        if scan(queue,min_mtime,call)=='stopped':
                            counts,_=tally(queue,min_mtime);progress(counts,'stopped');return 'stopped'
                    if binding(queue)!=expected:raise ValueError('source_queue_changed')
                    counts,_=tally(queue,min_mtime);progress(counts,'producer_exited_final_scan_complete');return 'producer_exited_final_scan_complete'
            except TimeoutError:
                if scan(queue,min_mtime,call)=='stopped':
                    counts,_=tally(queue,min_mtime);progress(counts,'stopped');return 'stopped'
        time.sleep(POLL)


def main():
    parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group(required=True)
    for flag in ('work','resume','status','stop'):group.add_argument('--'+flag,action='store_true')
    args=parser.parse_args()
    try:
        safe(STATE);STATE.mkdir(parents=True,exist_ok=True);safe(STATE)
        if args.stop:atomic(STATE/'stop.requested',{'requested_at':common.utc()});print('Stop requested.');return 0
        if args.status:
            p=STATE/'progress.json';print(json.dumps(read(p) if p.exists() else {'status':'not_started'}));return 0
        with nvidia_mcp.file_lock(safe(STATE/'worker.lock'),wait=1):
            if args.resume:(STATE/'stop.requested').unlink(missing_ok=True)
            queue=read(SOURCE/'queue.json',MAX_INPUT);status=work(queue);print(status);return 0
    except (OSError,ValueError,TypeError,KeyError,TimeoutError) as exc:
        print('Supplemental candidate queue deferred: '+str(exc),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
