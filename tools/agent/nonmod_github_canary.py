"""Candidate-only GitHub discovery for non-Modrinth list rows.

One project-local row per invocation. No JAR download, model call, canonical
merge, selection, failure declaration, or identity assertion. Search response
bytes are not retained: results can contain unrelated held-project text.
"""
from __future__ import annotations
import argparse,contextlib,hashlib,json,os,re,sys,time
from datetime import datetime,timezone
from pathlib import Path
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,build_opener,ProxyHandler
from urllib.error import HTTPError,URLError

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import github_readme_phase as phase,github_readme_triage as triage
import nemotron_rights_state_gate as state,nemotron_rights_prefilter as rights
import nemotron_import as importer,nemotron_evidence as evidence,nvidia_mcp
import nemotron_import_coordinator as jar
from nemotron_import_coordinator import require_project_path

STATE=ROOT/'.cache/agent/nonmod-github-discovery-canary'
QUEUE=STATE/'queue.json';STOP=STATE/'stop.requested';PROGRESS=STATE/'progress.json'
RESEARCH=ROOT/'docs/research/research-findings.jsonl'
RID=re.compile(r'^(manifest|reserve|excluded):[0-9]{6}$')
NAME=re.compile(r'^[A-Za-z0-9_.-]{1,100}$')
MAX_RESPONSE=2*1024*1024
MAX_SEARCH_RESULTS=5
ATTEMPTS=2
MAX_RECORD_ATTEMPTS=2
MAX_CONTENTION=3
MAX_PROVIDER_ERRORS=3
GATE_YIELD_SECONDS=1
class StopRequested(Exception):pass
class PhaseWaiting(Exception):pass
class PreflightContention(Exception):pass
class CircuitPersistFailed(Exception):pass

def safe(path):
 require_project_path(path);return path
def digest(raw):return hashlib.sha256(raw).hexdigest()
def canonical(value):return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode('ascii')
def now():return datetime.now(timezone.utc).isoformat(timespec='seconds')
def read(path,limit):
 with safe(path).open('rb') as stream:data=stream.read(limit+1)
 if len(data)>limit:raise ValueError('input_too_large')
 return data
def row_identity(rid):
 if not isinstance(rid,str) or not RID.fullmatch(rid):raise ValueError('invalid_record')
 rows=[]
 for line in read(RESEARCH,64*1024*1024).splitlines():
  if not line.strip():continue
  row=importer.strict_json(line)
  if isinstance(row,dict) and row.get('record_id')==rid:rows.append(row)
 if len(rows)!=1:raise ValueError('record_identity_ambiguous')
 row=rows[0];identity={k:row.get(k) for k in ('record_id','name','research_list','source_link')}
 if (not isinstance(identity['name'],str) or not 1<=len(identity['name'])<=512 or
     identity['research_list'] not in ('manifest','reserve','excluded') or
     not isinstance(identity['source_link'],str)):raise ValueError('invalid_record_identity')
 host=(urlsplit(identity['source_link']).hostname or '').lower()
 if host in ('modrinth.com','www.modrinth.com','api.modrinth.com'):raise ValueError('not_nonmod_record')
 return identity
def query_for(identity):
 # Treat names as data, not GitHub search syntax.
 words=re.findall(r'[A-Za-z0-9_.-]+',identity['name'])
 text=' '.join(words)[:80].strip()
 if not text:raise ValueError('unsearchable_name')
 return text+' in:name'
def repo_key(value):
 if not isinstance(value,str) or len(value)>201 or value.count('/')!=1:return None
 owner,repo=value.split('/')
 if not NAME.fullmatch(owner) or not NAME.fullmatch(repo) or owner in ('.','..') or repo in ('.','..'):return None
 return 'github:'+owner.lower()+'/'+repo.lower()
@contextlib.contextmanager
def concurrent_phase():
 global_lock=ROOT/'.cache/agent/nvidia-source-bound/jobs/global-scheduler.lock'
 with contextlib.ExitStack() as stack:
  stack.enter_context(jar.coordinator_lock())
  for path in (jar.SCHEDULER_LOCK,global_lock):
   safe(path);path.parent.mkdir(parents=True,exist_ok=True);safe(path)
   stack.enter_context(nvidia_mcp.file_lock(path,wait=0))
  if phase.nvidia_orphan_exists():raise PhaseWaiting()
  yield

@contextlib.contextmanager
def identity_guard(identity,repo=None):
 """Hold current transitive rights and identity through protected I/O."""
 try:
  with concurrent_phase(),state.hold(wait=30),rights.guarded_metadata(ROOT) as gate:
   rid=identity['record_id']
   if gate['statuses'].get(rid)!='allowed':raise ValueError('rights_or_identity_unverified')
   rights.check_unchanged(ROOT,gate,rid)
   if row_identity(rid)!=identity:raise ValueError('record_identity_changed')
   if repo is not None:triage.check_repo(gate,rid,repo)
   yield gate
   rights.check_unchanged(ROOT,gate,rid)
 finally:
  # Cooperative pause reduces reacquisition pressure; Windows locks are not FIFO.
  time.sleep(GATE_YIELD_SECONDS)
def guard(identity,repo=None):
 if STOP.exists():raise StopRequested()
 with identity_guard(identity,repo):pass
def search_projection(raw,identity):
 data=importer.strict_json(raw)
 if not isinstance(data,dict) or not isinstance(data.get('items'),list):raise ValueError('invalid_search_response')
 output=[];seen=set()
 with identity_guard(identity) as gate:
  for item in data['items'][:100]:
   if not isinstance(item,dict):continue
   fullname=item.get('full_name');key=repo_key(fullname);pid=item.get('id')
   if key is None or type(pid) is not int or pid<=0 or key in seen:continue
   html=item.get('html_url')
   if not isinstance(html,str) or html.lower()!='https://github.com/'+fullname.lower():continue
   try:triage.check_repo(gate,identity['record_id'],key)
   except ValueError as exc:
    if str(exc)=='rights_held':continue
    raise
   seen.add(key);output.append({'repository':fullname,'repository_key':key,'github_repository_id':pid})
   if len(output)>=MAX_SEARCH_RESULTS:break
 return output
def request(url,identity,repo=None,opener=None,before_http=None,on_blocked=None):
 p=urlsplit(url)
 if p.scheme!='https' or p.hostname!='api.github.com' or p.username or p.password or p.port not in (None,443) or p.fragment:raise ValueError('invalid_endpoint')
 client=opener or build_opener(ProxyHandler({}),nvidia_mcp.NoRedirect());deadline=time.monotonic()+150;last='provider_unavailable'
 for attempt in range(ATTEMPTS):
  guard(identity,repo)
  try:
   if not evidence.reserve_source('api.github.com',True,deadline):return None,'rate_deferred'
   guard(identity,repo)
   req=Request(url,headers={'User-Agent':'EpochsOfGenesisResearch/1.0','Accept':'application/vnd.github+json'})
   if before_http is not None:
    try:before_http()
    except (PhaseWaiting,TimeoutError):raise PreflightContention() from None
   with client.open(req,timeout=15) as response:
    if response.geturl()!=url:raise ValueError('redirect_refused')
    data=bytearray();end=time.monotonic()+30
    while True:
     if time.monotonic()>end:raise TimeoutError()
     block=response.read(min(65536,MAX_RESPONSE+1-len(data)))
     if not block:break
     data.extend(block)
     if len(data)>MAX_RESPONSE:raise ValueError('response_too_large')
   guard(identity,repo);return bytes(data),'observed'
  except PreflightContention:raise
  except HTTPError as exc:
   last='http_'+str(exc.code)
   if exc.code in (403,429) and on_blocked is not None:on_blocked(last)
   guard(identity,repo)
   if exc.code not in (500,502,503,504):return None,last
  except (URLError,TimeoutError,OSError):
   guard(identity,repo)
  except ValueError as exc:
   guard(identity,repo)
   if str(exc) in ('redirect_refused','response_too_large'):return None,str(exc)
   raise
  if attempt+1<ATTEMPTS:time.sleep(1)
 return None,last
def put(path,data):
 safe(path);safe(path.parent);importer.write_immutable(path,data)
def commit_receipt(identity,lead,url,status,raw=None,repo=None,extra=None):
 with identity_guard(identity,repo) as gate:
  rid=identity['record_id']
  if extra is not None and 'candidates' in extra:
   # The hold set may have changed after search parsing. Only publish still
   # allowed candidate keys, using the very same guarded metadata snapshot.
   allowed=[]
   for candidate in extra['candidates']:
    try:triage.check_repo(gate,rid,candidate['repository_key'])
    except ValueError as exc:
     if str(exc)=='rights_held':continue
     raise
    allowed.append(candidate)
   extra['candidates'][:]=allowed
  objsha=None
  if raw is not None:
   objsha=digest(raw);obj=safe(STATE/'objects'/objsha[:2]/(objsha+'.json'));put(obj,raw)
  receipt={'schema':'eog-nonmod-github-discovery/v1','identity':identity,
   'lead_id':lead,'endpoint':url,'status':status,'observed_at':now(),
   'response_sha256':objsha,'scope':'unselected_candidate_original_row_identity_unconfirmed',
   'limitations':['No artifact download, release selection, canonical merge or research completion.']}
  if extra is not None:receipt['candidate_metadata']=extra
  data=canonical(receipt)+b'\n';sha=digest(data)
  rights.check_unchanged(ROOT,gate,rid);put(STATE/'receipts'/sha[:2]/(sha+'.json'),data)
  return sha
def discover(identity,opener=None,before_http=None,on_blocked=None):
 query=query_for(identity)
 search='https://api.github.com/search/repositories?'+urlencode({'q':query,'per_page':20})
 guard(identity);raw_search,status=request(search,identity,opener=opener,before_http=before_http,on_blocked=on_blocked)
 if raw_search is None:
  receipt=commit_receipt(identity,'github-search:'+digest(search.encode()),search,status)
  return {'status':'deferred','reason':status,'search_receipt_sha256':receipt,'candidates':[]}
 try:candidates=search_projection(raw_search,identity)
 except (ValueError,UnicodeError,TypeError,RecursionError) as exc:
  if isinstance(exc,ValueError) and not isinstance(exc,json.JSONDecodeError) and str(exc)!='invalid_search_response':raise
  receipt=commit_receipt(identity,'github-search:'+digest(search.encode()),search,'invalid_response',
    extra={'query':query,'response_sha256_not_retained':digest(raw_search),'candidates':[]})
  return {'status':'deferred','reason':'invalid_response','search_receipt_sha256':receipt,'candidates':[]}
 # This exact endpoint/hash is observational only: raw mixed search responses
 # are discarded because other search hits can represent held projects.
 receipt=commit_receipt(identity,'github-search:'+digest(search.encode()),search,'candidate_keys_only',
   extra={'query':query,'response_sha256_not_retained':digest(raw_search),'candidates':candidates})
 if not candidates:
  return {'status':'deferred','reason':'no_candidates_observed','search_observed':True,'search_receipt_sha256':receipt,'candidates':[]}
 results=[]
 for candidate in candidates:
  if STOP.exists():raise StopRequested()
  key=candidate['repository_key'];owner,repo=candidate['repository'].split('/')
  root='https://api.github.com/repos/'+owner+'/'+repo
  metadata,ms=request(root,identity,key,opener=opener,before_http=before_http,on_blocked=on_blocked)
  if metadata is None:
   r=commit_receipt(identity,key+'#project',root,ms,repo=key)
   results.append({'repository_key':key,'project_status':ms,'project_receipt_sha256':r})
   if ms in ('http_403','http_429'):return {'status':'deferred','reason':ms,'search_receipt_sha256':receipt,'candidates':results}
   continue
  try:project=importer.strict_json(metadata)
  except (ValueError,UnicodeError,TypeError,RecursionError):project=None
  if (not isinstance(project,dict) or project.get('id')!=candidate['github_repository_id'] or
      repo_key(project.get('full_name'))!=key or str(project.get('html_url','')).lower()!='https://github.com/'+candidate['repository'].lower()):
   r=commit_receipt(identity,key+'#project',root,'identity_mismatch',repo=key)
   results.append({'repository_key':key,'project_status':'identity_mismatch','project_receipt_sha256':r});continue
  r=commit_receipt(identity,key+'#project',root,'observed',raw=metadata,repo=key)
  url=root+'/releases?'+urlencode({'per_page':20,'page':1})
  releases,rs=request(url,identity,key,opener=opener,before_http=before_http,on_blocked=on_blocked)
  if releases is not None:
   try:valid_releases=isinstance(importer.strict_json(releases),list)
   except (ValueError,UnicodeError,TypeError,RecursionError):valid_releases=False
   if not valid_releases:releases=None;rs='invalid_response'
  rr=commit_receipt(identity,key+'#releases-page-1',url,rs,raw=releases,repo=key)
  results.append({'repository_key':key,'project_status':'observed','project_receipt_sha256':r,
                  'release_status':rs,'release_receipt_sha256':rr})
  if rs in ('http_403','http_429'):return {'status':'deferred','reason':rs,'search_receipt_sha256':receipt,'candidates':results}
 return {'status':'candidate_only','search_receipt_sha256':receipt,'candidates':results,
  'scope':'Unselected candidates; search is name-based and does not authenticate original list identity.'}

def atomic(path,value):
 safe(path);path.parent.mkdir(parents=True,exist_ok=True);safe(path.parent)
 data=canonical(value)+b'\n';fd,name=__import__('tempfile').mkstemp(prefix='.progress-',suffix='.tmp',dir=path.parent)
 try:
  with os.fdopen(fd,'wb') as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
  os.replace(name,path)
 finally:
  if os.path.exists(name):os.unlink(name)
def prepare_queue():
 with state.hold(wait=30),rights.guarded_metadata(ROOT) as gate:
  rows=[]
  for line in read(RESEARCH,64*1024*1024).splitlines():
   if not line.strip():continue
   row=importer.strict_json(line)
   if not isinstance(row,dict):raise ValueError('invalid_research')
   identity={k:row.get(k) for k in ('record_id','name','research_list','source_link')}
   rid=identity['record_id']
   if (not isinstance(rid,str) or not RID.fullmatch(rid) or
       not isinstance(identity['name'],str) or not 1<=len(identity['name'])<=512 or
       identity['research_list'] not in ('manifest','reserve','excluded') or
       not isinstance(identity['source_link'],str)):raise ValueError('invalid_record')
   host=(urlsplit(identity['source_link']).hostname or '').lower()
   if host in ('modrinth.com','www.modrinth.com','api.modrinth.com'):continue
   if gate['statuses'].get(rid)=='allowed':rows.append(identity)
  if len(rows)>10000 or len({x['record_id'] for x in rows})!=len(rows):raise ValueError('ambiguous_queue')
  rights.check_unchanged(ROOT,gate)
  if not rows:raise ValueError('no_eligible_canary_record')
  return {'schema':'eog-nonmod-github-canary/v1','record_limit':1,'items':rows[:1],
          'scope':'One unselected candidate record; no original project identity or research completion.'}
def valid_queue(queue):
 if (not isinstance(queue,dict) or queue.get('schema')!='eog-nonmod-github-canary/v1' or type(queue.get('record_limit')) is not int or
     queue['record_limit']!=1 or not isinstance(queue.get('items'),list) or len(queue['items'])!=1):raise ValueError('invalid_queue')
 seen=set()
 for identity in queue['items']:
  if not isinstance(identity,dict) or set(identity)!={'record_id','name','research_list','source_link'}:raise ValueError('invalid_queue')
  rid=identity.get('record_id')
  if not isinstance(rid,str) or not RID.fullmatch(rid) or rid in seen:raise ValueError('invalid_queue')
  if not isinstance(identity['name'],str) or not isinstance(identity['source_link'],str) or identity['research_list'] not in ('manifest','reserve','excluded'):raise ValueError('invalid_queue')
  seen.add(rid)
 return queue
def checked_receipt(value,identity,lead):
 if not isinstance(value,str) or not re.fullmatch(r'[a-f0-9]{64}',value):raise ValueError('invalid_saved_receipt')
 path=STATE/'receipts'/value[:2]/(value+'.json');data=read(path,65536)
 if digest(data)!=value:raise ValueError('saved_receipt_changed')
 obj=importer.strict_json(data)
 if (not isinstance(obj,dict) or obj.get('schema')!='eog-nonmod-github-discovery/v1' or
     obj.get('identity')!=identity or obj.get('lead_id')!=lead or
     obj.get('scope')!='unselected_candidate_original_row_identity_unconfirmed'):
  raise ValueError('saved_receipt_identity_changed')
 return obj
def checked_object(receipt):
 sha=receipt.get('response_sha256')
 if not isinstance(sha,str) or not re.fullmatch(r'[a-f0-9]{64}',sha):raise ValueError('saved_object_missing')
 data=read(STATE/'objects'/sha[:2]/(sha+'.json'),MAX_RESPONSE)
 if digest(data)!=sha:raise ValueError('saved_object_changed')
 return importer.strict_json(data)
def verify_cached_candidate(identity,attempt):
 candidates=attempt.get('candidates')
 if not isinstance(candidates,list) or not candidates or len(candidates)>MAX_SEARCH_RESULTS:raise ValueError('invalid_saved_result')
 query=query_for(identity);endpoint='https://api.github.com/search/repositories?'+urlencode({'q':query,'per_page':20})
 sr=checked_receipt(attempt.get('search_receipt_sha256'),identity,'github-search:'+digest(endpoint.encode()))
 if sr.get('endpoint')!=endpoint or sr.get('status')!='candidate_keys_only' or sr.get('response_sha256') is not None:raise ValueError('saved_receipt_identity_changed')
 meta=sr.get('candidate_metadata')
 if not isinstance(meta,dict) or meta.get('query')!=query or not isinstance(meta.get('response_sha256_not_retained'),str) or not re.fullmatch(r'[a-f0-9]{64}',meta['response_sha256_not_retained']):raise ValueError('saved_receipt_identity_changed')
 search=meta.get('candidates')
 if not isinstance(search,list) or len(search)!=len(candidates):raise ValueError('saved_receipt_identity_changed')
 bykey={}
 for entry in search:
  if not isinstance(entry,dict):raise ValueError('saved_receipt_identity_changed')
  key=entry.get('repository_key');fullname=entry.get('repository')
  if repo_key(fullname)!=key or type(entry.get('github_repository_id')) is not int or entry['github_repository_id']<=0 or key in bykey:raise ValueError('saved_receipt_identity_changed')
  bykey[key]=entry
 used=set()
 for candidate in candidates:
  key=candidate.get('repository_key')
  if key not in bykey or key in used:raise ValueError('saved_receipt_identity_changed')
  used.add(key)
  fullname=bykey[key]['repository'];endpoint='https://api.github.com/repos/'+fullname
  project=checked_receipt(candidate.get('project_receipt_sha256'),identity,key+'#project')
  if project.get('endpoint')!=endpoint or project.get('status')!=candidate.get('project_status'):raise ValueError('saved_receipt_identity_changed')
  if project['status']=='observed':
   obj=checked_object(project)
   if not isinstance(obj,dict) or obj.get('id')!=bykey[key]['github_repository_id'] or repo_key(obj.get('full_name'))!=key or str(obj.get('html_url','')).lower()!='https://github.com/'+fullname.lower():raise ValueError('saved_object_identity_changed')
   release_endpoint=endpoint+'/releases?'+urlencode({'per_page':20,'page':1})
   release=checked_receipt(candidate.get('release_receipt_sha256'),identity,key+'#releases-page-1')
   if release.get('endpoint')!=release_endpoint or release.get('status')!=candidate.get('release_status'):raise ValueError('saved_receipt_identity_changed')
   if release['status']=='observed' and not isinstance(checked_object(release),list):raise ValueError('saved_object_identity_changed')
  elif project.get('response_sha256') is not None:raise ValueError('saved_receipt_identity_changed')

def saved_result(identity,path):
 with identity_guard(identity) as gate:
  if not path.exists():return {'identity':identity,'attempts':[]}
  obj=importer.strict_json(read(path,1024*1024))
  if not isinstance(obj,dict) or obj.get('identity')!=identity or not isinstance(obj.get('attempts'),list) or len(obj['attempts'])>MAX_RECORD_ATTEMPTS:raise ValueError('invalid_saved_result')
  if any(not isinstance(x,dict) or x.get('status') not in ('started','candidate_only','deferred') for x in obj['attempts']):raise ValueError('invalid_saved_result')
  for attempt in obj['attempts']:
   if attempt['status']=='candidate_only':
    if not isinstance(attempt.get('candidates'),list) or len(attempt['candidates'])>MAX_SEARCH_RESULTS:raise ValueError('invalid_saved_result')
    for candidate in attempt['candidates']:
     if not isinstance(candidate,dict) or repo_key(str(candidate.get('repository_key','')).removeprefix('github:'))!=candidate.get('repository_key'):raise ValueError('invalid_saved_result')
     triage.check_repo(gate,identity['record_id'],candidate['repository_key'])
    verify_cached_candidate(identity,attempt)
  return obj
def work(queue,invoke=discover):
 valid_queue(queue);qhash=digest(read(QUEUE,8*1024*1024))
 counts={'total':len(queue['items']),'candidate_only':0,'deferred':0,'interrupted':0}
 circuit_path=STATE/'provider-circuit.json'
 circuit=importer.strict_json(read(circuit_path,4096)) if circuit_path.exists() else {'schema':'eog-github-search-circuit/v1','queue_sha256':qhash,'consecutive':0}
 if (not isinstance(circuit,dict) or circuit.get('schema')!='eog-github-search-circuit/v1' or
     circuit.get('queue_sha256')!=qhash or type(circuit.get('consecutive')) is not int or not 0<=circuit['consecutive']<=MAX_PROVIDER_ERRORS):raise ValueError('invalid_provider_circuit')
 if circuit['consecutive']>=MAX_PROVIDER_ERRORS:
  atomic(PROGRESS,{'state':'provider_circuit_open','counts':counts,'queue_sha256':qhash});return 'provider_circuit_open'
 for identity in queue['items']:
  if STOP.exists():atomic(PROGRESS,{'state':'stopped','counts':counts,'queue_sha256':qhash});return 'stopped'
  if digest(read(QUEUE,8*1024*1024))!=qhash:raise ValueError('queue_changed')
  path=safe(STATE/'results'/(identity['record_id'].replace(':','-')+'.json'))
  contention=0
  while True:
   if STOP.exists():atomic(PROGRESS,{'state':'stopped','counts':counts,'queue_sha256':qhash});return 'stopped'
   if circuit['consecutive']>=MAX_PROVIDER_ERRORS:
    atomic(PROGRESS,{'state':'provider_circuit_open','counts':counts,'queue_sha256':qhash});return 'provider_circuit_open'
   try:
    with contextlib.nullcontext():
     try:previous=saved_result(identity,path)
     except ValueError as exc:
      if str(exc) in ('rights_held','rights_identity_unverified','rights_or_identity_unverified','record_identity_changed'):counts['deferred']+=1;break
      raise
     attempts=previous['attempts']
     if attempts and attempts[-1].get('status')=='candidate_only':counts['candidate_only']+=1;break
     if attempts and attempts[-1].get('status')=='started':
      counts['interrupted']+=1
      atomic(PROGRESS,{'state':'interrupted_requires_reconciliation','counts':counts,'queue_sha256':qhash})
      return 'interrupted_requires_reconciliation'
     if len(attempts)>=MAX_RECORD_ATTEMPTS:
      counts['interrupted' if attempts[-1].get('status')=='started' else 'deferred']+=1;break
     claimed=False
     def before_http():
      nonlocal claimed
      if claimed:return
      with identity_guard(identity):
       if digest(read(QUEUE,8*1024*1024))!=qhash:raise ValueError('queue_changed')
       attempts.append({'status':'started'});atomic(path,previous);claimed=True
     def on_blocked(reason):
      if reason not in ('http_403','http_429') or digest(read(QUEUE,8*1024*1024))!=qhash:raise ValueError('invalid_circuit_signal')
      circuit['consecutive']=MAX_PROVIDER_ERRORS
      try:atomic(circuit_path,circuit)
      except (OSError,ValueError,RuntimeError,TypeError):raise CircuitPersistFailed() from None
     try:outcome=invoke(identity,before_http=before_http,on_blocked=on_blocked)
     except StopRequested:
      atomic(PROGRESS,{'state':'stopped','counts':counts,'queue_sha256':qhash});return 'stopped'
     except CircuitPersistFailed:
      counts['interrupted']+=1
      atomic(PROGRESS,{'state':'circuit_persist_failed_requires_reconciliation','counts':counts,'queue_sha256':qhash})
      return 'circuit_persist_failed_requires_reconciliation'
     except (PreflightContention,PhaseWaiting,TimeoutError):raise
     except (OSError,ValueError,TimeoutError,KeyError,TypeError):
      outcome={'status':'deferred','reason':'identity_rights_or_provider_unavailable'}
     if not isinstance(outcome,dict) or outcome.get('status') not in ('candidate_only','deferred'):raise ValueError('invalid_outcome')
     provider_errors=('http_403','http_429','http_500','http_502','http_503','http_504','rate_deferred','provider_unavailable')
     if not claimed:
      if outcome['status']!='deferred':raise ValueError('provider_result_without_claim')
      if outcome.get('reason') in provider_errors:
       circuit['consecutive']=MAX_PROVIDER_ERRORS if outcome.get('reason') in ('http_403','http_429') else circuit['consecutive']+1
       atomic(circuit_path,circuit)
      counts['deferred']+=1
      atomic(STATE/'deferrals'/(identity['record_id'].replace(':','-')+'.json'),{'record_id':identity['record_id'],'reason':outcome.get('reason','preflight_deferred'),'queue_sha256':qhash})
      if circuit['consecutive']>=MAX_PROVIDER_ERRORS:
       atomic(PROGRESS,{'state':'provider_circuit_open','counts':counts,'queue_sha256':qhash});return 'provider_circuit_open'
      break
     if outcome['status']=='deferred' and outcome.get('reason') in provider_errors:
      circuit['consecutive']=MAX_PROVIDER_ERRORS if outcome.get('reason') in ('http_403','http_429') else circuit['consecutive']+1
      atomic(circuit_path,circuit)
     elif outcome['status']=='candidate_only' or outcome.get('search_observed') is True:
      circuit['consecutive']=0;atomic(circuit_path,circuit)
     attempts[-1]=outcome
     try:
      with identity_guard(identity) as gate:
       if digest(read(QUEUE,8*1024*1024))!=qhash:raise ValueError('queue_changed')
       if outcome.get('status')=='candidate_only':
        kept=[]
        for candidate in outcome.get('candidates',[]):
         try:triage.check_repo(gate,identity['record_id'],candidate['repository_key'])
         except ValueError as exc:
          if str(exc)=='rights_held':continue
          raise
         kept.append(candidate)
        if len(kept)!=len(outcome.get('candidates',[])):
         outcome['search_receipt_sha256']=None
         outcome['search_receipt_status']='withheld_after_rights_change'
        outcome['candidates']=kept
        if not kept:
         outcome['status']='deferred';outcome['reason']='no_candidates_observed'
        else:
         try:verify_cached_candidate(identity,outcome)
         except (OSError,ValueError,TypeError,KeyError,RecursionError):
          outcome={'status':'deferred','reason':'source_receipt_unavailable'};attempts[-1]=outcome
       atomic(path,previous)
     except ValueError as exc:
      if str(exc) in ('rights_held','rights_identity_unverified','rights_or_identity_unverified','record_identity_changed'):counts['deferred']+=1;break
      raise
     if circuit['consecutive']>=MAX_PROVIDER_ERRORS:
      counts['deferred']+=1
      atomic(PROGRESS,{'state':'provider_circuit_open','counts':counts,'queue_sha256':qhash})
      return 'provider_circuit_open'
     if outcome['status']=='deferred' and outcome.get('reason') in ('provider_unavailable','rate_deferred','http_429','http_500','http_502','http_503','http_504') and len(attempts)<MAX_RECORD_ATTEMPTS:continue
     counts[outcome['status']]+=1;break
   except (PreflightContention,PhaseWaiting,TimeoutError):
    contention+=1
    if contention>=MAX_CONTENTION:
     counts['deferred']+=1
     atomic(STATE/'deferrals'/(identity['record_id'].replace(':','-')+'.json'),{'record_id':identity['record_id'],'reason':'phase_or_state_contention','queue_sha256':qhash})
     break
    atomic(PROGRESS,{'state':'waiting_for_phase','counts':dict(counts),'queue_sha256':qhash});time.sleep(2)
   except RuntimeError as exc:
    if str(exc)!='coordinator_already_running':raise
    contention+=1
    if contention>=MAX_CONTENTION:
     counts['deferred']+=1
     atomic(STATE/'deferrals'/(identity['record_id'].replace(':','-')+'.json'),{'record_id':identity['record_id'],'reason':'phase_or_state_contention','queue_sha256':qhash})
     break
    atomic(PROGRESS,{'state':'waiting_for_phase','counts':dict(counts),'queue_sha256':qhash});time.sleep(2)
  atomic(PROGRESS,{'state':'running','last_record_id':identity['record_id'],'counts':dict(counts),'queue_sha256':qhash})
 atomic(PROGRESS,{'state':'queue_exhausted','counts':counts,'queue_sha256':qhash,
                  'scope':'Unverified candidate observations only; no mod failure or completion.'})
 return 'queue_exhausted'
def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
 for name in ('prepare','work','resume','stop','status'):g.add_argument('--'+name,action='store_true')
 a=p.parse_args();safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
 if a.status:
  print(read(PROGRESS,65536).decode('utf8') if PROGRESS.exists() else '{"state":"not_started"}');return 0
 if a.stop:atomic(STOP,{'requested':True});print('stop_requested');return 0
 try:
  with nvidia_mcp.file_lock(safe(STATE/'worker.lock'),wait=0):
   try:
    if a.prepare:
     if QUEUE.exists():raise ValueError('queue_already_exists')
     queue=prepare_queue();atomic(QUEUE,queue);print(json.dumps({'state':'prepared','total':len(queue['items'])}));return 0
    if a.resume:STOP.unlink(missing_ok=True)
    print(work(importer.strict_json(read(QUEUE,8*1024*1024))));return 0
   except (OSError,ValueError,RuntimeError,TimeoutError,KeyError,TypeError) as exc:
    atomic(PROGRESS,{'state':'blocked','category':type(exc).__name__})
    print(json.dumps({'state':'blocked','category':type(exc).__name__}));return 2
 except (OSError,ValueError,RuntimeError,TimeoutError,KeyError,TypeError):
  print(json.dumps({'state':'already_running_or_unavailable'}));return 2
if __name__=='__main__':raise SystemExit(main())
