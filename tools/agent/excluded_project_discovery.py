"""Rights-aware project discovery for excluded entries with direct Modrinth links.

Check the provider project ID before fetching project details. Provider metadata
and filtered versions are leads only; no archive is downloaded or selected.
"""
from __future__ import annotations
import argparse, concurrent.futures, json, re, sys, threading, time
import urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/agent'))
import artifact_rights
import provider_project_profiles as profiles
import release_signal_index as release

RESEARCH = ROOT/'docs/research/research-findings.jsonl'
CATALOG = ROOT/'docs/research/artifact-catalog.jsonl'
REPORT = ROOT/'docs/research/excluded-project-discovery.jsonl'
BATCH = ROOT/'docs/research/inspections/excluded-project-discovery-20261214.jsonl'
SLUG = re.compile(r'^[a-zA-Z0-9_-]{3,64}$')
SOURCE = re.compile(r'^https://modrinth\.com/(?:mod|datapack|resourcepack|shader|plugin)/([a-zA-Z0-9_-]{3,64})/?$',re.I)
SHA512 = re.compile(r'^[a-f0-9]{128}$')
MAX_RESPONSE = 16*1024*1024
MAX_CACHE = 256*1024
MAX_VERSIONS = 3
GATE = threading.Lock()
LAST_REQUEST = 0.0
INTERVAL = .43

def timestamp():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def get_json(url):
    global LAST_REQUEST
    for attempt in range(2):
        with GATE:
            delay=max(0,INTERVAL-(time.monotonic()-LAST_REQUEST))
            if delay:
                time.sleep(delay)
            LAST_REQUEST=time.monotonic()
        request=urllib.request.Request(url,headers={'User-Agent':'EOGResearch/1.0 contact https://github.com/HZK47/Epoch-of-Genesis'})
        try:
            with urllib.request.urlopen(request,timeout=25) as response:
                target=urllib.parse.urlsplit(response.geturl())
                if target.scheme!='https' or target.hostname!='api.modrinth.com':
                    raise ValueError('unexpected provider redirect')
                raw=response.read(MAX_RESPONSE+1)
            if len(raw)>MAX_RESPONSE:
                raise ValueError('response exceeds limit')
            return json.loads(raw),None
        except urllib.error.HTTPError as exc:
            if exc.code==404:
                return None,'HTTP 404: not found or unavailable'
            if exc.code not in (429,500,502,503,504) or attempt==1:
                return None,'HTTP '+str(exc.code)
        except (TimeoutError,urllib.error.URLError) as exc:
            if attempt==1:
                return None,'transport unavailable'
        time.sleep(2*(attempt+1))
    raise AssertionError('unreachable')

def filename(cache,kind,value):
    pattern=SLUG if kind=='checks' else release.ID
    if not pattern.fullmatch(value):
        raise ValueError('invalid cache identity')
    return cache/kind/(value.lower()+'.json' if kind=='checks' else value+'.json')

def save(cache,kind,key,obj):
    path=filename(cache,kind,key)
    path.parent.mkdir(parents=True,exist_ok=True)
    data=json.dumps(obj,ensure_ascii=False,sort_keys=True)+'\n'
    if len(data.encode('utf-8'))>MAX_CACHE:
        raise ValueError('cache item too large')
    with path.open('x',encoding='utf-8',newline='\n') as f:
        f.write(data)

def read(cache,kind,key):
    path=filename(cache,kind,key)
    if not path.exists():
        return None
    if path.stat().st_size>MAX_CACHE:
        raise ValueError('cache item too large')
    return json.loads(path.read_text(encoding='utf-8'))

def held_projects(catalog,policy,records=()):
    found={}
    for row in catalog:
        rid=row.get('record_id')
        if rid not in policy['record_ids'] and row.get('sha256') not in policy['sha256']:
            continue
        match=release.SOURCE.search(row.get('source_url',''))
        if not match:
            raise ValueError('held record has no recognized provider project')
        found.setdefault(rid,set()).add(match.group(1) or match.group(3))
    for record in records:
        rid=record.get('record_id')
        if rid not in policy['record_ids'] or rid in found:
            continue
        match=SOURCE.fullmatch(record.get('source_link',''))
        if not match:
            continue
        slug=match.group(1).lower()
        for finding in record.get('findings',[]):
            expected='https://api.modrinth.com/v2/project/'+slug+'/version'
            if finding.get('field')!='provider_excluded_candidate_metadata' or not finding.get('source_url','').startswith(expected+'?'):
                continue
            ids=set(re.findall(r'\bproject ID ([A-Za-z0-9]{8})\b',finding.get('summary','')))
            if len(ids)==1:
                found.setdefault(rid,set()).update(ids)
    if not set(policy['record_ids']).issubset(found) or any(len(ids)!=1 for ids in found.values()):
        raise ValueError('held project IDs are incomplete or ambiguous')
    return set().union(*found.values())

def select(records,policy):
    held_slugs=set()
    for r in records:
        if r['record_id'] in policy['record_ids']:
            match=SOURCE.fullmatch(r.get('source_link',''))
            if match:
                held_slugs.add(match.group(1).lower())
    eligible=[]
    for r in records:
        if r.get('research_list')!='excluded' or r['record_id'] in policy['record_ids']:
            continue
        if any(f.get('field')=='provider_project_discovery_profile' for f in r.get('findings',[])):
            continue
        match=SOURCE.fullmatch(r.get('source_link',''))
        if not match:
            continue
        slug=match.group(1).lower()
        if slug in held_slugs:
            continue
        eligible.append((r,slug))
    return eligible

def check_one(cache,slug):
    if read(cache,'checks',slug) is not None:
        return
    url='https://api.modrinth.com/v2/project/'+urllib.parse.quote(slug,safe='')+'/check'
    response,error=get_json(url)
    if error:
        obj={'slug':slug,'status':'unavailable','error':error,'observed_at':timestamp(),'request_url':url}
    else:
        pid=response.get('id') if isinstance(response,dict) else None
        if not isinstance(pid,str) or not release.ID.fullmatch(pid):
            raise ValueError('invalid provider project ID')
        obj={'slug':slug,'status':'ok','project_id':pid,'observed_at':timestamp(),'request_url':url}
    save(cache,'checks',slug,obj)

def fetch_checks(cache,eligible):
    slugs=sorted({slug for _,slug in eligible if read(cache,'checks',slug) is None})
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        for index,_ in enumerate(executor.map(lambda s:check_one(cache,s),slugs),1):
            if index%25==0 or index==len(slugs):
                print('Project identities',index,'of',len(slugs),flush=True)

def allowed_projects(cache,eligible,denied):
    values=set()
    for _,slug in eligible:
        check=read(cache,'checks',slug)
        if check and check.get('status')=='ok':
            pid=check['project_id']
            if pid not in denied:
                values.add(pid)
    return values

def fetch_profiles(cache,ids):
    missing=sorted(pid for pid in ids if read(cache,'projects',pid) is None)
    for start in range(0,len(missing),15):
        part=missing[start:start+15]
        url='https://api.modrinth.com/v2/projects?'+urllib.parse.urlencode({'ids':json.dumps(part,separators=(',',':'))})
        response,error=get_json(url)
        if error:
            print('Project batch unavailable:',error,flush=True)
            continue
        if not isinstance(response,list):
            raise ValueError('invalid project response')
        seen=set()
        for raw in response:
            profile=profiles.profile(raw)
            pid=profile['id']
            if pid not in part or pid in seen:
                raise ValueError('unexpected project identity')
            seen.add(pid)
            profile['canonical_slug']=profiles.clean_text(raw.get('slug'),64)
            save(cache,'projects',pid,{'profile':profile,'observed_at':timestamp(),'request_url':url})
        print('Project profiles',min(start+15,len(missing)),'of',len(missing),flush=True)

def safe_file(file):
    if not isinstance(file,dict):
        return None
    hashes=file.get('hashes')
    digest=hashes.get('sha512') if isinstance(hashes,dict) else None
    url=profiles.valid_url(file.get('url'))
    if not isinstance(digest,str) or not SHA512.fullmatch(digest) or not url:
        return None
    if urllib.parse.urlsplit(url).hostname!='cdn.modrinth.com':
        return None
    return {'filename':profiles.clean_text(file.get('filename'),256),'url':url,'sha512':digest,'primary':file.get('primary') is True}

def version_one(cache,pid):
    if read(cache,'versions',pid) is not None:
        return
    query=urllib.parse.urlencode({'game_versions':'["1.21.1"]','loaders':'["neoforge"]'})
    url='https://api.modrinth.com/v2/project/'+pid+'/version?'+query
    response,error=get_json(url)
    if error:
        save(cache,'versions',pid,{'status':'unavailable','error':error,'request_url':url,'observed_at':timestamp()})
        return
    if not isinstance(response,list):
        raise ValueError('invalid version response')
    candidates=[]
    for v in response:
        if not isinstance(v,dict) or v.get('project_id')!=pid or not release.ID.fullmatch(v.get('id','')):
            raise ValueError('invalid returned version identity')
        if 'neoforge' not in (v.get('loaders') or []) or '1.21.1' not in (v.get('game_versions') or []):
            raise ValueError('provider filter inconsistency')
        files=[x for x in (safe_file(f) for f in (v.get('files') or [])) if x][:5]
        candidates.append({'id':v['id'],'version_number':profiles.clean_text(v.get('version_number'),200),
                           'date_published':profiles.clean_text(v.get('date_published'),60),
                           'loaders':v.get('loaders'), 'game_versions':v.get('game_versions'), 'files':files})
    candidates.sort(key=lambda x:(x['date_published'],x['id']),reverse=True)
    save(cache,'versions',pid,{'status':'ok','total':len(candidates),'versions':candidates[:MAX_VERSIONS],
                                'request_url':url,'observed_at':timestamp()})

def fetch_versions(cache,ids):
    missing=sorted(pid for pid in ids if read(cache,'versions',pid) is None and read(cache,'projects',pid) is not None)
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
        for index,_ in enumerate(executor.map(lambda p:version_one(cache,p),missing),1):
            if index%25==0 or index==len(missing):
                print('Filtered release lists',index,'of',len(missing),flush=True)

def fetch_details(cache,ids):
    expected={}
    for pid in ids:
        release_list=read(cache,'versions',pid)
        if not release_list or release_list.get('status')!='ok':
            continue
        for version in release_list['versions']:
            vid=version['id']
            if vid in expected and expected[vid]!=pid:
                raise ValueError('release is linked to multiple projects')
            expected[vid]=pid
    missing=sorted(vid for vid in expected if read(cache,'details',vid) is None)
    for start in range(0,len(missing),30):
        part=missing[start:start+30]
        url='https://api.modrinth.com/v2/versions?'+urllib.parse.urlencode({'ids':json.dumps(part,separators=(',',':'))})
        response,error=get_json(url)
        if error:
            print('Version details unavailable:',error,flush=True)
            continue
        if not isinstance(response,list):
            raise ValueError('invalid version detail response')
        seen=set()
        for version in response:
            vid=version.get('id') if isinstance(version,dict) else None
            if vid not in part or vid in seen or version.get('project_id')!=expected[vid]:
                raise ValueError('unexpected version detail identity')
            if 'neoforge' not in (version.get('loaders') or []) or '1.21.1' not in (version.get('game_versions') or []):
                raise ValueError('version detail filter mismatch')
            seen.add(vid)
            raw=version.get('dependencies')
            if not isinstance(raw,list):
                raise ValueError('invalid version dependency list')
            dependencies=[]
            for dep in raw[:50]:
                if not isinstance(dep,dict):
                    raise ValueError('invalid provider dependency')
                project=dep.get('project_id'); pinned=dep.get('version_id')
                if project is not None and (not isinstance(project,str) or not release.ID.fullmatch(project)):
                    raise ValueError('invalid dependency project ID')
                if pinned is not None and (not isinstance(pinned,str) or not release.ID.fullmatch(pinned)):
                    raise ValueError('invalid dependency version ID')
                dependencies.append({'project_id':project,'version_id':pinned,
                    'dependency_type':profiles.clean_text(dep.get('dependency_type'),40),
                    'file_name':profiles.clean_text(dep.get('file_name'),200)})
            save(cache,'details',vid,{'project_id':expected[vid], 'version_id':vid,
                'dependencies':dependencies,'dependencies_total':len(raw),'dependencies_truncated':len(raw)>50,
                'request_url':url,'observed_at':timestamp()})
        print('Release dependency details',min(start+30,len(missing)),'of',len(missing),flush=True)
def build(cache,eligible,denied):
    report=[]; batch=[]
    counts={'identity_missing':0,'identity_unavailable':0,'held_alias':0,'profile_missing':0,'version_missing':0,'version_unavailable':0,'profile_ok':0,'version_ok':0,'dependency_detail_missing':0,'dependency_detail_ok':0}
    for record,slug in eligible:
        rid=record['record_id']; check=read(cache,'checks',slug)
        row={'type':'record','record_id':rid,'source_link':record['source_link'],'slug':slug}
        if not check:
            counts['identity_missing']+=1;row['status']='identity_missing';report.append(row);continue
        if check.get('status')!='ok':
            counts['identity_unavailable']+=1;row['status']='identity_unavailable';row['error']=check.get('error');report.append(row);continue
        pid=check['project_id']
        if pid in denied:
            counts['held_alias']+=1;row['status']='rights_held_alias';report.append(row);continue
        row['project_id']=pid
        project=read(cache,'projects',pid)
        if not project:
            counts['profile_missing']+=1;row['status']='profile_missing';report.append(row);continue
        profile=project['profile']
        if profile['id']!=pid:
            raise ValueError('profile cache identity mismatch')
        for key in ('source_url','issues_url','wiki_url','license_url'):
            if profile.get(key) is not None and profiles.valid_url(profile[key])!=profile[key]:
                raise ValueError('unsafe cached URL')
        row.update(status='ok',profile=profile,profile_observed_at=project['observed_at'])
        counts['profile_ok']+=1
        attempt_id='excluded-profile-'+pid+'-20261214'
        out={k:record[k] for k in ('record_id','name','research_list','source_link','status')}
        out['attempts']=[{'attempt_id':attempt_id,'method':'provider_project_metadata','target':project['request_url'],'observed_at':project['observed_at'],'outcome':'success','evidence':'The original excluded-list source slug resolved to this provider project ID before the project metadata request.'}]
        out['findings']=[{'attempt_id':attempt_id,'field':'excluded_project_discovery_profile','source_url':'https://api.modrinth.com/v2/project/'+pid,'observed_at':project['observed_at'],'scope':'Current provider project metadata linked by excluded-list source slug. Project-level claims and links do not establish exact artifact identity, a license grant, runtime compatibility or selection. Description is a short attributed excerpt.','summary':'Provider project metadata: '+json.dumps(profile,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'.'}]
        version=read(cache,'versions',pid)
        if not version:
            counts['version_missing']+=1;row['version_status']='missing'
        elif version.get('status')!='ok':
            counts['version_unavailable']+=1;row['version_status']='unavailable'
        else:
            counts['version_ok']+=1;row.update(version_status='ok',version_total=version['total'],versions=version['versions'])
            vid='excluded-filtered-versions-'+pid+'-20261214'
            out['attempts'].append({'attempt_id':vid,'method':'provider_version_filter','target':version['request_url'],'observed_at':version['observed_at'],'outcome':'success','evidence':'Provider returned '+str(version['total'])+' releases matching NeoForge 1.21.1 filters; up to three newest are summarized.'})
            out['findings'].append({'attempt_id':vid,'field':'excluded_provider_candidate_releases','source_url':version['request_url'],'observed_at':version['observed_at'],'scope':'Filtered provider metadata only; no archive downloaded or hashed locally, compatibility or loader behavior established, or excluded mod selected. A zero count is not mod-level research failure.','summary':'Provider returned '+str(version['total'])+' filtered versions; up to three newest, with provider SHA-512 labels (not locally verified): '+json.dumps(version['versions'],ensure_ascii=False,sort_keys=True,separators=(',',':'))+'.'})
            row['dependency_details']=[]
            for candidate in version['versions']:
                version_id=candidate['id']; detail=read(cache,'details',version_id)
                if not detail:
                    counts['dependency_detail_missing']+=1
                    row['dependency_details'].append({'version_id':version_id,'status':'missing'})
                    continue
                if detail['project_id']!=pid or detail['version_id']!=version_id:
                    raise ValueError('dependency cache identity mismatch')
                counts['dependency_detail_ok']+=1
                info={k:detail[k] for k in ('version_id','dependencies','dependencies_total','dependencies_truncated')}
                row['dependency_details'].append({'status':'ok',**info})
                dep_id='excluded-version-deps-'+version_id+'-20261214'
                out['attempts'].append({'attempt_id':dep_id,'method':'provider_bulk_version_metadata','target':detail['request_url'],'observed_at':detail['observed_at'],'outcome':'success','evidence':'Provider version ID and project ID match the filtered candidate release.'})
                out['findings'].append({'attempt_id':dep_id,'field':'excluded_provider_version_dependencies','source_url':'https://api.modrinth.com/v2/version/'+version_id,'observed_at':detail['observed_at'],'scope':'Provider dependency references for an unselected version; no archive, loader-effective metadata, version resolution or runtime verified.','summary':'Provider dependency references: '+json.dumps(info,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'.'})
        report.append(row);batch.append(out)
    summary={'type':'coverage','schema':'eog-excluded-project-discovery/v1','eligible_records':len(eligible),**counts,
             'scope':'Direct excluded-list Modrinth links not already covered by exact-candidate project profiles; no download, artifact verification, selection or runtime testing. Held project IDs filtered before metadata requests.',
             'scan_incomplete':bool(counts['identity_missing'] or counts['identity_unavailable'] or counts['held_alias'] or counts['profile_missing'] or counts['version_missing'] or counts['version_unavailable'] or counts['dependency_detail_missing'])}
    return [summary]+report,batch

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-root',default='C:/EoG')
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--fetch',action='store_true');g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true')
    a=p.parse_args()
    try:
        base=Path(a.input_root).resolve(strict=True)
        if not ROOT.is_relative_to(base) or not (base/'.git').exists():
            raise ValueError('Input root must contain this worktree and its Git repository')
        artifact_rights.POLICY_PATH=base/'docs/research/artifact-rights-hold.json'
        artifact_rights.CATALOG_PATH=base/'docs/research/artifact-catalog.jsonl'
        artifact_rights.BACKLOG_PATH=base/'docs/research/artifact-acquisition-backlog.jsonl'
        policy=artifact_rights.load_current_policy()
        catalog=release.read_jsonl(CATALOG)+release.read_jsonl(artifact_rights.BACKLOG_PATH)
        records=release.read_jsonl(RESEARCH)
        denied=held_projects(catalog,policy,records)
        eligible=select(records,policy)
        cache=base/'.cache/mod-research/excluded-discovery'
        if a.fetch:
            fetch_checks(cache,eligible)
            ids=allowed_projects(cache,eligible,denied)
            fetch_profiles(cache,ids)
            fetch_versions(cache,ids)
            fetch_details(cache,ids)
            return 0
        report,batch=build(cache,eligible,denied)
        encode=lambda rows:''.join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for r in rows)
        report_text,batch_text=encode(report),encode(batch)
        if a.write:
            REPORT.write_text(report_text,encoding='utf-8',newline='\n');BATCH.write_text(batch_text,encoding='utf-8',newline='\n')
            print('Wrote',len(report)-1,'report rows and',len(batch),'research records.')
        else:
            if REPORT.read_text(encoding='utf-8').replace('\r\n','\n')!=report_text or BATCH.read_text(encoding='utf-8').replace('\r\n','\n')!=batch_text:
                raise ValueError('Excluded discovery outputs missing or stale')
            print('Excluded discovery outputs match cached provider inputs.')
        return 0
    except (OSError,ValueError,TypeError,KeyError) as exc:
        print('ERROR:',exc,file=sys.stderr);return 1

if __name__=='__main__':raise SystemExit(main())
