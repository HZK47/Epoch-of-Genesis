"""Finite supplemental capture from explicit Modrinth links; candidate IDs are untrusted."""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys, threading, time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, ProxyHandler, build_opener

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights, excluded_project_discovery as discovery
import modrinth_source_capture as capture, modrinth_capture_queue as original
import nemotron_scheduler as scheduler, nvidia_mcp, run_bounded
from nemotron_import_coordinator import require_project_path

STATE=ROOT/'.cache/agent/modrinth-supplemental-queue'
ORIGINAL=ROOT/'.cache/agent/modrinth-source-queue/queue.json'
RESEARCH=ROOT/'docs/research/research-findings.jsonl'
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
BACKLOG=ROOT/'docs/research/artifact-acquisition-backlog.jsonl'
COVERAGE=ROOT/'docs/research/artifact-cache-coverage.jsonl'
SOURCE=re.compile(r'^https://(?:cdn\.modrinth\.com/data/|api\.modrinth\.com/maven/maven/modrinth/)([A-Za-z0-9]{8})/(?:versions/)?([A-Za-z0-9]{8})/')
SHA512=re.compile(r'^[a-f0-9]{128}$'); MAX_OUTPUT=65536; TIMEOUT=360


def sha(raw): return hashlib.sha256(raw).hexdigest()
def safe(path):
    require_project_path(path)
    if path.is_symlink(): raise ValueError('unsafe_path')
    return path
def atomic(path,value): original.atomic(path,value)
def read(path,limit=MAX_OUTPUT): return original.read_json(path,limit)
def rows(path): return scheduler.read_rows(safe(path))
def cache_source(url):
    if not isinstance(url,str): return None
    match=SOURCE.match(url)
    return (match.group(1),match.group(2)) if match else None


def queue():
    source=read(ORIGINAL,16*1024*1024);original.validate_queue(source)
    current=rows(RESEARCH);policy=artifact_rights.load_current_policy()
    held,held_slugs=scheduler.held_records(current,policy)
    catalog=rows(CATALOG)+rows(BACKLOG); coverage=rows(COVERAGE)
    cat={};cached={}
    for row in catalog:
        candidate=cache_source(row.get('source_url'))
        if candidate and row.get('upstream_checksum_algorithm')=='sha512' and SHA512.fullmatch(str(row.get('upstream_checksum',''))):
            cat.setdefault(row.get('record_id'),set()).add(candidate)
    for row in coverage:
        if row.get('type')!='record': continue
        for c in row.get('candidates',[]):
            candidate=cache_source(c.get('source_url')) if isinstance(c,dict) else None
            if candidate and c.get('checksum_validation')=='local_sha256_and_receipt_sha512': cached.setdefault(row.get('record_id'),set()).add(candidate)
    items=[]
    for item in source['items']:
        if item.get('deferred_reason') not in ('missing_provider_metadata','no_target_version_candidate'): continue
        rid=item['record_id']; matches=[r for r in current if r.get('record_id')==rid]
        match=scheduler.SLUG.fullmatch(item['source_link'])
        identity_changed=len(matches)!=1 or any(matches[0].get(k,'')!=item[k] for k in ('name','research_list','source_link')) or not match
        is_held=rid in held or bool(match and match.group(1).lower() in held_slugs)
        choices=cat.get(rid,set()) or cached.get(rid,set())
        # Multiple project IDs are ambiguous; never infer one by name.
        pids={pid for pid,_ in choices}
        lead=sorted(choices)[0] if len(pids)==1 and not identity_changed and not is_held else None
        items.append({'record_id':rid,'name':item['name'],'research_list':item['research_list'],'source_link':item['source_link'],
                      'project_id':lead[0] if lead else None,'version_id':lead[1] if lead else None,
                      'lead_origin':'identity_changed' if identity_changed else ('rights_held' if is_held else ('catalog' if lead and rid in cat else ('coverage' if lead else ('ambiguous_project_ids' if choices else 'explicit_slug_lookup'))))})
    return {'schema':'eog-modrinth-supplemental/v1','created_at':capture.utc(),'original_queue_sha256':sha(safe(ORIGINAL).read_bytes()),'items':items}


def current_identity(item):
    records=rows(RESEARCH);found=[r for r in records if r.get('record_id')==item['record_id']]
    if len(found)!=1 or any(found[0].get(k,'')!=item[k] for k in ('name','research_list','source_link')): raise ValueError('record_identity_changed')
    match=scheduler.SLUG.fullmatch(item['source_link'])
    if not match: raise ValueError('explicit_modrinth_source_required')
    policy=artifact_rights.load_current_policy();held,slugs=scheduler.held_records(records,policy)
    if item['record_id'] in held or match.group(1).lower() in slugs: raise ValueError('rights_held')
    return {'slug':match.group(1),'policy':sha(json.dumps(policy,sort_keys=True,default=sorted,separators=(',',':')).encode())}


def fetch(url,guard,opener=None):
    client=opener or build_opener(ProxyHandler({}),capture.NoRedirect())
    for attempt in range(2):
        try:
            guard();scheduler.reserve_provider();guard()
            request=Request(url,headers={'User-Agent':'EpochsOfGenesisResearch/1.0','Accept':'application/json'})
            with client.open(request,timeout=15) as response:
                if response.geturl()!=url: raise ValueError('unsafe_redirect')
                deadline=time.monotonic()+30; out=bytearray()
                while True:
                    if time.monotonic()>deadline: raise TimeoutError()
                    block=response.read(min(65536,capture.LIMIT+1-len(out)))
                    if not block: break
                    out.extend(block)
                    if len(out)>capture.LIMIT: raise ValueError('response_too_large')
            guard();return bytes(out)
        except HTTPError as e:
            guard()
            if e.code in (401,403): raise ValueError('provider_blocked') from None
            if e.code==429: raise ValueError('provider_rate_limited') from None
            if e.code not in (500,502,503,504) or attempt: raise ValueError('provider_http_'+str(e.code)) from None
        except (URLError,TimeoutError,OSError):
            guard()
            if attempt: raise ValueError('provider_unavailable') from None
        time.sleep(1)
    raise ValueError('provider_unavailable')


def retain(raw,item,pid,kind,url):
    digest=sha(raw);root=STATE/'metadata';target=safe(root/'objects'/digest[:2]/(digest+'.json'))
    capture.immutable(target,raw)
    receipt={'schema':'eog-supplemental-source/v1','record_id':item['record_id'],'source_link':item['source_link'],
             'project_id':pid,'scope':kind,'source_url':url,'observed_at':capture.utc(),'response_sha256':digest,'size_bytes':len(raw)}
    payload=(json.dumps(receipt,sort_keys=True,separators=(',',':'))+'\n').encode('ascii');receipt_sha=sha(payload)
    capture.immutable(safe(root/'receipts'/receipt_sha[:2]/(receipt_sha+'.json')),payload)


def discover(item,opener=None):
    initial=current_identity(item)
    def guard():
        if current_identity(item)!=initial: raise ValueError('record_identity_changed')
    slug=initial['slug']; project_url='https://api.modrinth.com/v2/project/'+quote(slug,safe='')
    raw=fetch(project_url,guard,opener);data=capture.parse(raw)
    if not isinstance(data,dict) or not isinstance(data.get('id'),str) or not capture.ID.fullmatch(data['id']): raise ValueError('invalid_project_response')
    pid=data['id'];capture.validate(raw,'project',pid,'AAAAAAAA',slug.lower())
    identity=capture.identity(item['record_id'],pid);guard()
    def project_guard():
        guard()
        if capture.identity(item['record_id'],pid)!=identity: raise ValueError('record_identity_changed')
    project_guard();retain(raw,item,pid,'project_slug',project_url)
    version_url='https://api.modrinth.com/v2/project/'+pid+'/version?game_versions=%5B%221.21.1%22%5D&loaders=%5B%22neoforge%22%5D'
    raw=fetch(version_url,project_guard,opener);data=capture.parse(raw)
    if not isinstance(data,list) or len(data)>5000: raise ValueError('invalid_versions_response')
    eligible=[]
    for v in data:
        if not isinstance(v,dict) or v.get('project_id')!=pid: continue
        vid=v.get('id')
        if isinstance(vid,str) and capture.ID.fullmatch(vid) and isinstance(v.get('game_versions'),list) and '1.21.1' in v['game_versions'] and isinstance(v.get('loaders'),list) and 'neoforge' in v['loaders']: eligible.append(vid)
    project_guard();retain(raw,item,pid,'version_list',version_url)
    if not eligible: raise ValueError('no_target_version_candidate')
    return pid,sorted(set(eligible))[0]


def perform(item):
    current_identity(item)
    if item['lead_origin'] in ('ambiguous_project_ids','rights_held','identity_changed'): raise ValueError(item['lead_origin'])
    pid,vid=item['project_id'],item['version_id']
    if not pid: pid,vid=discover(item)
    capture.identity(item['record_id'],pid)
    capture.capture(item['record_id'],pid,vid)
    return {'status':'captured','record_id':item['record_id'],'project_id':pid,'version_id':vid}


def invoke(item):
    args=[sys.executable,str(Path(__file__).resolve()),'--item',item['record_id']]
    proc=subprocess.Popen(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    out=bytearray();overflow=threading.Event()
    def collect():
        try:
            while True:
                chunk=proc.stdout.read(4096)
                if not chunk:return
                left=MAX_OUTPUT-len(out);out.extend(chunk[:left])
                if len(chunk)>left:overflow.set();return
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
    try:result=json.loads(out.decode('utf8'))
    except (ValueError,UnicodeError):return {'status':'deferred','reason':'worker_invalid_output'}
    if not isinstance(result,dict):return {'status':'deferred','reason':'worker_invalid_output'}
    if proc.returncode==0 and result.get('status')=='captured' and result.get('record_id')==item['record_id'] and all(isinstance(result.get(k),str) and capture.ID.fullmatch(result[k]) for k in ('project_id','version_id')):return result
    reason=result.get('reason')
    if proc.returncode!=0 and result.get('status')=='deferred' and isinstance(reason,str) and re.fullmatch('[a-z0-9_]{1,80}',reason):return {'status':'deferred','reason':reason}
    return {'status':'deferred','reason':'worker_invalid_output'}


def validate(q):
    if not isinstance(q,dict) or q.get('schema')!='eog-modrinth-supplemental/v1' or not isinstance(q.get('items'),list) or len(q['items'])>10000:raise ValueError('invalid_queue')
    seen=set()
    for item in q['items']:
        if not isinstance(item,dict):raise ValueError('invalid_item')
        rid=item.get('record_id')
        if not isinstance(rid,str) or not capture.RID.fullmatch(rid) or rid in seen:raise ValueError('invalid_record_id')
        seen.add(rid)
        if not isinstance(item.get('name'),str) or item.get('research_list')!=rid.split(':')[0] or not isinstance(item.get('source_link'),str) or not scheduler.SLUG.fullmatch(item['source_link']):raise ValueError('invalid_item_identity')
        pid,vid=item.get('project_id'),item.get('version_id')
        if (pid is None)!=(vid is None) or (pid is not None and (not isinstance(pid,str) or not capture.ID.fullmatch(pid) or not isinstance(vid,str) or not capture.ID.fullmatch(vid))):raise ValueError('invalid_candidate_id')
        if item.get('lead_origin') not in ('catalog','coverage','ambiguous_project_ids','explicit_slug_lookup','rights_held','identity_changed'):raise ValueError('invalid_lead')


def work(q,call=invoke):
    validate(q);stop=STATE/'stop.requested';counts={'total':len(q['items']),'attempted':0,'captured':0,'deferred':0};records={}
    for item in q['items']:
        p=STATE/'results'/(item['record_id'].replace(':','-')+'.json')
        if p.exists():
            r=read(p)
            if r.get('item')!=item or not isinstance(r.get('attempts'),list) or len(r['attempts'])>2:raise ValueError('result_identity_changed')
            if r['attempts']:
                status=r['attempts'][-1].get('status')
                if status not in ('captured','deferred'):raise ValueError('invalid_result')
                counts['attempted']+=1;counts[status]+=1
            records[item['record_id']]=r
    def progress(status,rid=None,reason=None):atomic(STATE/'progress.json',{'status':status,'observed_at':capture.utc(),'counts':dict(counts),'last_record_id':rid,'last_reason':reason})
    progress('running');circuit=0
    for pass_no in (0,1):
        for item in q['items']:
            if stop.exists():progress('stopped');return 'stopped'
            rid=item['record_id'];r=records.get(rid,{'item':item,'attempts':[]});attempts=r['attempts']
            if len(attempts)>=2 or (attempts and (pass_no==0 or attempts[-1].get('reason') not in ('provider_unavailable','provider_rate_limited','worker_timeout'))):continue
            outcome=call(item)
            if attempts:counts[attempts[-1]['status']]-=1
            else:counts['attempted']+=1
            attempts.append({'observed_at':capture.utc(),**outcome});records[rid]=r
            atomic(STATE/'results'/(rid.replace(':','-')+'.json'),r);counts[outcome['status']]+=1
            reason=outcome.get('reason');progress('running',rid,reason)
            circuit=circuit+1 if reason in ('provider_blocked','provider_rate_limited','provider_unavailable','worker_timeout') else 0
            if circuit>=3:progress('circuit_breaker',rid,reason);return 'circuit_breaker'
    progress('queue_exhausted');return 'queue_exhausted'


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    for flag in ('prepare','work','resume','status','stop'):g.add_argument('--'+flag,action='store_true')
    g.add_argument('--item',help=argparse.SUPPRESS);a=p.parse_args()
    try:
        safe(STATE);STATE.mkdir(parents=True,exist_ok=True);safe(STATE)
        if a.stop:atomic(STATE/'stop.requested',{'requested_at':capture.utc()});print('Stop requested.');return 0
        if a.status:
            path=STATE/'progress.json';print(json.dumps(read(path) if path.exists() else {'status':'not_started'}));return 0
        if a.item:
            q=read(STATE/'queue.json',16*1024*1024);validate(q);matches=[x for x in q['items'] if x['record_id']==a.item]
            if len(matches)!=1:raise ValueError('record_identity_unavailable')
            print(json.dumps(perform(matches[0]),sort_keys=True));return 0
        with nvidia_mcp.file_lock(safe(STATE/'worker.lock'),wait=1):
            if a.prepare:
                if (STATE/'queue.json').exists():raise ValueError('queue_already_exists')
                atomic(STATE/'queue.json',queue());print('Queue prepared; no worker started.');return 0
            if a.resume:(STATE/'stop.requested').unlink(missing_ok=True)
            q=read(STATE/'queue.json',16*1024*1024);status=work(q);print(status)
            return 0 if status in ('stopped','queue_exhausted') else 2
    except (OSError,ValueError,TypeError,KeyError,TimeoutError) as exc:
        reason=str(exc) if isinstance(exc,ValueError) and re.fullmatch('[a-z0-9_]{1,80}',str(exc)) else 'supplemental_error'
        if a.item:print(json.dumps({'status':'deferred','reason':reason}))
        else:print('Supplemental queue deferred: '+reason,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
