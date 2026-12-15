"""Resumable first-party GitHub release discovery; no JAR downloads or index writes.

Provider data are untrusted, scoped leads. Filename/labels do not establish game
version, loader, release rights or the identity of an unlinked manifest row.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,subprocess,sys,tempfile,threading,time
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,ProxyHandler
from urllib.error import HTTPError,URLError

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights,excluded_project_discovery as discovery,nemotron_evidence,nemotron_scheduler,nvidia_mcp

STATE=ROOT/'.cache/agent/github-release-discovery';QUEUE=STATE/'queue.json';RESULTS=STATE/'results';PROGRESS=STATE/'progress.json';STOP=STATE/'stop.requested'
RESEARCH=ROOT/'docs/research/research-findings.jsonl'
MAX_PAGE=2*1024*1024; MAX_PAGES=2; MAX_ITEMS=20; MAX_ASSETS=50; WORKER_TIMEOUT=360
PROJECT=re.compile(r'^/([A-Za-z0-9_.-]{1,100})/([A-Za-z0-9_.-]{1,100})/?$')
RELATED=re.compile(r'^/([A-Za-z0-9_.-]{1,100})/([A-Za-z0-9_.-]{1,100})(?:/releases(?:/tag/[A-Za-z0-9_.+-]{1,120})?|/issues(?:/[0-9]{1,12})?)?/?$')
PROVIDER=re.compile(r'^https://api\.modrinth\.com/v2/project/([A-Za-z0-9]{8})$')
CDN=re.compile(r'^https://cdn\.modrinth\.com/data/([A-Za-z0-9]{8})/versions/([A-Za-z0-9]{8})/')
MAVEN=re.compile(r'^https://api\.modrinth\.com/maven/maven/modrinth/([A-Za-z0-9]{8})/([A-Za-z0-9]{8})/')
SHA512=re.compile(r'^[0-9a-f]{128}$');SHA256=re.compile(r'^sha256:([0-9a-f]{64})$')

def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def sha(data):return hashlib.sha256(data).hexdigest()
def read_rows(p):return [json.loads(x) for x in p.read_text(encoding='utf-8-sig').splitlines() if x.strip()]
def ensure_state():
    root=ROOT.resolve();state=STATE.resolve(strict=False)
    if not state.is_relative_to(root) or STATE.is_symlink() or (hasattr(STATE,'is_junction') and STATE.is_junction()):raise ValueError('unsafe state directory')
    STATE.mkdir(parents=True,exist_ok=True)
def atomic(path,value):
    ensure_state()
    if not path.resolve(strict=False).is_relative_to(STATE.resolve()) or path.is_symlink():raise ValueError('unsafe state output')
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix='.github-discovery-',suffix='.tmp',dir=path.parent);tmp=Path(name)
    try:
        with os.fdopen(fd,'w',encoding='utf8',newline='\n') as f:json.dump(value,f,ensure_ascii=True,sort_keys=True,indent=2);f.write('\n');f.flush();os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if tmp.exists():tmp.unlink()
def github_repo(url):
    if not isinstance(url,str) or len(url)>2048:return None
    try:
        p=urlsplit(url);match=PROJECT.fullmatch(p.path)
        if p.scheme!='https' or p.hostname!='github.com' or p.username or p.password or p.port not in (None,443) or p.query or p.fragment or not match:return None
        owner,repo=match.groups()
        if owner in ('.','..') or repo in ('.','..'):return None
        return owner,repo[:-4] if repo.endswith('.git') else repo
    except ValueError:return None
def github_related_repo(url):
    """A linked repo/issue/release is a lead, never proof of row identity."""
    if not isinstance(url,str) or len(url)>2048:return None
    try:
        p=urlsplit(url);match=RELATED.fullmatch(p.path)
        if p.scheme!='https' or p.hostname!='github.com' or p.username or p.password or p.port not in (None,443) or p.query or p.fragment or not match:return None
        owner,repo=match.groups()
        if owner in ('.','..') or repo in ('.','..'):return None
        return owner,repo[:-4] if repo.endswith('.git') else repo
    except ValueError:return None
def candidate_source(row,catalog,policy,denied_projects=frozenset()):
    """Find creator-declared repository only for a source-linked catalog candidate.

    Provider profile and candidate are individually attributed, but the original
    source-less/CurseForge list identity is NOT proved by a name match.
    """
    direct=github_repo(row.get('source_link'))
    if direct:return {'owner':direct[0],'repo':direct[1],'origin':'original_explicit_github_project','identity_scope':'original_link_only'}
    results=[]
    for f in row.get('findings',[]):
        if not isinstance(f,dict) or f.get('field')!='provider_project_discovery_profile':continue
        match=PROVIDER.fullmatch(f.get('source_url',''));text=f.get('summary','');prefix='Provider project metadata: '
        if not match or not isinstance(text,str) or not text.startswith(prefix) or not text.endswith('.'):continue
        try:profile=json.loads(text[len(prefix):-1])
        except ValueError:continue
        repo=github_repo(profile.get('source_url')) if isinstance(profile,dict) else None
        if not repo:continue
        pid=match.group(1)
        if pid in denied_projects:continue
        for candidate in catalog:
            if candidate.get('record_id')!=row.get('record_id'):continue
            source=candidate.get('source_url','');source_match=CDN.match(source) or MAVEN.match(source)
            if not source_match or source_match.group(1)!=pid:continue
            if candidate.get('upstream_checksum_algorithm')!='sha512' or not SHA512.fullmatch(str(candidate.get('upstream_checksum',''))):continue
            try:artifact_rights.assert_allowed(candidate,policy)
            except (ValueError,TypeError):continue
            results.append({'owner':repo[0],'repo':repo[1],'origin':'provider_profile_for_catalog_candidate',
                'identity_scope':'candidate_only_original_list_identity_unconfirmed','provider_project_id':pid,
                'profile_source':f['source_url'],'candidate_sha256':candidate['sha256'],
                'profile_finding_sha256':sha(json.dumps(f,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')),
                'candidate_evidence_sha256':sha(json.dumps(candidate,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii'))})
    unique={(x['owner'].lower(),x['repo'].lower(),x['provider_project_id']):x for x in results}
    if len(unique)==1:return next(iter(unique.values()))
    # A source cited for an issue can belong to an interacting mod. Preserve it
    # only as a related-source lead, and defer if multiple repos are plausible.
    related={}
    for f in row.get('findings',[]):
        if not isinstance(f,dict):continue
        repo=github_related_repo(f.get('source_url'))
        if not repo:continue
        key=(repo[0].lower(),repo[1].lower())
        if key not in related:related[key]={'owner':repo[0],'repo':repo[1],'findings':[]}
        related[key]['findings'].append({'url':f['source_url'],'sha256':sha(json.dumps(f,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii'))})
    if len(related)!=1:return None
    item=next(iter(related.values()))
    return {'owner':item['owner'],'repo':item['repo'],'origin':'unconfirmed_related_finding_link',
            'identity_scope':'related_source_only_original_identity_unconfirmed',
            'supporting_findings':sorted(item['findings'],key=lambda x:(x['url'],x['sha256']))}
def held_ids(catalog,policy):return set(policy['record_ids'])|{x.get('record_id') for x in catalog if x.get('sha256') in policy['sha256']}
def input_rows():
    raw=RESEARCH.read_bytes();rows=[json.loads(x) for x in raw.decode('utf-8-sig').splitlines() if x.strip()]
    catalog=read_rows(artifact_rights.CATALOG_PATH)+read_rows(artifact_rights.BACKLOG_PATH);policy=artifact_rights.load_current_policy()
    return raw,rows,catalog,policy
def make_queue():
    raw,rows,catalog,policy=input_rows();held=held_ids(catalog,policy)
    denied_projects=discovery.held_projects(catalog,policy,rows)
    heldkeys={nemotron_evidence.source_project_key(x['url']) for row in rows if row.get('record_id') in held for x in nemotron_evidence.source_leads(row)};heldkeys.discard(None)
    for row in rows:
        if row.get('record_id') not in held:continue
        for f in row.get('findings',[]):
            if not isinstance(f,dict) or f.get('field')!='provider_project_discovery_profile':continue
            text=f.get('summary','');prefix='Provider project metadata: '
            if not isinstance(text,str) or not text.startswith(prefix) or not text.endswith('.'):continue
            try:repo=github_repo(json.loads(text[len(prefix):-1]).get('source_url'))
            except (ValueError,AttributeError,TypeError):continue
            if repo:heldkeys.add(('github',repo[0].lower(),repo[1].lower()))
    items=[]
    for row in sorted(rows,key=lambda x:({'manifest':0,'reserve':1,'excluded':2}.get(x.get('research_list'),3),x['record_id'])):
        if (row.get('source_link') or '').lower().startswith('https://modrinth.com/'):continue
        rid=row['record_id'];source=None if rid in held else candidate_source(row,catalog,policy,denied_projects)
        if source and ('github',source['owner'].lower(),source['repo'].lower()) in heldkeys:source=None
        items.append({'record_id':rid,'name':row.get('name'),'research_list':row.get('research_list'),'original_source_link':row.get('source_link',''),
                      'source':source,'deferred_reason':'rights_held' if rid in held else ('no_unambiguous_explicit_or_attested_project' if not source else None)})
    return {'schema':'eog-github-release-queue/v1','created_at':now(),'research_sha256':sha(raw),'records':items}
def revalidate_item(item):
    """Recheck only this record's identity, exact attestation and current rights."""
    try:
        current=next((r for r in make_queue()['records'] if r['record_id']==item.get('record_id')),None)
        return current==item
    except (OSError,ValueError,TypeError,KeyError):return False

def provider_request(url,guard,max_attempts=2):
    """Bounded current creator-profile request; revalidate before and after each try."""
    if not PROVIDER.fullmatch(url) or max_attempts not in (1,2):raise ValueError('invalid provider request')
    client=build_opener(ProxyHandler({}),nvidia_mcp.NoRedirect());status='unavailable'
    for attempt in range(max_attempts):
        if not guard():return {'status':'identity_or_rights_changed'}
        try:
            nemotron_scheduler.reserve_provider()
            if not guard():return {'status':'identity_or_rights_changed'}
            req=Request(url,headers={'User-Agent':'EpochsOfGenesisResearch/1.0','Accept':'application/json'})
            with client.open(req,timeout=15) as response:
                if response.geturl()!=url:raise ValueError('redirect')
                raw=response.read(MAX_PAGE+1)
            if not guard():return {'status':'identity_or_rights_changed'}
            if len(raw)>MAX_PAGE:return {'status':'response_too_large'}
            data=json.loads(raw.decode('utf8'))
            if not isinstance(data,dict):return {'status':'unexpected_response'}
            return {'status':'ok','url':url,'observed_at':now(),'response_sha256':sha(raw),'data':data}
        except HTTPError as exc:
            status='http_'+str(exc.code)
            if not guard():return {'status':'identity_or_rights_changed'}
            if exc.code not in (429,500,502,503,504):break
        except (URLError,TimeoutError,OSError,ValueError,UnicodeError):
            status='unavailable'
            if not guard():return {'status':'identity_or_rights_changed'}
        if attempt+1<max_attempts:time.sleep(1)
    return {'status':status}

def github_request(url,max_attempts=2,guard=None):
    """One target; two bounded retries; GitHub rate state is shared with enrichment."""
    # Repository renames/redirects require explicit identity review; do not follow.
    client=build_opener(ProxyHandler({}),nvidia_mcp.NoRedirect());deadline=time.monotonic()+150;status='unavailable'
    if max_attempts not in (1,2):raise ValueError('invalid retry budget')
    for attempt in range(max_attempts):
        if guard and not guard():return {'status':'identity_or_rights_changed','url':url}
        try:
            if not nemotron_evidence.reserve_source('api.github.com',True,deadline):return {'status':'provider_rate_deferred','url':url}
            if guard and not guard():return {'status':'identity_or_rights_changed','url':url}
            req=Request(url,headers={'User-Agent':'EpochsOfGenesisResearch/1.0','Accept':'application/vnd.github+json'})
            with client.open(req,timeout=15) as r:
                actual=urlsplit(r.geturl())
                if actual.scheme!='https' or actual.hostname!='api.github.com' or actual.username or actual.password or actual.port not in (None,443) or r.geturl()!=url:return {'status':'unsafe_redirect','url':url}
                raw=r.read(MAX_PAGE+1)
            if guard and not guard():return {'status':'identity_or_rights_changed','url':url}
            if len(raw)>MAX_PAGE:return {'status':'response_too_large','url':url}
            data=json.loads(raw.decode('utf8'))
            if not isinstance(data,list):return {'status':'unexpected_response','url':url}
            return {'status':'ok','url':url,'observed_at':now(),'response_sha256':sha(raw),'data':data}
        except HTTPError as exc:
            status='http_'+str(exc.code)
            if guard and not guard():return {'status':'identity_or_rights_changed','url':url}
            if exc.code not in (429,500,502,503,504):break
        except (URLError,TimeoutError,OSError,ValueError,UnicodeError):
            status='unavailable'
            if guard and not guard():return {'status':'identity_or_rights_changed','url':url}
        if attempt+1<max_attempts:time.sleep(1)
    return {'status':status,'url':url}
def safe_release_url(url,owner,repo,kind):
    try:
        p=urlsplit(url);prefix='/'+owner+'/'+repo+'/releases/'+kind+'/'
        return p.scheme=='https' and p.hostname=='github.com' and not p.username and not p.password and p.port in (None,443) and not p.query and not p.fragment and p.path.lower().startswith(prefix.lower())
    except (ValueError,TypeError):return False
def compact_release(raw,owner,repo):
    if not isinstance(raw,dict) or not safe_release_url(raw.get('html_url',''),owner,repo,'tag'):return None
    clean=lambda x,n: ' '.join(x.split())[:n] if isinstance(x,str) else ''
    assets=[]
    for a in raw.get('assets',[])[:MAX_ASSETS] if isinstance(raw.get('assets'),list) else []:
        if not isinstance(a,dict) or not safe_release_url(a.get('browser_download_url',''),owner,repo,'download'):continue
        digest=SHA256.fullmatch(a.get('digest','')) if isinstance(a.get('digest'),str) else None
        assets.append({'name':clean(a.get('name'),250),'url':a['browser_download_url'],'size':a.get('size') if type(a.get('size')) is int and a['size']>=0 else None,
                       'github_reported_sha256':digest.group(1) if digest else None,'digest_scope':'GitHub-reported asset digest; creator attestation and release terms not established.'})
    return {'url':raw['html_url'],'tag':clean(raw.get('tag_name'),200),'name':clean(raw.get('name'),200),'published_at':clean(raw.get('published_at'),40),
            'prerelease':raw.get('prerelease') if type(raw.get('prerelease')) is bool else None,'body_excerpt':clean(raw.get('body'),1000),'assets':assets}
def work_item(item,expected_research_sha,retry=False):
    # The original overlay hash is provenance, not a global stop condition:
    # independently appended findings for other records do not invalidate this job.
    guard=lambda:revalidate_item(item)
    if not guard():return {'record_id':item['record_id'],'status':'identity_or_rights_changed','observed_at':now()}
    if item['deferred_reason']:return {'record_id':item['record_id'],'status':'deferred','reason':item['deferred_reason'],'observed_at':now(),'distinct_definitive_negative_leads':0}
    source=item['source'];owner=source['owner'];repo=source['repo'];attestation=None
    if source['origin']=='provider_profile_for_catalog_candidate':
        # Re-fetch the exact creator project profile; equality authenticates the
        # repository association, not original manifest-row identity.
        provider=provider_request('https://api.modrinth.com/v2/project/'+source['provider_project_id'],guard,max_attempts=1 if retry else 2)
        if provider.get('status')=='identity_or_rights_changed':return {'record_id':item['record_id'],'status':'identity_or_rights_changed','observed_at':now()}
        if provider.get('status')!='ok':return {'record_id':item['record_id'],'status':'provider_profile_unavailable','observed_at':now()}
        data=provider.pop('data',None)
        if not isinstance(data,dict) or data.get('id')!=source['provider_project_id'] or github_repo(data.get('source_url'))!=(owner,repo):
            return {'record_id':item['record_id'],'status':'provider_identity_mismatch','observed_at':now()}
        attestation=provider
    pages=[];releases=[];page_limit_reached=False
    for page in range(1,MAX_PAGES+1):
        url='https://api.github.com/repos/'+owner+'/'+repo+'/releases?per_page='+str(MAX_ITEMS)+'&page='+str(page)
        response=github_request(url,max_attempts=1 if retry else 2,guard=guard)
        if response.get('status')=='identity_or_rights_changed':return {'record_id':item['record_id'],'status':'identity_or_rights_changed','observed_at':now()}
        if response.get('status')!='ok':pages.append(response);break
        data=response.pop('data');pages.append(response)
        for r in data[:MAX_ITEMS]:
            item_release=compact_release(r,owner,repo)
            if item_release:releases.append(item_release)
        if len(data)<MAX_ITEMS:break
        if page==MAX_PAGES:page_limit_reached=True
    # A policy or overlay change makes the result unresolved rather than usable.
    if not guard():return {'record_id':item['record_id'],'status':'identity_or_rights_changed','observed_at':now()}
    any_success=any(p.get('status')=='ok' for p in pages)
    incomplete=any(p.get('status')!='ok' for p in pages)
    result_status='source_partial' if any_success and incomplete else ('source_leads_only' if any_success else 'source_unavailable')
    return {'record_id':item['record_id'],'name':item['name'],'research_list':item['research_list'],'status':result_status,
            'project':source,'provider_attestation':attestation,'pages':pages,'releases':releases,'observed_at':now(),
            'queue_research_sha256':expected_research_sha,
            'distinct_github_project_leads':1 if any_success else 0,'page_limit_reached':page_limit_reached,
            'distinct_definitive_negative_leads':0,'downloaded':False,
            'limitations':['No artifact download, selected release, canonical merge, or runtime check.',
               'Provider metadata and release notes are untrusted claims, not license or compatibility proof.',
               'Only the first two release pages are considered; reaching the page cap leaves later pages unexamined.',
               'GitHub pages for a single repository constitute one project lead, not separate negative leads.',
               'Raw provider response bytes are not retained; response hashes identify observations only.']}
def run_one(item,baseline,retry=False):
    request=json.dumps({'item':item,'baseline':baseline,'retry':retry},ensure_ascii=True).encode('ascii')
    if len(request)>16000:return {'record_id':item['record_id'],'status':'worker_failed','observed_at':now()}
    proc=None
    try:
        proc=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--worker'],stdin=subprocess.PIPE,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        output=bytearray();failed=threading.Event()
        def send():
            try:proc.stdin.write(request);proc.stdin.close()
            except (OSError,ValueError):failed.set()
        def receive():
            try:
                while True:
                    chunk=proc.stdout.read(65536)
                    if not chunk:break
                    if len(output)+len(chunk)>MAX_PAGE:failed.set();break
                    output.extend(chunk)
            except (OSError,ValueError):failed.set()
            finally:proc.stdout.close()
        writer=threading.Thread(target=send,daemon=True);reader=threading.Thread(target=receive,daemon=True);writer.start();reader.start()
        deadline=time.monotonic()+WORKER_TIMEOUT
        while proc.poll() is None:
            if failed.is_set() or time.monotonic()>=deadline:break
            try:proc.wait(timeout=.1)
            except subprocess.TimeoutExpired:pass
        if proc.poll() is None:raise TimeoutError('worker bounded output or deadline')
        writer.join(timeout=5);reader.join(timeout=5)
        if writer.is_alive() or reader.is_alive() or failed.is_set() or proc.returncode:raise ValueError('worker_failed')
        data=json.loads(bytes(output));assert data.get('record_id')==item['record_id'];return data
    except (OSError,ValueError,AssertionError,TimeoutError):return {'record_id':item['record_id'],'status':'worker_failed','observed_at':now()}
    finally:
        if proc is not None and proc.poll() is None:
            if os.name=='nt':
                try:subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15,check=False)
                except (OSError,subprocess.TimeoutExpired):pass
            if proc.poll() is None:proc.kill()
            proc.wait(timeout=15)
def run_queue(retry_deferred=False):
    ensure_state()
    if RESULTS.is_symlink() or (hasattr(RESULTS,'is_junction') and RESULTS.is_junction()) or not RESULTS.resolve(strict=False).is_relative_to(STATE.resolve()):raise ValueError('unsafe results directory')
    RESULTS.mkdir(parents=True,exist_ok=True)
    with nvidia_mcp.file_lock(nvidia_mcp.STATE/'github-release-discovery.lock',wait=1):
        STOP.unlink(missing_ok=True)
        if not QUEUE.is_file():raise ValueError('Prepare the queue first')
        if QUEUE.is_symlink() or QUEUE.stat().st_size>8*1024*1024:raise ValueError('unsafe or oversized queue')
        q=json.loads(QUEUE.read_text(encoding='utf8'));items=q.get('records')
        if (q.get('schema')!='eog-github-release-queue/v1' or not re.fullmatch(r'[0-9a-f]{64}',str(q.get('research_sha256','')))
            or not isinstance(items,list) or len(items)>10000 or any(not isinstance(x,dict) or not re.fullmatch(r'(manifest|reserve|excluded):[0-9]{6}',str(x.get('record_id',''))) for x in items)
            or len({x['record_id'] for x in items})!=len(items)):
            raise ValueError('Invalid queue or record identity')
        items=q['records'];baseline=q['research_sha256'];processed=0;failures=0;state='running'
        # A normal run performs one initial pass and, only if it reaches the end
        # without stop/circuit/input changes, one bounded automatic retry pass.
        for retry_pass in ((True,) if retry_deferred else (False,True)):
            phase='retry' if retry_pass else 'initial'
            for item in items:
                if STOP.exists():state='stopped';break
                out=RESULTS/(item['record_id'].replace(':','-')+'.json')
                prior=None
                if out.is_symlink():raise ValueError('unsafe result')
                if out.exists():
                    prior=json.loads(out.read_text(encoding='utf8'))
                    if not retry_pass or prior.get('status') not in ('worker_failed','provider_profile_unavailable','source_unavailable','source_partial') or prior.get('attempt_count',1)>=2:continue
                elif retry_pass:
                    continue
                result=run_one(item,baseline,retry=prior is not None)
                if prior is not None:
                    count=prior.get('attempt_count',1)+1
                    atomic(STATE/'history'/(item['record_id'].replace(':','-')+'-attempt-'+str(count-1)+'.json'),prior)
                    result['attempt_count']=count
                else:result['attempt_count']=1
                atomic(out,result);processed+=1
                status=result['status'];failures=failures+1 if status in ('worker_failed','provider_profile_unavailable','source_unavailable','source_partial') else 0
                if status in ('input_changed','identity_or_rights_changed','identity_changed'):state='input_changed'
                elif failures>=5:state='circuit_breaker'
                atomic(PROGRESS,{'schema':'eog-github-release-progress/v1','state':state,'phase':phase,'updated_at':now(),'queue_size':len(items),'processed_this_run':processed,'last_record':item['record_id'],'last_status':status,'consecutive_failures':failures,'limitation':'Unverified source leads only; missing JARs remain unacquired.'})
                print(json.dumps({'record_id':item['record_id'],'status':status,'phase':phase}),flush=True)
                if state!='running':break
            if state!='running':break
        if state=='running':state='queue_exhausted'
        atomic(PROGRESS,{'schema':'eog-github-release-progress/v1','state':state,'updated_at':now(),'queue_size':len(items),'processed_this_run':processed,'limitation':'Unverified source leads only; no missing JARs acquired.'})
        return 0 if state in ('queue_exhausted','stopped') else 2
def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--prepare',action='store_true');g.add_argument('--work',action='store_true');g.add_argument('--retry-deferred',action='store_true');g.add_argument('--status',action='store_true');g.add_argument('--stop',action='store_true');g.add_argument('--worker',action='store_true',help=argparse.SUPPRESS);a=p.parse_args()
    try:
        if a.worker:
            req=json.load(sys.stdin);print(json.dumps(work_item(req['item'],req['baseline'],bool(req.get('retry',False))),ensure_ascii=True));return 0
        if a.status:print(PROGRESS.read_text(encoding='utf8') if PROGRESS.exists() else '{"state":"not_started"}');return 0
        if a.stop:ensure_state();atomic(STOP,{'requested_at':now()});print('Stop requested; active worker may finish.');return 0
        if a.prepare:
            ensure_state()
            with nvidia_mcp.file_lock(nvidia_mcp.STATE/'github-release-discovery.lock',wait=1):
                if QUEUE.exists():raise ValueError('Queue already exists; preserve and review before replacement')
                q=make_queue();atomic(QUEUE,q);print(json.dumps({'status':'prepared_not_started','records':len(q['records'])}));return 0
        return run_queue(retry_deferred=a.retry_deferred)
    except (OSError,ValueError,TypeError,KeyError,RuntimeError) as exc:
        print(json.dumps({'status':'error','category':type(exc).__name__}));return 1
if __name__=='__main__':raise SystemExit(main())
