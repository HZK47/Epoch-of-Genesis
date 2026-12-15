"""Finite single-worker queue for unmerged GitHub README source captures."""
from __future__ import annotations
import argparse,hashlib,json,os,re,subprocess,sys,threading,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import github_readme_capture as capture,modrinth_capture_queue as common,nvidia_mcp,run_bounded
from nemotron_import_coordinator import require_project_path

STATE=ROOT/'.cache/agent/github-readme-queue'
WORKER=ROOT/'tools/agent/github_readme_capture.py'
LIMIT=65536;TIMEOUT=360
RETRYABLE={'provider_unavailable','provider_rate_deferred','provider_rate_limited','provider_attestation_unavailable','worker_timeout'}
CIRCUIT=RETRYABLE|{'provider_blocked'}
SHA=re.compile(r'^[0-9a-f]{64}$')


def safe(path):
    require_project_path(path)
    if path.is_symlink():raise ValueError('unsafe_path')
    return path
def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path,limit=LIMIT):return common.read_json(path,limit)
def atomic(path,value):common.atomic(path,value)
def rawfile(path,limit):
    safe(path)
    if not path.is_file() or path.stat().st_size>limit:raise ValueError('missing_or_unsafe_input')
    with path.open('rb') as stream:raw=stream.read(limit+1)
    if len(raw)>limit:raise ValueError('missing_or_unsafe_input')
    return raw


def prepare():
    raw=rawfile(capture.QUEUE,8*1024*1024);source=capture.storage.parse(raw)
    if not isinstance(source,dict) or source.get('schema')!='eog-github-release-queue/v1' or not isinstance(source.get('records'),list) or len(source['records'])>10000:raise ValueError('invalid_discovery_queue')
    seen=set();items=[]
    for row in source['records']:
        if not isinstance(row,dict):raise ValueError('invalid_discovery_item')
        rid=row.get('record_id')
        if not isinstance(rid,str) or not capture.RID.fullmatch(rid) or rid in seen:raise ValueError('invalid_discovery_identity')
        seen.add(rid);project=row.get('source');reason=None;digest=None
        if row.get('deferred_reason') or not isinstance(project,dict):reason='discovery_deferred'
        else:
            try:
                result_raw=rawfile(capture.RESULTS/(rid.replace(':','-')+'.json'),2*1024*1024)
                result=capture.storage.parse(result_raw)
                if not isinstance(result,dict) or result.get('record_id')!=rid or result.get('project')!=project:reason='discovery_result_mismatch'
                elif result.get('status') not in ('source_leads_only','source_partial'):reason='discovery_source_unavailable'
                else:digest=sha(result_raw)
            except (OSError,ValueError,UnicodeError):reason='discovery_result_unavailable'
        items.append({'record_id':rid,'discovery_item':row,'discovery_result_sha256':digest,'deferred_reason':reason})
    return {'schema':'eog-github-readme-queue/v1','created_at':common.utc(),'discovery_queue_sha256':sha(raw),'items':items}


def validate(queue):
    if not isinstance(queue,dict) or queue.get('schema')!='eog-github-readme-queue/v1' or not SHA.fullmatch(str(queue.get('discovery_queue_sha256',''))) or not isinstance(queue.get('items'),list) or len(queue['items'])>10000:raise ValueError('invalid_queue')
    seen=set()
    for job in queue['items']:
        if not isinstance(job,dict):raise ValueError('invalid_job')
        rid=job.get('record_id');item=job.get('discovery_item')
        if not isinstance(rid,str) or not capture.RID.fullmatch(rid) or rid in seen or not isinstance(item,dict) or item.get('record_id')!=rid:raise ValueError('invalid_job_identity')
        seen.add(rid);reason=job.get('deferred_reason');digest=job.get('discovery_result_sha256')
        if reason is None:
            if not isinstance(digest,str) or not SHA.fullmatch(digest) or not isinstance(item.get('source'),dict):raise ValueError('invalid_job_provenance')
        elif not isinstance(reason,str) or not re.fullmatch('[a-z0-9_]{1,80}',reason) or digest is not None:raise ValueError('invalid_deferral')


def current(queue,job):
    if sha(rawfile(capture.QUEUE,8*1024*1024))!=queue['discovery_queue_sha256']:raise ValueError('discovery_queue_changed')
    path=capture.RESULTS/(job['record_id'].replace(':','-')+'.json')
    if sha(rawfile(path,2*1024*1024))!=job['discovery_result_sha256']:raise ValueError('discovery_result_changed')
    actual,_=capture.entry(job['record_id'])
    if actual!=job['discovery_item']:raise ValueError('discovery_identity_changed')
    capture.guard(actual,capture.policy_digest())


def invoke(job):
    proc=subprocess.Popen([sys.executable,str(WORKER),'--record-id',job['record_id']],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    data=bytearray();overflow=threading.Event()
    def collect():
        try:
            while True:
                block=proc.stdout.read(4096)
                if not block:return
                left=LIMIT-len(data);data.extend(block[:left])
                if len(block)>left:overflow.set();return
        except OSError:return
    reader=threading.Thread(target=collect,daemon=True);reader.start();deadline=time.monotonic()+TIMEOUT;expired=False
    while proc.poll() is None and not overflow.is_set():
        if time.monotonic()>=deadline:expired=True;break
        try:proc.wait(timeout=.1)
        except subprocess.TimeoutExpired:pass
    if expired or overflow.is_set():run_bounded.stop_tree(proc)
    reader.join(timeout=2)
    if reader.is_alive() and os.name=='nt':
        import ctypes
        k=ctypes.WinDLL('kernel32',use_last_error=True);k.OpenThread.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_uint32];k.OpenThread.restype=ctypes.c_void_p;k.CancelSynchronousIo.argtypes=[ctypes.c_void_p];k.CloseHandle.argtypes=[ctypes.c_void_p]
        h=k.OpenThread(1,False,reader.native_id)
        if h:k.CancelSynchronousIo(h);k.CloseHandle(h)
        reader.join(timeout=2)
    if not reader.is_alive() and proc.stdout:proc.stdout.close()
    if expired:return {'status':'deferred','reason':'worker_timeout'}
    if overflow.is_set() or reader.is_alive():return {'status':'deferred','reason':'worker_output_limit'}
    try:result=json.loads(data.decode('utf8'))
    except (ValueError,UnicodeError):return {'status':'deferred','reason':'worker_invalid_output'}
    if not isinstance(result,dict):return {'status':'deferred','reason':'worker_invalid_output'}
    if proc.returncode==0 and result.get('status')=='captured_unverified_source' and result.get('record_id')==job['record_id']:
        a,b=result.get('response_sha256'),result.get('receipt_sha256');expected_scope=job['discovery_item']['source'].get('identity_scope')
        if isinstance(a,str) and SHA.fullmatch(a) and isinstance(b,str) and SHA.fullmatch(b) and result.get('identity_scope')==expected_scope and result.get('receipt')=='.cache/mod-research/source-captures/github-readme/receipts/'+b[:2]+'/'+b+'.json':return result
    reason=result.get('reason')
    if proc.returncode!=0 and result.get('status')=='deferred' and isinstance(reason,str) and re.fullmatch('[a-z0-9_]{1,80}',reason):return {'status':'deferred','reason':reason}
    return {'status':'deferred','reason':'worker_invalid_output'}


def work(queue,call=invoke):
    validate(queue);stop=STATE/'stop.requested';records={};counts={'total':len(queue['items']),'predeferred':0,'attempted':0,'captured_unverified_source':0,'deferred':0}
    for job in queue['items']:
        if job['deferred_reason']:counts['predeferred']+=1;continue
        path=STATE/'results'/(job['record_id'].replace(':','-')+'.json')
        if path.exists():
            rec=read(path)
            if rec.get('job')!=job or not isinstance(rec.get('attempts'),list) or len(rec['attempts'])>2:raise ValueError('result_identity_changed')
            if rec['attempts']:
                status=rec['attempts'][-1].get('status')
                if status not in ('captured_unverified_source','deferred'):raise ValueError('invalid_result')
                counts['attempted']+=1;counts[status]+=1
            records[job['record_id']]=rec
    def progress(status,rid=None,reason=None):atomic(STATE/'progress.json',{'status':status,'observed_at':common.utc(),'counts':dict(counts),'last_record_id':rid,'last_reason':reason})
    progress('running');circuit=0
    for pass_no in (0,1):
        for job in queue['items']:
            if stop.exists():progress('stopped');return 'stopped'
            if job['deferred_reason']:continue
            rid=job['record_id'];rec=records.get(rid,{'job':job,'attempts':[]});attempts=rec['attempts']
            if len(attempts)>=2 or (attempts and (pass_no==0 or attempts[-1].get('reason') not in RETRYABLE)):continue
            try:current(queue,job);outcome=call(job);current(queue,job)
            except (OSError,ValueError,TypeError,KeyError):outcome={'status':'deferred','reason':'discovery_identity_or_rights_changed'}
            if attempts:counts[attempts[-1]['status']]-=1
            else:counts['attempted']+=1
            attempts.append({'observed_at':common.utc(),**outcome});records[rid]=rec
            atomic(STATE/'results'/(rid.replace(':','-')+'.json'),rec);counts[outcome['status']]+=1
            reason=outcome.get('reason');progress('running',rid,reason)
            circuit=circuit+1 if reason in CIRCUIT else 0
            if circuit>=3:progress('circuit_breaker',rid,reason);return 'circuit_breaker'
    progress('queue_exhausted');return 'queue_exhausted'


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    for flag in ('prepare','work','resume','status','stop'):g.add_argument('--'+flag,action='store_true')
    a=p.parse_args()
    try:
        safe(STATE);STATE.mkdir(parents=True,exist_ok=True);safe(STATE)
        if a.stop:atomic(STATE/'stop.requested',{'requested_at':common.utc()});print('Stop requested.');return 0
        if a.status:
            path=STATE/'progress.json';print(json.dumps(read(path) if path.exists() else {'status':'not_started'}));return 0
        with nvidia_mcp.file_lock(safe(STATE/'worker.lock'),wait=1):
            if a.prepare:
                if (STATE/'queue.json').exists():raise ValueError('queue_already_exists')
                atomic(STATE/'queue.json',prepare());print('Queue prepared; no worker started.');return 0
            if a.resume:(STATE/'stop.requested').unlink(missing_ok=True)
            queue=read(STATE/'queue.json',8*1024*1024);status=work(queue);print(status)
            return 0 if status in ('stopped','queue_exhausted') else 2
    except (OSError,ValueError,TypeError,KeyError,TimeoutError) as exc:
        print('README queue deferred: '+str(exc),file=sys.stderr);return 2
if __name__=='__main__':raise SystemExit(main())
