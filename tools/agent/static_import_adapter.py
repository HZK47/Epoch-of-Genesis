"""Adapt source-linked static candidates into the existing verified importer.

No import or JAR read occurs at module import. CLI defaults to preview; merge
requires an explicit expected research-overlay SHA-256. Each selected candidate
is independently re-audited by the existing importer before time is recorded.
"""
from __future__ import annotations
import argparse,contextlib,datetime,hashlib,json,os,re,sys,tempfile,threading,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights
import mod_index
import nemotron_import as importer
import static_evidence_lookup as lookup
import static_jar_batch as batch

RID=re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$');SHA=re.compile(r'^[0-9a-f]{64}$')
RESULTS=ROOT/'.cache/agent/static-jar-evidence-pass/results'
REPORTS=ROOT/'.cache/agent/static-jar-evidence-pass/reports';_ADAPTER_LOCK=threading.Lock();_REPLACE_CONTEXT=None

@contextlib.contextmanager
def preparation_stage(name):
 try:yield
 except Exception as exc:
  if not hasattr(exc,'eog_diagnostic_stage'):
   try:exc.eog_diagnostic_stage=name
   except Exception:pass
  raise

def source_binding(rid,candidate):
 with importer._guard_evidence_read(rid):
  return source_binding_no_guard(rid,candidate)

def evidence_item(candidate):
 return {'status':'audited_static_only','artifact_sha256':candidate['artifact_sha256'],'source_url':candidate['artifact_source_url'],
         'report':candidate['report_project_path'],'report_sha256':candidate['report_sha256']}

@contextlib.contextmanager
def adapted(ids):
 if not _ADAPTER_LOCK.acquire(blocking=False):raise RuntimeError('adapter_already_active')
 try:
  with _adapted(ids) as observed:yield observed
 finally:_ADAPTER_LOCK.release()

@contextlib.contextmanager
def _adapted(ids):
 global _REPLACE_CONTEXT
 if not isinstance(ids,list) or not 1<=len(ids)<=20 or len(set(ids))!=len(ids) or any(not isinstance(x,str) or not RID.fullmatch(x) for x in ids):raise ValueError('invalid_record_ids')
 with preparation_stage('prep_project_inputs'):
  subjects=mod_index.research_subjects();rows=mod_index.read_research(importer.RESEARCH,subjects);policy=artifact_rights.load_current_policy()
 selected={};bindings=[]
 for rid in sorted(ids):
  row=rows.get(rid)
  if not row or row.get('status')=='failed':raise ValueError('research_row_not_importable')
  with preparation_stage('prep_candidate_lookup'):
   candidates=lookup.lookup(rid)
   if not 1<=len(candidates)<=2:raise ValueError('candidate_count_out_of_bounds')
  selected[rid]=candidates
  with preparation_stage('prep_source_binding'):
   for candidate in candidates:bindings.append(source_binding(rid,candidate))
 original_results,original_audits,original_prepare=importer.RESULTS,importer.AUDITS,importer.prepare
 try:
  importer.AUDITS=REPORTS
  # A successful strict independent audit actually occurs before this time is
  # recorded; it is not the timestamp of the earlier static candidate scan.
  with preparation_stage('prep_independent_audit'):
   for rid,candidates in selected.items():
    for candidate in candidates:importer.extract(evidence_item(candidate),rows[rid],policy)
  observed=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='microseconds')
  batch.safe(ROOT/'.tmp')
  with tempfile.TemporaryDirectory(prefix='static-import-adapter-',dir=ROOT/'.tmp') as directory:
   importer.RESULTS=Path(directory)
   for rid,candidates in selected.items():
    with preparation_stage('prep_result_recheck'),importer._guard_evidence_read(rid):
     current=[source_binding_no_guard(rid,candidate) for candidate in candidates]
     expected=[x for x in bindings if x['record_id']==rid]
     if current!=expected:raise ValueError('static_result_changed')
     value={'record_id':rid,'observed_at':observed,'evidence':{'artifacts':[evidence_item(x) for x in candidates]}}
     (importer.RESULTS/(rid.replace(':','-')+'.json')).write_text(json.dumps(value,sort_keys=True,separators=(',',':')),encoding='utf8')
   replacement_context={'selected':selected,'bindings':bindings,'manifest':None}
   def checked_prepare(requested):
    if requested!=ids:raise ValueError('adapter_scope_changed')
    verify_bindings(bindings,selected)
    payload,manifest=original_prepare(requested)
    verify_bindings(bindings,selected)
    manifest={**manifest,'static_candidate_provenance':bindings,'observation_time_utc':observed,
              'observation_time_scope':'Time after successful preliminary independent audit, not the earlier static scan.'}
    replacement_context['manifest']=manifest
    return payload,manifest
   importer.prepare=checked_prepare
   _REPLACE_CONTEXT=replacement_context
   try:yield observed
   finally:_REPLACE_CONTEXT=None
 finally:
  importer.RESULTS=original_results;importer.AUDITS=original_audits;importer.prepare=original_prepare

def source_binding_no_guard(rid,candidate):
 """Caller holds the current per-record rights gate."""
 if not isinstance(candidate,dict):raise ValueError('invalid_candidate')
 sha=candidate.get('artifact_sha256');report_sha=candidate.get('report_sha256');receipt_sha=candidate.get('receipt_sha256')
 if any(not isinstance(x,str) or not SHA.fullmatch(x) for x in (sha,report_sha,receipt_sha)) or not batch.safe_url(candidate.get('artifact_source_url')):raise ValueError('invalid_candidate')
 path=RESULTS/(rid.replace(':','-')+'--'+sha+'.json');batch.safe(path);raw=batch.raw(path,4*1024*1024)
 value=batch.parse(raw);item=value.get('item') if isinstance(value,dict) else None;attempts=value.get('attempts') if isinstance(value,dict) else None
 if not batch.valid_item(item) or item['record_id']!=rid or item['sha256']!=sha or item['source_url']!=candidate['artifact_source_url'] or not isinstance(attempts,list) or not 1<=len(attempts)<=batch.MAX_ATTEMPTS or not isinstance(attempts[-1],dict):raise ValueError('source_result_identity_changed')
 final=attempts[-1]
 if final.get('status')!='audited_static_candidate' or final.get('report_sha256')!=candidate['report_sha256'] or final.get('receipt_sha256')!=candidate['receipt_sha256'] or final.get('report')!=candidate['report_project_path']:raise ValueError('source_result_evidence_changed')
 return {'record_id':rid,'artifact_sha256':sha,'result_path':path.relative_to(ROOT).as_posix(),'result_sha256':hashlib.sha256(raw).hexdigest(),'report_sha256':candidate['report_sha256'],'receipt_sha256':candidate['receipt_sha256']}

def verify_bindings(bindings,selected):
 for rid,candidates in selected.items():
  with importer._guard_evidence_read(rid):
   actual=[source_binding_no_guard(rid,candidate) for candidate in candidates]
  if actual!=[x for x in bindings if x['record_id']==rid]:raise ValueError('static_result_changed')

# Diagnostic labels and exception categories are fixed allowlists: never emit
# exception messages, tracebacks, paths, URLs, source data or API credentials.
_DIAG_STAGES=frozenset(('prep_project_inputs','prep_candidate_lookup','prep_source_binding','prep_independent_audit','prep_result_recheck','import_prepare_initial','research_lock','import_baseline_check','import_prepare_locked','import_prepare_compare','inspection_directory_check','merge_result_decode','inspection_batch_write','inspection_manifest_write','merge_unspecified','merge_baseline_read','merge_input_read','merge_overlay_reread','merge_temp_create','merge_temp_write','merge_replace','merge_retry_baseline_read','merge_temp_cleanup'))
_DIAG_ERRORS=(PermissionError,FileNotFoundError,TimeoutError,UnicodeError,OSError,ValueError,RuntimeError,TypeError,KeyError)

@contextlib.contextmanager
def diagnostic_stages():
 """Temporarily wrap importer stage contexts, only in this isolated CLI."""
 original=mod_index.permission_stage
 captured={}
 @contextlib.contextmanager
 def observe(name):
  try:
   with original(name):yield
  except Exception as exc:
   if name in _DIAG_STAGES:
    entry=captured.get(id(exc))
    if entry is None or entry[0] is not exc:
     entry=(exc,name);captured[id(exc)]=entry
    try:exc.eog_diagnostic_stage=entry[1]
    except Exception:pass
   raise
 mod_index.permission_stage=observe
 try:yield
 finally:mod_index.permission_stage=original

# On Windows, a rights reader can deny rename. Hold the shared rights gate
# only during a single baseline check + replace; release it between retries so
# readers that already hold a handle can acquire the gate and finish.
REPLACE_DELAYS=(.5,1,2,4,8,16,32)
_REPLACE_RECORD_IDS=None
def check_prepared_bindings(ids):
 """Recheck exact locked-prepare inputs while caller holds the rights gate."""
 context=_REPLACE_CONTEXT
 if not isinstance(context,dict) or not isinstance(context.get('manifest'),dict):raise ValueError('prepared_binding_missing')
 selected=context['selected'];bindings=context['bindings'];manifest=context['manifest']
 if sorted(selected)!=sorted(ids):raise ValueError('prepared_binding_identity_changed')
 lists={}
 for group in ('manifest','excluded','reserve'):
  path=batch.safe(ROOT/'docs/spec/csv'/mod_index.INPUTS[group]);lists[path.name]=hashlib.sha256(batch.raw(path,16*1024*1024)).hexdigest()
 if lists!=manifest.get('source_list_sha256'):raise ValueError('prepared_owner_lists_changed')
 policy=artifact_rights.load_current_policy();policy_data={'record_ids':sorted(policy['record_ids']),'sha256':sorted(policy['sha256']),'reason':policy['reason']}
 policy_hash=hashlib.sha256(json.dumps(policy_data,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()
 if policy_hash!=manifest.get('rights_policy_sha256'):raise ValueError('prepared_rights_policy_changed')
 for rid in ids:
  actual=[source_binding_no_guard(rid,candidate) for candidate in selected[rid]]
  if actual!=[entry for entry in bindings if entry['record_id']==rid]:raise ValueError('prepared_static_result_changed')
  for candidate in selected[rid]:
   sha=candidate['artifact_sha256'];jar_path='.cache/mod-research/artifacts/'+rid.replace(':','-')+'--'+sha+'.jar'
   item={'record_id':rid,'name':candidate['name'],'sha256':sha,'source_url':candidate['artifact_source_url'],'size_bytes':candidate['artifact_size_bytes'],'path':jar_path}
   if batch.evidence_binding(item)!=candidate['receipt_sha256']:raise ValueError('prepared_receipt_changed')
   report=batch.safe(ROOT/candidate['report_project_path'])
   if hashlib.sha256(batch.raw(report,batch.MAX_REPORT)).hexdigest()!=candidate['report_sha256']:raise ValueError('prepared_report_changed')
   jar=batch.safe(ROOT/jar_path)
   with jar.open('rb',buffering=0) as stream:
    before=os.fstat(stream.fileno());digest=hashlib.file_digest(stream,'sha256').hexdigest();after=os.fstat(stream.fileno())
    stamp=lambda st:(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)
    if before.st_size!=item['size_bytes'] or stamp(before)!=stamp(after) or stamp(after)!=stamp(jar.stat()) or digest!=sha:raise ValueError('prepared_artifact_changed')

def rights_snapshot_for_replace(ids):
 """Caller holds the publication gate; do not hold overlay handles at rename."""
 import nemotron_rights_prefilter as rights
 snapshot=rights.metadata(root=ROOT)
 if any(snapshot['statuses'].get(rid)!='allowed' for rid in ids):raise ValueError('rights_unavailable_before_replace')
 rights.check_unchanged(root=ROOT,snapshot=snapshot)
 check_prepared_bindings(ids)
 rights.check_unchanged(root=ROOT,snapshot=snapshot)
 keys=('binding','content_sha256','statuses','scopes','project_candidates','held_keys','unresolved_held_project','artifact_names_sha256','capture_names_sha256','capture_state_versions','receipt_files','capture_files')
 return hashlib.sha256(json.dumps({key:snapshot[key] for key in keys},sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest()
def gated_static_replace(temp,destination,baseline):
 if os.name!='nt':return _ORIGINAL_REPLACE(temp,destination,baseline)
 import nemotron_rights_state_gate as state
 if _REPLACE_RECORD_IDS is None:raise RuntimeError('replace_scope_missing')
 first_snapshot=None
 for attempt in range(len(REPLACE_DELAYS)+1):
  try:
   with state.hold(wait=1):
    current_snapshot=rights_snapshot_for_replace(_REPLACE_RECORD_IDS)
    if first_snapshot is None:first_snapshot=current_snapshot
    elif current_snapshot!=first_snapshot:raise ValueError('rights_inputs_changed_during_replace')
    with mod_index.permission_stage('merge_retry_baseline_read'):
     current=destination.read_bytes() if destination.exists() else b''
    if current!=baseline:raise ValueError('Research overlay changed during merge')
    with mod_index.permission_stage('merge_replace'):os.replace(temp,destination)
    return
  except TimeoutError:
   if attempt==len(REPLACE_DELAYS):raise
  except PermissionError as exc:
   if getattr(exc,'winerror',None) not in (5,32) or attempt==len(REPLACE_DELAYS):raise
  time.sleep(REPLACE_DELAYS[attempt])

_ORIGINAL_REPLACE=mod_index._replace_research_overlay
@contextlib.contextmanager
def static_replace_scope(ids):
 global _REPLACE_RECORD_IDS
 original=mod_index._replace_research_overlay
 if original is not _ORIGINAL_REPLACE or _REPLACE_RECORD_IDS is not None:raise RuntimeError('replace_scope_conflict')
 if not isinstance(ids,list) or not ids or any(not isinstance(r,str) or not RID.fullmatch(r) for r in ids):raise ValueError('invalid_record_ids')
 _REPLACE_RECORD_IDS=tuple(ids);mod_index._replace_research_overlay=gated_static_replace
 try:yield
 finally:mod_index._replace_research_overlay=original;_REPLACE_RECORD_IDS=None

def merge_diagnostic(exc):
 stage=getattr(exc,'eog_diagnostic_stage',None)
 if not isinstance(stage,str) or stage not in _DIAG_STAGES:stage='unknown'
 error=next((c.__name__ for c in _DIAG_ERRORS if isinstance(exc,c)),'OtherException')
 result={'stage':stage,'exception_class':error}
 detail=getattr(exc,'eog_diagnostic_detail',None)
 if stage=='import_prepare_compare' and isinstance(detail,str) and detail in ('locked_audit_unavailable','locked_evidence_io','locked_integrity_mismatch','locked_rights_held','locked_other_skips','payload_changed','manifest_changed'):result['detail']=detail
 for name in ('errno','winerror'):
  value=getattr(exc,name,None)
  if type(value) is int and 0<=value<=65535:result[name]=value
 return result

def preparation_diagnostic(exc):
 result=merge_diagnostic(exc)
 message=str(exc) if type(exc) in (ValueError,RuntimeError) or isinstance(exc,importer.AuditProcessFailure) else ''
 codes={'rights_inputs_busy':'rights_inputs_open_failed','rights_inputs_changed':'rights_inputs_changed',
        'result_not_rights_allowed':'rights_unavailable','candidate_count_out_of_bounds':'candidate_count_invalid',
        'research_row_not_importable':'research_row_unavailable',
        'independent audit timed out or exceeded output limit':'audit_timeout_or_limit',
        'independent audit failed or exceeded output limit':'audit_failed_or_limit'}
 if message in codes:result['detail']=codes[message]
 if isinstance(exc,importer.AuditProcessFailure) and result['stage']=='prep_independent_audit':
  cause=exc.audit_cause
  if cause in ('output_limit','output_read_error','output_reader_timeout','child_exit_nonzero','deadline_expired'):result['audit_cause']=cause
  code=exc.audit_returncode
  if cause=='child_exit_nonzero' and type(code) is int and -(2**31)<=code<2**32 and code!=0:result['audit_returncode']=code
 return result

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('record_ids',nargs='+');p.add_argument('--merge',action='store_true');p.add_argument('--expected-sha256')
 a=p.parse_args()
 if a.merge and (not isinstance(a.expected_sha256,str) or not SHA.fullmatch(a.expected_sha256)):p.error('--merge requires --expected-sha256')
 phase='preparing'
 try:
  with adapted(a.record_ids):
   if a.merge:
    phase='merging'
    prepublication_token=object();initial_token=object()
    with diagnostic_stages(),static_replace_scope(a.record_ids):result=importer.merge_verified(a.record_ids,expected_sha256=a.expected_sha256,prepublication_timeout_result=prepublication_token,initial_timeout_result=initial_token)
    if result is initial_token:
     print(json.dumps({'state':'deferred','reason':'initial_prepare_timeout_before_publication','retryable':True,'diagnostic':{'stage':'import_prepare_initial','exception_class':'TimeoutError'}}));return 2
    if result is prepublication_token:
     print(json.dumps({'state':'deferred','reason':'locked_prepare_timeout_before_publication','retryable':True,'diagnostic':{'stage':'import_prepare_locked','exception_class':'TimeoutError'}}));return 2
   else:
    payload,manifest=importer.prepare(a.record_ids)
    if len(payload)>128*1024:raise ValueError('preview_too_large')
    result={'mode':'preview','payload_sha256':hashlib.sha256(payload).hexdigest(),'payload_jsonl':payload.decode('ascii'),'manifest':manifest}
  print(json.dumps(result,ensure_ascii=True,sort_keys=True));return 0
 except TimeoutError as exc:
  if phase=='preparing':print(json.dumps({'state':'deferred','reason':'resource_busy_before_merge','retryable':True,'diagnostic':preparation_diagnostic(exc)}));return 2
  print(json.dumps({'state':'deferred','reason':'merge_outcome_unverified','retryable':False,'diagnostic':merge_diagnostic(exc)}));return 2
 except ValueError as exc:
  if phase=='preparing' and type(exc) is ValueError and str(exc) in ('rights_inputs_changed','rights_inputs_busy'):
   reason='resource_busy_before_merge' if str(exc)=='rights_inputs_changed' else 'resource_open_unavailable_before_merge'
   print(json.dumps({'state':'deferred','reason':reason,'retryable':True,'diagnostic':preparation_diagnostic(exc)}));return 2
  if phase=='merging' and str(exc) in ('Research overlay does not match expected baseline','Research overlay does not match expected baseline inside lock'):
   print(json.dumps({'state':'deferred','reason':'overlay_baseline_changed','retryable':True}));return 2
  reason='merge_outcome_unverified' if phase=='merging' else 'rights_or_evidence_unavailable'
  print(json.dumps({'state':'deferred','reason':reason,'retryable':False,'diagnostic':merge_diagnostic(exc) if phase=='merging' else preparation_diagnostic(exc)}));return 2
 except (OSError,RuntimeError,TypeError,KeyError) as exc:
  if phase=='preparing' and os.name=='nt' and isinstance(exc,PermissionError) and getattr(exc,'winerror',None) in (5,32,33):
   reason='resource_open_unavailable_before_merge' if exc.winerror==5 else 'resource_busy_before_merge'
   print(json.dumps({'state':'deferred','reason':reason,'retryable':True,'diagnostic':preparation_diagnostic(exc)}));return 2
  reason='merge_outcome_unverified' if phase=='merging' else 'rights_or_evidence_unavailable'
  print(json.dumps({'state':'deferred','reason':reason,'retryable':False,'diagnostic':merge_diagnostic(exc) if phase=='merging' else preparation_diagnostic(exc)}));return 2
 except Exception as exc:
  reason='merge_outcome_unverified' if phase=='merging' else 'rights_or_evidence_unavailable'
  print(json.dumps({'state':'deferred','reason':reason,'retryable':False,'diagnostic':merge_diagnostic(exc) if phase=='merging' else preparation_diagnostic(exc)}));return 2
if __name__=='__main__':raise SystemExit(main())