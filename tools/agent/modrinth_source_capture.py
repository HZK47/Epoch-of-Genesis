"""Capture identity-scoped Modrinth API bytes, without canonical research merges.

Run under tools/agent/run_bounded.py; storage is private project-local cache.
The user-supplied provider IDs are candidates, not independently selected mods.
"""
from __future__ import annotations
import argparse, contextlib, hashlib, json, os, re, sys, tempfile, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights
import excluded_project_discovery as discovery
import nemotron_scheduler as scheduler
import nvidia_mcp
import nemotron_rights_state_gate as state_gate
import nemotron_rights_prefilter as rights_prefilter

CACHE=ROOT/'.cache/mod-research/source-captures/modrinth'
ID=re.compile(r'^[A-Za-z0-9]{8}$')
RID=re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$')
SHA=re.compile(r'^[0-9a-f]{64}$')
LIMIT=4*1024*1024
GAME='1.21.1'
LOADER='neoforge'

def sha(data): return hashlib.sha256(data).hexdigest()
def utc(): return datetime.now(timezone.utc).isoformat(timespec='seconds')
def no_duplicates(pairs):
    out={}
    for k,v in pairs:
        if k in out: raise ValueError('duplicate_json_key')
        out[k]=v
    return out
def parse(data):
    return json.loads(data.decode('utf-8'),object_pairs_hook=no_duplicates)
def identity(rid,project_id):
    """Reload identity and the complete rights policy before every access."""
    rows=scheduler.read_rows(ROOT/'docs/research/research-findings.jsonl')
    matches=[r for r in rows if r.get('record_id')==rid]
    if len(matches)!=1: raise ValueError('record_identity_unavailable')
    row=matches[0]
    match=scheduler.SLUG.fullmatch(row.get('source_link') or '')
    if not match: raise ValueError('explicit_modrinth_source_required')
    policy=artifact_rights.load_current_policy()
    held,slugs=scheduler.held_records(rows,policy)
    catalog=scheduler.read_rows(artifact_rights.CATALOG_PATH)+scheduler.read_rows(artifact_rights.BACKLOG_PATH)
    if rid in held or match.group(1).lower() in slugs or project_id in discovery.held_projects(catalog,policy,rows):
        raise ValueError('rights_held')
    return {'record_id':rid,'name':row['name'],'research_list':row['research_list'],
            'source_link':row['source_link'],'source_slug':match.group(1).lower(),
            'policy':sha(json.dumps(policy,sort_keys=True,default=sorted,separators=(',',':')).encode())}

def check_candidate(rid,project_id,expected=None,gate_held=False):
    """Check joint current aliases before request, cached read and publication.

    An unmapped but otherwise unambiguous explicit slug may request its exact
    provider candidate solely to establish source identity; it remains an
    unselected source lead until the response itself is independently validated.
    """
    context=contextlib.nullcontext() if gate_held else state_gate.hold(wait=30)
    with context:
        current=identity(rid,project_id)
        if expected is not None and current!=expected:raise ValueError('capture_identity_changed')
        with rights_prefilter.guarded_metadata(ROOT) as gate:
            status=gate['statuses'].get(rid);scope=gate['scopes'].get(rid)
            if status=='held':raise ValueError('rights_held')
            if status!='allowed' and scope!='unmapped_modrinth_project':raise ValueError('rights_identity_unverified')
            candidate='modrinth:'+project_id.lower()
            if candidate in gate['held_keys']:raise ValueError('rights_held')
            known=set(gate['project_candidates'].get(rid,[]))
            if known and known!={candidate}:raise ValueError('candidate_project_ambiguous')
            rights_prefilter.check_unchanged(ROOT,gate,rid)
    return current

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl): return None

def fetch(url,guard,opener=None):
    if not re.fullmatch(r'https://api\.modrinth\.com/v2/(?:(?:project|version)/[A-Za-z0-9]{8}|project/[A-Za-z0-9]{8}/version\?game_versions=%5B%221\.21\.1%22%5D&loaders=%5B%22neoforge%22%5D)',url):
        raise ValueError('unsafe_endpoint')
    client=opener or build_opener(ProxyHandler({}),NoRedirect())
    for attempt in range(2):
        # The shared limiter can wait: validate both before and after the wait.
        guard()
        try:
            scheduler.reserve_provider()  # same lock/state as the live scheduler
        finally:
            guard()
        failure=None; raw=None
        try:
            req=Request(url,headers={'User-Agent':'EpochsOfGenesisResearch/1.0','Accept':'application/json'})
            with client.open(req,timeout=15) as response:
                if response.geturl()!=url: raise ValueError('unsafe_redirect')
                deadline=time.monotonic()+30; chunks=[]; size=0
                while True:
                    if time.monotonic()>deadline: raise TimeoutError('transfer_deadline')
                    chunk=response.read(min(65536,LIMIT+1-size))
                    if not chunk: break
                    size+=len(chunk)
                    if size>LIMIT: raise ValueError('response_too_large')
                    chunks.append(chunk)
            raw=b''.join(chunks)
        except (HTTPError,URLError,TimeoutError,OSError) as exc:
            failure=exc
        finally:
            # Fail closed even when the attempt failed and is otherwise retryable.
            guard()
        if failure is None: return raw
        if isinstance(failure,HTTPError):
            if failure.code in (401,403): raise ValueError('provider_blocked') from None
            if failure.code==429: raise ValueError('provider_rate_limited') from None
            if failure.code not in (500,502,503,504) or attempt: raise ValueError('provider_http_'+str(failure.code)) from None
        elif attempt:
            raise ValueError('provider_unavailable') from None
        time.sleep(1)
    raise ValueError('provider_unavailable')

def validate(raw,stage,project_id,version_id,source_slug):
    data=parse(raw)
    if not isinstance(data,dict): raise ValueError('invalid_response')
    if stage=='project':
        if data.get('id')!=project_id or not isinstance(data.get('slug'),str) or source_slug not in (data['slug'].lower(),project_id.lower()):
            raise ValueError('project_identity_mismatch')
    elif stage=='version':
        if data.get('id')!=version_id or data.get('project_id')!=project_id:
            raise ValueError('version_identity_mismatch')
        if not isinstance(data.get('game_versions'),list) or GAME not in data['game_versions']:
            raise ValueError('version_game_mismatch')
        if not isinstance(data.get('loaders'),list) or LOADER not in data['loaders']:
            raise ValueError('version_loader_mismatch')
    else: raise ValueError('invalid_stage')

def immutable(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.is_symlink(): raise ValueError('unsafe_cache_path')
    if path.exists():
        if not path.is_file() or path.stat().st_size!=len(data) or path.read_bytes()!=data: raise ValueError('cache_hash_mismatch')
        return
    fd,name=tempfile.mkstemp(prefix='.capture-',dir=path.parent); tmp=Path(name)
    try:
        with os.fdopen(fd,'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        try: os.link(tmp,path)
        except FileExistsError:
            if path.is_symlink() or path.stat().st_size!=len(data) or path.read_bytes()!=data: raise ValueError('cache_hash_mismatch')
    finally: tmp.unlink(missing_ok=True)

def atomic(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.state-',dir=path.parent); tmp=Path(name)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as f:
            json.dump(value,f,sort_keys=True,ensure_ascii=True); f.write('\n'); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally: tmp.unlink(missing_ok=True)


def validate_version_index(raw,project_id,version_id):
    data=parse(raw)
    if not isinstance(data,list) or len(data)>5000:raise ValueError('invalid_version_index')
    matches=[x for x in data if isinstance(x,dict) and x.get('id')==version_id]
    if len(matches)!=1:raise ValueError('candidate_version_unattested')
    row=matches[0]
    if row.get('project_id')!=project_id:raise ValueError('candidate_version_unattested')
    if not isinstance(row.get('game_versions'),list) or GAME not in row['game_versions']:raise ValueError('candidate_version_unattested')
    if not isinstance(row.get('loaders'),list) or LOADER not in row['loaders']:raise ValueError('candidate_version_unattested')


def version_index(rid,project_id,version_id,initial,state,state_path,opener=None):
    """Retain target-project version listing before any version-ID access."""
    from nemotron_import_coordinator import require_project_path
    url='https://api.modrinth.com/v2/project/'+project_id+'/version?game_versions=%5B%221.21.1%22%5D&loaders=%5B%22neoforge%22%5D'
    def guard():
        if identity(rid,project_id)!=initial:raise ValueError('capture_identity_changed')
        check_candidate(rid,project_id,initial)
    old=state['stages'].get('version_index')
    if old:
        with state_gate.hold(wait=30):
            check_candidate(rid,project_id,initial,gate_held=True)
            digest=old.get('sha256','');receipt_sha=old.get('receipt_sha256','')
            if not SHA.fullmatch(digest) or not SHA.fullmatch(receipt_sha):raise ValueError('invalid_receipt')
            receipt_file=CACHE/'receipts'/receipt_sha[:2]/(receipt_sha+'.json');require_project_path(receipt_file)
            if not receipt_file.is_file() or receipt_file.stat().st_size>16384:raise ValueError('invalid_receipt')
            receipt_raw=receipt_file.read_bytes()
            if sha(receipt_raw)!=receipt_sha or parse(receipt_raw)!={k:v for k,v in old.items() if k!='receipt_sha256'}:raise ValueError('invalid_receipt')
            expected={'record_id':rid,'project_id':project_id,'version_id':version_id,'source_link':initial['source_link'],
                      'policy_sha256':initial['policy'],'source_url':url,'lead_key':'modrinth:project_versions:'+project_id,
                      'scope':'version_index','game_version':GAME,'loader':LOADER}
            if any(old.get(k)!=v for k,v in expected.items()):raise ValueError('invalid_receipt')
            content=CACHE/'objects'/digest[:2]/(digest+'.json');require_project_path(content)
            if not content.is_file() or content.stat().st_size>LIMIT:raise ValueError('cache_hash_mismatch')
            raw=content.read_bytes()
            if sha(raw)!=digest or old.get('size_bytes')!=len(raw):raise ValueError('cache_hash_mismatch')
            validate_version_index(raw,project_id,version_id)
        return
    raw=fetch(url,guard,opener);validate_version_index(raw,project_id,version_id)
    with state_gate.hold(wait=30):
        if identity(rid,project_id)!=initial:raise ValueError('capture_identity_changed')
        check_candidate(rid,project_id,initial,gate_held=True)
        digest=sha(raw);content=CACHE/'objects'/digest[:2]/(digest+'.json');require_project_path(content);immutable(content,raw)
        receipt={'source_url':url,'lead_key':'modrinth:project_versions:'+project_id,'sha256':digest,
                 'size_bytes':len(raw),'observed_at':utc(),'scope':'version_index','record_id':rid,
                 'project_id':project_id,'version_id':version_id,'source_link':initial['source_link'],
                 'policy_sha256':initial['policy'],'game_version':GAME,'loader':LOADER}
        receipt_raw=json.dumps(receipt,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')
        receipt_sha=sha(receipt_raw);receipt_file=CACHE/'receipts'/receipt_sha[:2]/(receipt_sha+'.json')
        require_project_path(receipt_file);immutable(receipt_file,receipt_raw);receipt['receipt_sha256']=receipt_sha
        state['stages']['version_index']=receipt;atomic(state_path,state)

def capture(rid,project_id,version_id,opener=None,index_only=False):
    if not RID.fullmatch(rid) or not ID.fullmatch(project_id) or not ID.fullmatch(version_id):
        raise ValueError('invalid_id')
    # Resolve every cache component and reject junctions, including parent paths.
    from nemotron_import_coordinator import require_project_path
    require_project_path(CACHE)
    initial=identity(rid,project_id)
    state_path=CACHE/'state'/(rid.replace(':','-')+'--'+project_id+'--'+version_id+'.json')
    require_project_path(state_path)
    lock=nvidia_mcp.STATE/('source-capture-'+rid.replace(':','-')+'-'+project_id+'-'+version_id+'.lock')
    require_project_path(lock)
    with nvidia_mcp.file_lock(lock,wait=30):
        with state_gate.hold(wait=30):
            check_candidate(rid,project_id,initial,gate_held=True)
            if state_path.exists() and (not state_path.is_file() or state_path.stat().st_size>65536): raise ValueError('invalid_state')
            state=parse(state_path.read_bytes()) if state_path.exists() else {'identity':initial,'stages':{}}
        if not isinstance(state,dict): raise ValueError('invalid_state')
        if state.get('identity')!=initial or not isinstance(state.get('stages'),dict): raise ValueError('capture_identity_changed')
        for stage,provider_id in (('project',project_id),('version',version_id)):
            if identity(rid,project_id)!=initial: raise ValueError('capture_identity_changed')
            if stage=='version':
                version_index(rid,project_id,version_id,initial,state,state_path,opener)
                if index_only:
                    if identity(rid,project_id)!=initial:raise ValueError('capture_identity_changed')
                    check_candidate(rid,project_id,initial)
                    return {'status':'index_only','scope':'provider_project_version_list_only',
                            'record_id':rid,'project_id':project_id,'version_id':version_id,
                            'state':state_path.relative_to(ROOT).as_posix()}
            url='https://api.modrinth.com/v2/'+stage+'/'+provider_id
            old=state['stages'].get(stage)
            if old:
                with state_gate.hold(wait=30):
                    check_candidate(rid,project_id,initial,gate_held=True)
                    digest=old.get('sha256','')
                    if not SHA.fullmatch(digest): raise ValueError('invalid_receipt')
                    receipt_sha=old.get('receipt_sha256','')
                    if not SHA.fullmatch(receipt_sha): raise ValueError('invalid_receipt')
                    receipt_file=CACHE/'receipts'/receipt_sha[:2]/(receipt_sha+'.json')
                    require_project_path(receipt_file)
                    if not receipt_file.is_file() or receipt_file.stat().st_size>16384: raise ValueError('invalid_receipt')
                    receipt_raw=receipt_file.read_bytes()
                    if sha(receipt_raw)!=receipt_sha or parse(receipt_raw)!={k:v for k,v in old.items() if k!='receipt_sha256'}: raise ValueError('invalid_receipt')
                    content=CACHE/'objects'/digest[:2]/(digest+'.json')
                    require_project_path(content)
                    if not content.is_file() or content.stat().st_size>LIMIT: raise ValueError('cache_hash_mismatch')
                    raw=content.read_bytes()
                    if sha(raw)!=digest: raise ValueError('cache_hash_mismatch')
                    if old.get('source_url')!=url or old.get('lead_key')!='modrinth:'+stage+':'+provider_id: raise ValueError('invalid_receipt')
                    if (old.get('record_id')!=rid or old.get('project_id')!=project_id or old.get('version_id')!=version_id
                        or old.get('source_link')!=initial['source_link'] or old.get('policy_sha256')!=initial['policy']
                        or old.get('size_bytes')!=len(raw)): raise ValueError('invalid_receipt')
                    validate(raw,stage,project_id,version_id,initial['source_slug'])
                continue
            def guard():
                if identity(rid,project_id)!=initial:raise ValueError('capture_identity_changed')
                check_candidate(rid,project_id,initial)
            raw=fetch(url,guard,opener)
            validate(raw,stage,project_id,version_id,initial['source_slug'])
            with state_gate.hold(wait=30):
                # Recheck inside the shared publication gate: a record that
                # became held while fetching can never publish a new alias.
                if identity(rid,project_id)!=initial: raise ValueError('capture_identity_changed')
                check_candidate(rid,project_id,initial,gate_held=True)
                digest=sha(raw); content=CACHE/'objects'/digest[:2]/(digest+'.json')
                require_project_path(content); immutable(content,raw)
                receipt={'source_url':url,'lead_key':'modrinth:'+stage+':'+provider_id,'sha256':digest,
                         'size_bytes':len(raw),'observed_at':utc(),'scope':stage,
                         'record_id':rid,'project_id':project_id,'version_id':version_id,
                         'source_link':initial['source_link'],'policy_sha256':initial['policy'],
                         'game_version':GAME if stage=='version' else None,'loader':LOADER if stage=='version' else None}
                receipt_raw=json.dumps(receipt,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')
                receipt_sha=sha(receipt_raw); receipt_file=CACHE/'receipts'/receipt_sha[:2]/(receipt_sha+'.json')
                require_project_path(receipt_file); immutable(receipt_file,receipt_raw)
                receipt['receipt_sha256']=receipt_sha
                state['stages'][stage]=receipt; atomic(state_path,state)
        if identity(rid,project_id)!=initial: raise ValueError('capture_identity_changed')
        return {'status':'captured','record_id':rid,'project_id':project_id,'version_id':version_id,
                'state':state_path.relative_to(ROOT).as_posix(),'stages':state['stages']}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--record-id',required=True); p.add_argument('--project-id',required=True); p.add_argument('--version-id',required=True); p.add_argument('--index-only',action='store_true')
    args=p.parse_args()
    try: print(json.dumps(capture(args.record_id,args.project_id,args.version_id,index_only=args.index_only),sort_keys=True)); return 0
    except (OSError,ValueError,TypeError,KeyError,TimeoutError) as exc:
        print(json.dumps({'status':'deferred','reason':str(exc) if isinstance(exc,ValueError) and re.fullmatch('[a-z0-9_]{1,80}',str(exc)) else 'capture_error'})); return 1
if __name__=='__main__': raise SystemExit(main())
