"""Capture a bounded GitHub README API response for one existing discovery lead.

Repository text is untrusted data, not instructions or proof of list identity.
No artifact download, model call, selection, or canonical research merge.
"""
from __future__ import annotations
import argparse,hashlib,json,os,re,sys,time
from pathlib import Path
from urllib.error import HTTPError,URLError
from urllib.request import Request,build_opener,ProxyHandler

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights,github_release_discovery as discovery,modrinth_source_capture as storage
import nemotron_evidence,nvidia_mcp
from nemotron_import_coordinator import require_project_path

QUEUE=ROOT/'.cache/agent/github-release-discovery/queue.json'
RESULTS=ROOT/'.cache/agent/github-release-discovery/results'
CACHE=ROOT/'.cache/mod-research/source-captures/github-readme'
RID=re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$')
REPO=re.compile(r'^[A-Za-z0-9_.-]{1,100}$')
README=re.compile(r'^readme(?:\.[A-Za-z0-9_-]{1,16})?$',re.I)
LIMIT=2*1024*1024


def sha(raw):return hashlib.sha256(raw).hexdigest()
def read(path,limit):
    require_project_path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size>limit:raise ValueError('missing_or_unsafe_input')
    with path.open('rb') as f:data=f.read(limit+1)
    if len(data)>limit:raise ValueError('missing_or_unsafe_input')
    return storage.parse(data)


def entry(rid):
    if not isinstance(rid,str) or not RID.fullmatch(rid):raise ValueError('invalid_record_id')
    q=read(QUEUE,8*1024*1024)
    if not isinstance(q,dict) or q.get('schema')!='eog-github-release-queue/v1' or not isinstance(q.get('records'),list) or len(q['records'])>10000:raise ValueError('invalid_discovery_queue')
    items=[x for x in q['records'] if isinstance(x,dict) and x.get('record_id')==rid]
    if len(items)!=1:raise ValueError('discovery_identity_unavailable')
    item=items[0];source=item.get('source')
    if item.get('deferred_reason') or not isinstance(source,dict):raise ValueError('discovery_deferred')
    owner,repo=source.get('owner'),source.get('repo')
    if not isinstance(owner,str) or not REPO.fullmatch(owner) or owner in ('.','..') or not isinstance(repo,str) or not REPO.fullmatch(repo) or repo in ('.','..'):raise ValueError('invalid_repository')
    if source.get('origin') not in ('original_explicit_github_project','provider_profile_for_catalog_candidate','unconfirmed_related_finding_link'):raise ValueError('invalid_source_origin')
    result=read(RESULTS/(rid.replace(':','-')+'.json'),2*1024*1024)
    if not isinstance(result,dict) or result.get('record_id')!=rid or result.get('project')!=source or result.get('status') not in ('source_leads_only','source_partial'):
        raise ValueError('discovery_result_mismatch')
    return item,source


def policy_digest():
    policy=artifact_rights.load_current_policy()
    return sha(json.dumps(policy,sort_keys=True,default=sorted,separators=(',',':')).encode('ascii'))


def guard(item,policy_hash):
    current,_=entry(item['record_id'])
    if current!=item or not discovery.revalidate_item(item) or policy_digest()!=policy_hash:raise ValueError('identity_or_rights_changed')


def attest_provider(source,check):
    if source['origin']!='provider_profile_for_catalog_candidate':return None
    pid=source.get('provider_project_id')
    if not isinstance(pid,str) or not storage.ID.fullmatch(pid):raise ValueError('invalid_provider_id')
    result=discovery.provider_request('https://api.modrinth.com/v2/project/'+pid,lambda:(check() is None),max_attempts=1)
    if result.get('status')!='ok':raise ValueError('provider_attestation_unavailable')
    data=result.pop('data',None)
    if not isinstance(data,dict) or data.get('id')!=pid or discovery.github_repo(data.get('source_url'))!=(source['owner'],source['repo']):raise ValueError('provider_identity_mismatch')
    check();return result


def fetch_readme(url,check,opener=None):
    client=opener or build_opener(ProxyHandler({}),nvidia_mcp.NoRedirect())
    deadline=time.monotonic()+180
    for attempt in range(2):
        try:
            check()
            if not nemotron_evidence.reserve_source('api.github.com',True,deadline):raise ValueError('provider_rate_deferred')
            check();req=Request(url,headers={'User-Agent':'EpochsOfGenesisResearch/1.0','Accept':'application/vnd.github+json'})
            with client.open(req,timeout=15) as response:
                if response.geturl()!=url:raise ValueError('unsafe_redirect')
                data=bytearray();end=time.monotonic()+30
                while True:
                    if time.monotonic()>end:raise TimeoutError()
                    block=response.read(min(65536,LIMIT+1-len(data)))
                    if not block:break
                    data.extend(block)
                    if len(data)>LIMIT:raise ValueError('response_too_large')
            check();return bytes(data)
        except HTTPError as exc:
            check()
            if exc.code in (401,403):raise ValueError('provider_blocked') from None
            if exc.code==429:raise ValueError('provider_rate_limited') from None
            if exc.code not in (500,502,503,504) or attempt:raise ValueError('provider_http_'+str(exc.code)) from None
        except (URLError,TimeoutError,OSError):
            check()
            if attempt:raise ValueError('provider_unavailable') from None
        time.sleep(1)
    raise ValueError('provider_unavailable')


def validate_readme(raw):
    body=storage.parse(raw)
    if not isinstance(body,dict) or body.get('type')!='file':raise ValueError('invalid_readme_response')
    name,path=body.get('name'),body.get('path')
    if not isinstance(name,str) or not README.fullmatch(name) or path!=name:raise ValueError('invalid_readme_identity')
    if type(body.get('size')) is not int or not 0<=body['size']<=LIMIT:raise ValueError('invalid_readme_size')
    return name


def capture(rid,opener=None):
    item,source=entry(rid);initial_policy=policy_digest();check=lambda:guard(item,initial_policy)
    require_project_path(CACHE);lock=nvidia_mcp.STATE/('github-readme-'+rid.replace(':','-')+'.lock');require_project_path(lock)
    with nvidia_mcp.file_lock(lock,wait=30):
        check();attestation=attest_provider(source,check)
        url='https://api.github.com/repos/'+source['owner']+'/'+source['repo']+'/readme'
        raw=fetch_readme(url,check,opener);name=validate_readme(raw);check()
        digest=sha(raw);obj=CACHE/'objects'/digest[:2]/(digest+'.json');require_project_path(obj);storage.immutable(obj,raw)
        check()
        fingerprint=sha(json.dumps(item,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii'))
        receipt={'schema':'eog-github-readme-capture/v1','record_id':rid,'name':item.get('name'),
          'original_source_link':item.get('original_source_link'),'source_origin':source['origin'],
          'identity_scope':source.get('identity_scope'),'repository':source['owner']+'/'+source['repo'],
          'source_url':url,'readme_name':name,'response_sha256':digest,'size_bytes':len(raw),
          'discovery_item_sha256':fingerprint,'rights_policy_sha256':initial_policy,
          'provider_attestation':attestation,'observed_at':storage.utc(),
          'scope':'Untrusted source text; related repository is not proof of original list identity. No JAR, selection, compatibility or rights determination.'}
        encoded=(json.dumps(receipt,ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n').encode('ascii');receipt_sha=sha(encoded)
        path=CACHE/'receipts'/receipt_sha[:2]/(receipt_sha+'.json');require_project_path(path);check();storage.immutable(path,encoded)
        return {'status':'captured_unverified_source','record_id':rid,'response_sha256':digest,'receipt_sha256':receipt_sha,
                'receipt':path.relative_to(ROOT).as_posix(),'identity_scope':source.get('identity_scope')}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--record-id',required=True);a=p.parse_args()
    try:print(json.dumps(capture(a.record_id),sort_keys=True));return 0
    except (OSError,ValueError,TypeError,KeyError,TimeoutError,RuntimeError) as exc:
        code=str(exc) if isinstance(exc,ValueError) and re.fullmatch('[a-z0-9_]{1,80}',str(exc)) else 'capture_error'
        print(json.dumps({'status':'deferred','reason':code}));return 1
if __name__=='__main__':raise SystemExit(main())
