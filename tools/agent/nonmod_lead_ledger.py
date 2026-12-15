"""Offline, metadata-only ledger over an existing GitHub discovery queue.

No live research, README response bodies, JARs, model calls, canonical merges,
or failure classification. Receipt-only leads do not count as source reads.
"""
from __future__ import annotations
import argparse,contextlib,hashlib,json,os,re,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import github_readme_triage as triage,github_readme_capture as capture
import nemotron_rights_prefilter as rights,nemotron_rights_state_gate as state
import modrinth_capture_queue as common,nemotron_import as importer,nvidia_mcp
from nemotron_import_coordinator import require_project_path

STATE=ROOT/'.cache/agent/nonmod-lead-ledger';QUEUE=STATE/'queue.json';STOP=STATE/'stop.requested';PROGRESS=STATE/'progress.json'
RID=re.compile(r'^(manifest|reserve|excluded):[0-9]{6}$');SHA=re.compile(r'^[a-f0-9]{64}$');MAX_RECEIPTS=8
def sha(raw):return hashlib.sha256(raw).hexdigest()
def canonical(obj):return json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode('ascii')
def safe(path):require_project_path(path);return path
def raw(path,limit):return triage.raw(safe(path),limit)
def parse(data):return capture.storage.parse(data)
def atomic(path,obj):common.atomic(safe(path),obj)
def identity(item):
 return {k:item.get(k) for k in ('record_id','name','research_list','original_source_link')}
def validate_identity(obj):
 return (isinstance(obj,dict) and isinstance(obj.get('record_id'),str) and RID.fullmatch(obj['record_id']) and
         isinstance(obj.get('name'),str) and 0<len(obj['name'])<=512 and isinstance(obj.get('research_list'),str) and
         isinstance(obj.get('original_source_link'),str) and len(obj['original_source_link'])<=2048)

def prepare(source_queue,source_hash):
 if not isinstance(source_hash,str) or not SHA.fullmatch(source_hash):raise ValueError('invalid_source_queue_hash')
 seen=set();items=[]
 for job in source_queue['items']:
  item=job.get('discovery_item');ident=identity(item) if isinstance(item,dict) else None
  if not validate_identity(ident) or job.get('record_id')!=ident['record_id'] or ident['record_id'] in seen:raise ValueError('ambiguous_queue_identity')
  seen.add(ident['record_id']);items.append({'identity':ident,'identity_sha256':sha(canonical(ident))})
 return {'schema':'eog-nonmod-lead-queue/v1','source_queue_sha256':source_hash,'items':items,
         'scope':'Existing discovery queue membership only; no mod selection or source identity established.'}

def merge_receipt(ledger,lead):
 """Idempotently retain metadata-only proof, never count retries as leads."""
 if not isinstance(lead,dict) or set(lead)!={'lead_id','receipt_sha256','response_sha256','identity_scope','source_origin'}:raise ValueError('invalid_lead')
 lid=lead['lead_id'];receipt=lead['receipt_sha256'];response=lead['response_sha256']
 if (not isinstance(lid,str) or not re.fullmatch(r'github:[a-z0-9_.-]+/[a-z0-9_.-]+#readme',lid) or not SHA.fullmatch(str(receipt)) or not SHA.fullmatch(str(response)) or
     not isinstance(lead['identity_scope'],str) or len(lead['identity_scope'])>128 or lead['source_origin'] not in ('original_explicit_github_project','provider_profile_for_catalog_candidate','unconfirmed_related_finding_link')):raise ValueError('invalid_lead')
 entries=ledger.setdefault('leads',{});entry=entries.get(lid)
 if entry is None:
  entry={'lead_id':lid,'identity_scope':lead['identity_scope'],'source_origin':lead['source_origin'],'receipts':[],'state':'receipt_recorded_unverified'};entries[lid]=entry
 if entry['identity_scope']!=lead['identity_scope'] or entry['source_origin']!=lead['source_origin']:raise ValueError('ambiguous_lead_scope')
 observation={'receipt_sha256':receipt,'response_sha256':response,'outcome':'retained_receipt_unreplayed'}
 if observation not in entry['receipts']:
  if len(entry['receipts'])>=MAX_RECEIPTS:raise ValueError('receipt_history_limit')
  entry['receipts'].append(observation)
 ledger['distinct_leads']=len(entries)
 ledger['distinct_verified_source_reads']=0
 ledger['status']='unresolved'
 return ledger

def record_outcome(rid,qhash,status):
 # Opaque status metadata can be saved even when held evidence cannot be read.
 if not RID.fullmatch(rid) or not SHA.fullmatch(qhash) or status not in ('deferred_rights','deferred_source','receipt_lead_recorded'):raise ValueError('invalid_outcome')
 value={'schema':'eog-nonmod-lead-outcome/v1','record_id':rid,'queue_sha256':qhash,'status':status}
 data=canonical(value)+b'\n';path=safe(STATE/'outcomes'/(rid.replace(':','-')+'--'+sha(data)+'.json'))
 importer.write_immutable(path,data)

def readme_capture_complete(queue,source_hash):
 """Call while the README capture worker lock is held."""
 progress=safe(triage.SOURCE/'progress.json');queue_path=safe(triage.SOURCE/'queue.json')
 if not progress.is_file() or not queue_path.is_file():return False
 data=parse(raw(progress,65536))
 if not isinstance(data,dict) or data.get('status') not in ('running','stopped','circuit_breaker','queue_exhausted'):raise ValueError('invalid_readme_capture_progress')
 if data['status']!='queue_exhausted':return False
 if progress.stat().st_mtime_ns<queue_path.stat().st_mtime_ns:raise ValueError('readme_capture_checkpoint_stale')
 current,current_hash=triage.queue_snapshot()
 if current_hash!=source_hash or current!=queue:raise ValueError('source_queue_changed')
 counts=data.get('counts')
 if not isinstance(counts,dict) or type(counts.get('total')) is not int or counts['total']!=len(queue['items']):raise ValueError('invalid_readme_capture_progress')
 return True

def linked_receipt(job,source_queue,source_hash,gate):
 """Read and validate receipt metadata only. Caller holds all guards."""
 rid=job['record_id'];item,source,key=triage.index_source(job)
 triage.check_repo(gate,rid,key);rights.check_unchanged(ROOT,gate,rid)
 if not capture.discovery.revalidate_item(item):raise ValueError('identity_or_rights_changed')
 current,current_hash=triage.queue_snapshot()
 if current_hash!=source_hash or current!=source_queue:raise ValueError('source_queue_changed')
 if sha(raw(capture.QUEUE,8*1024*1024))!=source_queue['discovery_queue_sha256']:raise ValueError('discovery_queue_changed')
 discovery_raw=raw(capture.RESULTS/(rid.replace(':','-')+'.json'),2*1024*1024)
 if sha(discovery_raw)!=job.get('discovery_result_sha256'):raise ValueError('discovery_result_changed')
 actual,actual_source=capture.entry(rid)
 if actual!=item or actual_source!=source:raise ValueError('discovery_identity_changed')
 result=parse(raw(triage.SOURCE/'results'/(rid.replace(':','-')+'.json'),65536))
 if not isinstance(result,dict) or result.get('job')!=job or not isinstance(result.get('attempts'),list) or not 0<len(result['attempts'])<=2:raise ValueError('capture_result_unavailable')
 attempt=result['attempts'][-1]
 if not isinstance(attempt,dict) or attempt.get('status')!='captured_unverified_source' or attempt.get('record_id')!=rid or attempt.get('identity_scope')!=source.get('identity_scope'):raise ValueError('capture_result_unavailable')
 receipt_sha=attempt.get('receipt_sha256');response_sha=attempt.get('response_sha256')
 if not isinstance(receipt_sha,str) or not SHA.fullmatch(receipt_sha) or not isinstance(response_sha,str) or not SHA.fullmatch(response_sha):raise ValueError('invalid_receipt_digest')
 rel='.cache/mod-research/source-captures/github-readme/receipts/'+receipt_sha[:2]+'/'+receipt_sha+'.json'
 if attempt.get('receipt')!=rel:raise ValueError('receipt_path_mismatch')
 body=raw(triage.RECEIPTS/receipt_sha[:2]/(receipt_sha+'.json'),16384)
 if sha(body)!=receipt_sha:raise ValueError('receipt_hash_mismatch')
 receipt=parse(body)
 expected={'schema':'eog-github-readme-capture/v1','record_id':rid,'name':item.get('name'),
   'original_source_link':item.get('original_source_link'),'source_origin':source.get('origin'),'identity_scope':source.get('identity_scope'),
   'repository':source['owner']+'/'+source['repo'],'source_url':'https://api.github.com/repos/'+source['owner']+'/'+source['repo']+'/readme',
   'response_sha256':response_sha,'discovery_item_sha256':sha(canonical(item))}
 if not isinstance(receipt,dict) or any(receipt.get(k)!=v for k,v in expected.items()):raise ValueError('receipt_identity_mismatch')
 rights.check_unchanged(ROOT,gate,rid)
 return {'lead_id':key+'#readme','receipt_sha256':receipt_sha,'response_sha256':response_sha,
         'identity_scope':source.get('identity_scope'),'source_origin':source.get('origin')}

def work(queue):
 if not isinstance(queue,dict) or queue.get('schema')!='eog-nonmod-lead-queue/v1' or not isinstance(queue.get('items'),list):raise ValueError('invalid_queue')
 qhash=sha(raw(QUEUE,8*1024*1024));counts={'total':len(queue['items']),'with_receipt_lead':0,'deferred':0}
 for record in queue['items']:
  if STOP.exists():atomic(PROGRESS,{'status':'stopped','counts':counts,'queue_sha256':qhash});return 'stopped'
  ident=record.get('identity') if isinstance(record,dict) else None
  if not validate_identity(ident) or record.get('identity_sha256')!=sha(canonical(ident)):raise ValueError('queue_identity_invalid')
  rid=ident['record_id']
  while True:
   if STOP.exists():atomic(PROGRESS,{'status':'stopped','counts':counts,'queue_sha256':qhash});return 'stopped'
   try:
    # Share the existing phase lock order and exclude orphan NVIDIA children.
    import github_readme_phase as phase
    with phase.phase_locks():
     if not phase.source_complete():raise TimeoutError()
     if phase.nvidia_orphan_exists():raise TimeoutError()
     with triage.evidence_guard(),state.hold(wait=30),rights.guarded_metadata(ROOT) as gate:
      status=gate['statuses'].get(rid)
      if status!='allowed':record_outcome(rid,qhash,'deferred_rights');counts['deferred']+=1;break
      rights.check_unchanged(ROOT,gate,rid)
      source_queue,source_hash=triage.queue_snapshot()
      if source_hash!=queue.get('source_queue_sha256') or sha(raw(QUEUE,8*1024*1024))!=qhash:raise ValueError('queue_changed')
      if not readme_capture_complete(source_queue,source_hash):raise TimeoutError()
      jobs=[j for j in source_queue['items'] if j.get('record_id')==rid]
      if len(jobs)!=1 or identity(jobs[0]['discovery_item'])!=ident:raise ValueError('record_identity_changed')
      job=jobs[0];path=safe(STATE/'records'/(rid.replace(':','-')+'.json'))
      if job.get('deferred_reason'):record_outcome(rid,qhash,'deferred_source');counts['deferred']+=1;break
      try:
       lead=linked_receipt(job,source_queue,source_hash,gate)
       old=parse(raw(path,128*1024)) if path.exists() else {'schema':'eog-nonmod-lead-ledger/v1','identity':ident,'leads':{}}
       if not isinstance(old,dict) or old.get('identity')!=ident or old.get('schema')!='eog-nonmod-lead-ledger/v1':raise ValueError('ledger_identity_changed')
       ledger=merge_receipt(old,lead);rights.check_unchanged(ROOT,gate,rid);atomic(path,ledger);record_outcome(rid,qhash,'receipt_lead_recorded');counts['with_receipt_lead']+=1
      except (OSError,ValueError,TypeError,KeyError):record_outcome(rid,qhash,'deferred_source');counts['deferred']+=1
     break
   except TimeoutError:
    atomic(PROGRESS,{'status':'waiting_for_phase','counts':dict(counts),'queue_sha256':qhash});time.sleep(1)
   except RuntimeError as exc:
    if str(exc)!='coordinator_already_running':raise
    atomic(PROGRESS,{'status':'waiting_for_phase','counts':dict(counts),'queue_sha256':qhash});time.sleep(1)
  atomic(PROGRESS,{'status':'running','last_record_id':rid,'counts':dict(counts),'queue_sha256':qhash})
 atomic(PROGRESS,{'status':'queue_exhausted','counts':counts,'queue_sha256':qhash,
                  'scope':'Receipt leads remain unverified; no research failures or completion asserted.'});return 'queue_exhausted'

def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
 for flag in ('prepare','work','resume','status','stop'):g.add_argument('--'+flag,action='store_true')
 a=p.parse_args();safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
 if a.status:print(json.dumps(parse(raw(PROGRESS,65536)) if PROGRESS.exists() else {'status':'not_started'}));return 0
 if a.stop:atomic(STOP,{'requested':True});print('stop_requested');return 0
 try:
  with nvidia_mcp.file_lock(safe(STATE/'worker.lock'),wait=0):
   try:
    if a.prepare:
     if QUEUE.exists():raise ValueError('queue_already_exists')
     source,source_hash=triage.queue_snapshot();queue=prepare(source,source_hash);atomic(QUEUE,queue);print(json.dumps({'status':'prepared','total':len(queue['items'])}));return 0
    if a.resume:STOP.unlink(missing_ok=True)
    print(work(parse(raw(QUEUE,8*1024*1024))));return 0
   except (OSError,ValueError,RuntimeError,TimeoutError,KeyError,TypeError) as exc:
    atomic(PROGRESS,{'status':'blocked','error_category':type(exc).__name__})
    print(json.dumps({'status':'blocked','category':type(exc).__name__}));return 2
 except (OSError,ValueError,RuntimeError,TimeoutError,KeyError,TypeError) as exc:
  print(json.dumps({'status':'deferred','category':type(exc).__name__}));return 2
if __name__=='__main__':raise SystemExit(main())
