"""Offline, bounded, candidate-only triage of already retained GitHub READMEs.

No network, model, JAR, canonical index changes, or source instructions. Literal
keyword/link occurrences are leads in a repository and never claims about the
original list record, installed version, licensing, compatibility, or behavior.
Use --work to start, --status for progress, --stop to request a graceful stop,
and --resume to clear only that stop marker under the singleton lock and resume.
"""
from __future__ import annotations
import argparse,base64,contextlib,hashlib,json,re,stat,sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights,github_readme_capture as capture,github_readme_queue as source_queue,mod_index
import nemotron_rights_prefilter as rights,nemotron_rights_state_gate as state_gate,nvidia_mcp
import modrinth_capture_queue as common
from nemotron_import_coordinator import require_project_path

SOURCE=ROOT/'.cache/agent/github-readme-queue';STATE=ROOT/'.cache/agent/github-readme-triage'
DISCOVERY_LOCK=nvidia_mcp.STATE/'github-release-discovery.lock';README_LOCK=SOURCE/'worker.lock'
OBJECTS=capture.CACHE/'objects';RECEIPTS=capture.CACHE/'receipts'
SHA=re.compile(r'^[0-9a-f]{64}$');GIT_SHA=re.compile(r'^[0-9a-f]{40}$')
MAX_OUTPUT=96*1024;MAX_LINES=100000;MAX_LINE_BYTES=4096;MAX_HITS=96;MAX_LINKS=32
TERMS={
 'dependencies':('dependency','dependencies','requires','requirement'),
 'integration':('integration','compatibility','compatible','incompatible'),
 'stability':('crash','conflict','migration','breaking'),
 'configuration':('configuration','config','datapack'),
 'side':('client','server'),
 'version':('minecraft','neoforge','forge','fabric'),
 'rights':('license','licence'),
 'world':('worldgen','world generation'),
}
PATTERNS=[(category,term,re.compile(r'(?<![A-Za-z0-9_])'+re.escape(term)+r'(?![A-Za-z0-9_])',re.I)) for category,words in TERMS.items() for term in words]
URL=re.compile(r'https://(?:github\.com/[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}|modrinth\.com/mod/[A-Za-z0-9_.-]{3,64}|(?:www\.)?curseforge\.com/minecraft/mc-mods/[A-Za-z0-9_-]{2,100})(?=$|[\s<>\]\)}.,;!])',re.I)

def sha(data):return hashlib.sha256(data).hexdigest()
def raw(path,limit):
    require_project_path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size>limit:raise ValueError('missing_or_unsafe_input')
    with path.open('rb') as f:data=f.read(limit+1)
    if len(data)>limit:raise ValueError('missing_or_unsafe_input')
    return data
def parsed(path,limit):return capture.storage.parse(raw(path,limit))
def queue_snapshot():
    data=raw(SOURCE/'queue.json',8*1024*1024);obj=capture.storage.parse(data);source_queue.validate(obj)
    return obj,sha(data)
def policy_hash():return capture.policy_digest()
@contextlib.contextmanager
def evidence_guard():
    # Freeze both cooperative evidence producers before classifying or reading
    # per-record bytes. Neither producer acquires these locks in reverse order.
    require_project_path(DISCOVERY_LOCK);require_project_path(README_LOCK)
    with nvidia_mcp.file_lock(DISCOVERY_LOCK,wait=1):
      with nvidia_mcp.file_lock(README_LOCK,wait=1):yield
def index_source(job):
    item=job.get('discovery_item');source=item.get('source') if isinstance(item,dict) else None
    if not isinstance(source,dict):raise ValueError('source_identity_unavailable')
    owner,repo=source.get('owner'),source.get('repo')
    if not isinstance(owner,str) or not capture.REPO.fullmatch(owner) or owner in ('.','..') or not isinstance(repo,str) or not capture.REPO.fullmatch(repo) or repo in ('.','..'):raise ValueError('invalid_repository')
    return item,source,'github:'+owner.lower()+'/'+repo.lower().removesuffix('.git')

def github_key(url):
    if not isinstance(url,str) or len(url)>2048:return None
    try:
        p=urlsplit(url)
        if p.scheme!='https' or p.username or p.password or p.port not in (None,443):return None
        parts=p.path.strip('/').split('/')
        if p.hostname=='api.github.com' and len(parts)>=3 and parts[0]=='repos':parts=parts[1:]
        elif p.hostname!='github.com':return None
        if len(parts)<2 or any(not capture.REPO.fullmatch(x) or x in ('.','..') for x in parts[:2]):return None
        return 'github:'+parts[0].lower()+'/'+parts[1].lower().removesuffix('.git')
    except ValueError:return None

def held_related_repositories(gate):
    """Block source content linked by any currently transitively held row.

    Related links are conservative read-denials only, never identity aliases.
    Read structural URL fields from the already-pinned research metadata; do
    not open held README/JAR bodies or interpret source prose as instructions.
    """
    held=set(gate['held_record_ids']);data=raw(Path(gate['files']['research']),gate['file_limits']['research'])
    if sha(data)!=gate['content_sha256']['research']:raise ValueError('rights_inputs_changed')
    blocked=set()
    for row in rights.jsonl(data):
        if row.get('record_id') not in held:continue
        urls=[row.get('source_link')]
        for attempt in row.get('attempts',[]):
            if isinstance(attempt,dict):urls.append(attempt.get('target'))
        for finding in row.get('findings',[]):
            if not isinstance(finding,dict):continue
            urls.append(finding.get('source_url'))
            text=finding.get('summary');prefix='Provider project metadata: '
            if finding.get('field')=='provider_project_discovery_profile' and isinstance(text,str) and text.startswith(prefix) and text.endswith('.'):
                try:profile=json.loads(text[len(prefix):-1])
                except (ValueError,TypeError):continue
                if isinstance(profile,dict):urls.extend(profile.get(k) for k in ('source_url','issues_url','wiki_url'))
        for url in urls:
            key=github_key(url)
            if key:blocked.add(key)
    return blocked

def check_repo(gate,rid,key):
    if gate['statuses'].get(rid)=='held':raise ValueError('rights_held')
    if gate['statuses'].get(rid)!='allowed':raise ValueError('rights_identity_unverified')
    if key in gate['held_keys'] or key in held_related_repositories(gate):raise ValueError('rights_held')

def safe_url(value):
    try:
        parsed=urlsplit(value)
        if parsed.scheme!='https' or parsed.username or parsed.password or parsed.port not in (None,443) or parsed.query or parsed.fragment:return False
        if parsed.hostname not in ('github.com','modrinth.com','curseforge.com','www.curseforge.com'):return False
        return not any(x in ('.','..') for x in parsed.path.split('/'))
    except ValueError:return False

def observations(data):
    lines=data.splitlines();hits=[];links=[];seen=set();skipped=0
    if len(lines)>MAX_LINES:raise ValueError('readme_too_many_lines')
    for number,line in enumerate(lines,1):
        if len(line)>MAX_LINE_BYTES:skipped+=1;continue
        try:text=line.decode('utf8')
        except UnicodeDecodeError:raise ValueError('readme_non_utf8') from None
        line_sha=sha(line)
        for category,term,pattern in PATTERNS:
            if len(hits)<MAX_HITS and pattern.search(text):hits.append({'category':category,'literal':term,'line':number,'line_sha256':line_sha})
        for match in URL.finditer(text):
            url=match.group(0).rstrip('.')
            # A match directly followed by a query/fragment is not retained.
            if match.end()<len(text) and text[match.end()] in '?#':continue
            if url not in seen and len(links)<MAX_LINKS and safe_url(url):links.append({'url':url,'line':number,'line_sha256':line_sha,'scope':'unconfirmed hyperlink in untrusted repository README'});seen.add(url)
    return {'keyword_leads':hits,'link_leads':links,'line_count':len(lines),'lines_skipped_overlong':skipped,
            'keyword_limit':MAX_HITS,'link_limit':MAX_LINKS,'keyword_limit_reached':len(hits)==MAX_HITS,
            'link_limit_reached':len(links)==MAX_LINKS,'observation_scope':'Literal occurrences only; no semantic conclusion or absence inference.'}

def body_bytes(body,source,receipt):
    if not isinstance(body,dict) or capture.validate_readme(json.dumps(body).encode('utf8'))!=receipt['readme_name']:raise ValueError('invalid_readme_response')
    if body.get('encoding')!='base64' or not isinstance(body.get('content'),str):raise ValueError('readme_content_unavailable')
    if not isinstance(body.get('sha'),str) or not GIT_SHA.fullmatch(body['sha']):raise ValueError('invalid_git_blob_sha')
    expected='/'+source['owner']+'/'+source['repo']+'/blob/'
    html=body.get('html_url')
    if not isinstance(html,str) or len(html)>2048:raise ValueError('readme_repository_mismatch')
    try:parts=urlsplit(html)
    except ValueError:raise ValueError('readme_repository_mismatch') from None
    if parts.scheme!='https' or parts.hostname!='github.com' or parts.username or parts.password or parts.port not in (None,443) or parts.query or parts.fragment or not parts.path.lower().startswith(expected.lower()) or not parts.path.endswith('/'+receipt['readme_name']):raise ValueError('readme_repository_mismatch')
    try:content=base64.b64decode(''.join(body['content'].split()),validate=True)
    except (ValueError,TypeError):raise ValueError('invalid_readme_content') from None
    if len(content)!=body['size'] or len(content)>capture.LIMIT:raise ValueError('readme_content_size_mismatch')
    blob=hashlib.sha1(b'blob '+str(len(content)).encode('ascii')+b'\0'+content).hexdigest()
    if blob!=body['sha']:raise ValueError('readme_blob_hash_mismatch')
    return content,blob

def build(job,queue_hash,queue):
    rid=job['record_id'];item,source,key=index_source(job)
    if job.get('deferred_reason'):raise ValueError('source_queue_deferred')
    with evidence_guard(),state_gate.hold(wait=30):
      with rights.guarded_metadata(ROOT) as gate:
        check_repo(gate,rid,key)
        rights.check_unchanged(ROOT,gate,rid)
        # Discovery also checks held-row related-repository aliases. Do this
        # before opening the per-record discovery or capture result bytes.
        if not capture.discovery.revalidate_item(item):raise ValueError('source_identity_or_rights_changed')
        current,current_hash=queue_snapshot()
        if current_hash!=queue_hash or current!=queue:raise ValueError('source_queue_changed')
        if sha(raw(capture.QUEUE,8*1024*1024))!=queue['discovery_queue_sha256']:raise ValueError('discovery_queue_changed')
        dresult=raw(capture.RESULTS/(rid.replace(':','-')+'.json'),2*1024*1024)
        if sha(dresult)!=job.get('discovery_result_sha256'):raise ValueError('discovery_result_changed')
        actual,actual_source=capture.entry(rid)
        if actual!=item or actual_source!=source:raise ValueError('source_identity_changed')
        current_policy=policy_hash();capture.guard(item,current_policy)
        result_raw=raw(SOURCE/'results'/(rid.replace(':','-')+'.json'),65536);result=capture.storage.parse(result_raw)
        if not isinstance(result,dict) or result.get('job')!=job or not isinstance(result.get('attempts'),list) or not 0<len(result['attempts'])<=2:raise ValueError('source_result_mismatch')
        attempt=result['attempts'][-1]
        if not isinstance(attempt,dict) or attempt.get('status')!='captured_unverified_source' or attempt.get('record_id')!=rid or attempt.get('identity_scope')!=source.get('identity_scope'):raise ValueError('source_not_captured')
        response_sha,receipt_sha=attempt.get('response_sha256'),attempt.get('receipt_sha256')
        if not isinstance(response_sha,str) or not SHA.fullmatch(response_sha) or not isinstance(receipt_sha,str) or not SHA.fullmatch(receipt_sha):raise ValueError('invalid_source_digest')
        if response_sha in artifact_rights.load_current_policy()['sha256']:raise ValueError('rights_held')
        rel='.cache/mod-research/source-captures/github-readme/receipts/'+receipt_sha[:2]+'/'+receipt_sha+'.json'
        if attempt.get('receipt')!=rel:raise ValueError('receipt_path_mismatch')
        receipt_raw=raw(RECEIPTS/receipt_sha[:2]/(receipt_sha+'.json'),16384)
        if sha(receipt_raw)!=receipt_sha:raise ValueError('receipt_hash_mismatch')
        receipt=capture.storage.parse(receipt_raw)
        expected={'schema':'eog-github-readme-capture/v1','record_id':rid,'name':item.get('name'),
          'original_source_link':item.get('original_source_link'),'source_origin':source['origin'],'identity_scope':source.get('identity_scope'),
          'repository':source['owner']+'/'+source['repo'],'source_url':'https://api.github.com/repos/'+source['owner']+'/'+source['repo']+'/readme',
          'response_sha256':response_sha,'discovery_item_sha256':sha(json.dumps(item,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii'))}
        if not isinstance(receipt,dict) or any(receipt.get(k)!=v for k,v in expected.items()) or not isinstance(receipt.get('rights_policy_sha256'),str) or not SHA.fullmatch(receipt['rights_policy_sha256']):raise ValueError('receipt_identity_mismatch')
        mod_index._utc(receipt.get('observed_at'))
        response=raw(OBJECTS/response_sha[:2]/(response_sha+'.json'),capture.LIMIT)
        if sha(response)!=response_sha or type(receipt.get('size_bytes')) is not int or receipt['size_bytes']!=len(response):raise ValueError('response_hash_mismatch')
        body=capture.storage.parse(response);content,blob=body_bytes(body,source,receipt)
        leads=observations(content)
        output={'schema':'eog-github-readme-literal-leads/v1','record_id':rid,'name':item.get('name'),
          'original_source_link':item.get('original_source_link'),'repository':receipt['repository'],'source_origin':source['origin'],
          'identity_scope':source.get('identity_scope'),'source_url':receipt['source_url'],'readme_name':receipt['readme_name'],
          'source_response_sha256':response_sha,'capture_receipt_sha256':receipt_sha,'git_blob_sha1':blob,
          'discovery_item_sha256':receipt['discovery_item_sha256'],'discovery_queue_sha256':queue['discovery_queue_sha256'],
          'discovery_result_sha256':job['discovery_result_sha256'],'source_result_sha256':sha(result_raw),'queue_sha256':queue_hash,
          'rights_policy_sha256_current':current_policy,'observed_at':receipt.get('observed_at'),
          'attestation_limit':'Provider-profile identity is candidate-only and its historical response hash was not independently replayed.' if source['origin']=='provider_profile_for_catalog_candidate' else 'Repository association with the original list record remains unverified.',
          'scope':'Unmerged leads from an untrusted repository README; original list identity, artifact, runtime, compatibility and rights remain unverified.',
          **leads}
        capture.guard(item,current_policy);rights.check_unchanged(ROOT,gate,rid)
        if queue_snapshot()[1]!=queue_hash or sha(raw(capture.RESULTS/(rid.replace(':','-')+'.json'),2*1024*1024))!=job['discovery_result_sha256'] or sha(raw(SOURCE/'results'/(rid.replace(':','-')+'.json'),65536))!=sha(result_raw):raise ValueError('input_changed_during_triage')
        return output

def publish(job,queue_hash,output,encoded):
    rid=job['record_id'];item,source,key=index_source(job)
    with evidence_guard(),state_gate.hold(wait=30):
      with rights.guarded_metadata(ROOT) as gate:
        check_repo(gate,rid,key)
        rights.check_unchanged(ROOT,gate,rid)
        if not capture.discovery.revalidate_item(item):raise ValueError('source_identity_or_rights_changed')
        if queue_snapshot()[1]!=queue_hash or policy_hash()!=output['rights_policy_sha256_current']:raise ValueError('input_changed_during_triage')
        capture.guard(item,output['rights_policy_sha256_current'])
        if sha(raw(capture.QUEUE,8*1024*1024))!=output['discovery_queue_sha256'] or sha(raw(capture.RESULTS/(rid.replace(':','-')+'.json'),2*1024*1024))!=output['discovery_result_sha256']:raise ValueError('input_changed_during_triage')
        if sha(raw(SOURCE/'results'/(rid.replace(':','-')+'.json'),65536))!=output['source_result_sha256']:raise ValueError('input_changed_during_triage')
        digest=sha(encoded);target=STATE/'candidates'/(rid.replace(':','-')+'--'+digest+'.json')
        require_project_path(target);capture.storage.immutable(target,encoded)
        result={'record_id':rid,'status':'candidate_only','candidate_sha256':digest,'candidate':target.relative_to(ROOT).as_posix(),'queue_sha256':queue_hash}
        common.atomic(STATE/'results'/(rid.replace(':','-')+'.json'),result)
        rights.check_unchanged(ROOT,gate,rid)
        return result

def reuse(job,queue_hash,queue):
    # Rebuild from the currently authenticated receipt, response and Git blob
    # before trusting even an already content-addressed candidate.
    output=build(job,queue_hash,queue)
    encoded=(json.dumps(output,sort_keys=True,ensure_ascii=True,separators=(',',':'))+'\n').encode('ascii')
    if len(encoded)>MAX_OUTPUT:raise ValueError('candidate_too_large')
    rid=job['record_id'];item,source,key=index_source(job);path=STATE/'results'/(rid.replace(':','-')+'.json')
    if not path.exists():return None,output,encoded
    with evidence_guard(),state_gate.hold(wait=30):
      with rights.guarded_metadata(ROOT) as gate:
        check_repo(gate,rid,key)
        rights.check_unchanged(ROOT,gate,rid)
        if not capture.discovery.revalidate_item(item):return None,output,encoded
        if queue_snapshot()[1]!=queue_hash:return None,output,encoded
        saved=parsed(path,65536)
        if not isinstance(saved,dict) or saved.get('status')!='candidate_only' or saved.get('record_id')!=rid or saved.get('queue_sha256')!=queue_hash:return None,output,encoded
        digest=saved.get('candidate_sha256')
        if not isinstance(digest,str) or not SHA.fullmatch(digest):return None,output,encoded
        if digest!=sha(encoded):return None,output,encoded
        expected='.cache/agent/github-readme-triage/candidates/'+rid.replace(':','-')+'--'+digest+'.json'
        if saved.get('candidate')!=expected:return None,output,encoded
        candidate_raw=raw(ROOT/expected,MAX_OUTPUT)
        if sha(candidate_raw)!=digest or candidate_raw!=encoded:return None,output,encoded
        candidate=capture.storage.parse(candidate_raw);current_policy=policy_hash()
        if not isinstance(candidate,dict) or candidate.get('schema')!='eog-github-readme-literal-leads/v1' or candidate.get('record_id')!=rid or candidate.get('queue_sha256')!=queue_hash or candidate.get('rights_policy_sha256_current')!=current_policy or candidate.get('repository')!=source['owner']+'/'+source['repo']:return None,output,encoded
        capture.guard(item,current_policy)
        if sha(raw(capture.QUEUE,8*1024*1024))!=candidate.get('discovery_queue_sha256') or sha(raw(capture.RESULTS/(rid.replace(':','-')+'.json'),2*1024*1024))!=candidate.get('discovery_result_sha256'):return None,output,encoded
        if sha(raw(SOURCE/'results'/(rid.replace(':','-')+'.json'),65536))!=candidate.get('source_result_sha256'):return None,output,encoded
        rights.check_unchanged(ROOT,gate,rid)
        if queue_snapshot()[1]!=queue_hash:return None,output,encoded
        return saved,output,encoded

def work():
    queue,queue_hash=queue_snapshot();counts={'total':len(queue['items']),'candidate_only':0,'deferred':0,'predeferred':0}
    for job in queue['items']:
        if (STATE/'stop.requested').exists():common.atomic(STATE/'progress.json',{'status':'stopped','counts':counts});return 'stopped'
        rid=job['record_id']
        if job.get('deferred_reason'):counts['predeferred']+=1;continue
        try:
            saved,output,encoded=reuse(job,queue_hash,queue)
            result=saved or publish(job,queue_hash,output,encoded)
            counts['candidate_only']+=1
        except (OSError,ValueError,TypeError,KeyError,TimeoutError) as exc:
            code=str(exc) if isinstance(exc,ValueError) and re.fullmatch('[a-z0-9_]{1,80}',str(exc)) else 'triage_error'
            result={'record_id':rid,'status':'deferred','reason':code,'queue_sha256':queue_hash};counts['deferred']+=1
        if result['status']=='deferred':common.atomic(STATE/'results'/(rid.replace(':','-')+'.json'),result)
        common.atomic(STATE/'progress.json',{'status':'running','last_record_id':rid,'counts':dict(counts)})
    common.atomic(STATE/'progress.json',{'status':'queue_exhausted','counts':counts})
    return 'queue_exhausted'

def main():
    p=argparse.ArgumentParser(description=__doc__);group=p.add_mutually_exclusive_group(required=True)
    for flag in ('work','status','stop','resume'):group.add_argument('--'+flag,action='store_true')
    args=p.parse_args()
    try:
        require_project_path(STATE);STATE.mkdir(parents=True,exist_ok=True)
        if args.status:
            path=STATE/'progress.json';phase_path=STATE/'phase-progress.json'
            current=parsed(path,65536) if path.exists() else {'status':'not_started'}
            print(json.dumps({'phase':parsed(phase_path,65536),'triage':current} if phase_path.exists() else current));return 0
        if args.stop:
            common.atomic(STATE/'stop.requested',{'requested_at':common.utc()});print(json.dumps({'status':'stop_requested'}));return 0
        # Always use phase scheduling for CLI work; direct --work would
        # contend with the active source pipeline's non-FIFO state gate.
        import github_readme_phase as phase
        return phase.main()
    except (OSError,ValueError,TypeError,KeyError,TimeoutError) as exc:
        reason=str(exc) if isinstance(exc,ValueError) and re.fullmatch('[a-z0-9_]{1,80}',str(exc)) else 'triage_error'
        print(json.dumps({'status':'deferred','reason':reason}));return 2
if __name__=='__main__':raise SystemExit(main())
