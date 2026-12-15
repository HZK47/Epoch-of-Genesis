"""Adapt source-linked static candidates into the existing verified importer.

No import or JAR read occurs at module import. CLI defaults to preview; merge
requires an explicit expected research-overlay SHA-256. Each selected candidate
is independently re-audited by the existing importer before time is recorded.
"""
from __future__ import annotations
import argparse,contextlib,datetime,hashlib,json,re,sys,tempfile,threading
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights
import mod_index
import nemotron_import as importer
import static_evidence_lookup as lookup
import static_jar_batch as batch

RID=re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$');SHA=re.compile(r'^[0-9a-f]{64}$')
RESULTS=ROOT/'.cache/agent/static-jar-evidence-pass/results'
REPORTS=ROOT/'.cache/agent/static-jar-evidence-pass/reports';_ADAPTER_LOCK=threading.Lock()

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
 if not isinstance(ids,list) or not 1<=len(ids)<=20 or len(set(ids))!=len(ids) or any(not isinstance(x,str) or not RID.fullmatch(x) for x in ids):raise ValueError('invalid_record_ids')
 subjects=mod_index.research_subjects();rows=mod_index.read_research(importer.RESEARCH,subjects);policy=artifact_rights.load_current_policy()
 selected={};bindings=[]
 for rid in sorted(ids):
  row=rows.get(rid)
  if not row or row.get('status')=='failed':raise ValueError('research_row_not_importable')
  candidates=lookup.lookup(rid)
  if not 1<=len(candidates)<=2:raise ValueError('candidate_count_out_of_bounds')
  selected[rid]=candidates
  for candidate in candidates:bindings.append(source_binding(rid,candidate))
 original_results,original_audits,original_prepare=importer.RESULTS,importer.AUDITS,importer.prepare
 try:
  importer.AUDITS=REPORTS
  # A successful strict independent audit actually occurs before this time is
  # recorded; it is not the timestamp of the earlier static candidate scan.
  for rid,candidates in selected.items():
   for candidate in candidates:importer.extract(evidence_item(candidate),rows[rid],policy)
  observed=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='microseconds')
  batch.safe(ROOT/'.tmp')
  with tempfile.TemporaryDirectory(prefix='static-import-adapter-',dir=ROOT/'.tmp') as directory:
   importer.RESULTS=Path(directory)
   for rid,candidates in selected.items():
    with importer._guard_evidence_read(rid):
     current=[source_binding_no_guard(rid,candidate) for candidate in candidates]
     expected=[x for x in bindings if x['record_id']==rid]
     if current!=expected:raise ValueError('static_result_changed')
     value={'record_id':rid,'observed_at':observed,'evidence':{'artifacts':[evidence_item(x) for x in candidates]}}
     (importer.RESULTS/(rid.replace(':','-')+'.json')).write_text(json.dumps(value,sort_keys=True,separators=(',',':')),encoding='utf8')
   def checked_prepare(requested):
    if requested!=ids:raise ValueError('adapter_scope_changed')
    verify_bindings(bindings,selected)
    payload,manifest=original_prepare(requested)
    verify_bindings(bindings,selected)
    manifest={**manifest,'static_candidate_provenance':bindings,'observation_time_utc':observed,
              'observation_time_scope':'Time after successful preliminary independent audit, not the earlier static scan.'}
    return payload,manifest
   importer.prepare=checked_prepare
   yield observed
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
_DIAG_STAGES=frozenset(('import_prepare_initial','research_lock','import_baseline_check','import_prepare_locked','import_prepare_compare','inspection_directory_check','merge_result_decode','inspection_batch_write','inspection_manifest_write','merge_unspecified','merge_baseline_read','merge_input_read','merge_overlay_reread','merge_temp_create','merge_temp_write','merge_replace','merge_retry_baseline_read','merge_temp_cleanup'))
_DIAG_ERRORS=(PermissionError,FileNotFoundError,TimeoutError,UnicodeError,OSError,ValueError,RuntimeError,TypeError,KeyError)

@contextlib.contextmanager
def diagnostic_stages():
 """Temporarily wrap importer stage contexts, only in this isolated CLI."""
 original=mod_index.permission_stage
 @contextlib.contextmanager
 def observe(name):
  try:
   with original(name):yield
  except Exception as exc:
   if name in _DIAG_STAGES and not hasattr(exc,'eog_diagnostic_stage'):
    try:exc.eog_diagnostic_stage=name
    except Exception:pass
   raise
 mod_index.permission_stage=observe
 try:yield
 finally:mod_index.permission_stage=original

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

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('record_ids',nargs='+');p.add_argument('--merge',action='store_true');p.add_argument('--expected-sha256')
 a=p.parse_args()
 if a.merge and (not isinstance(a.expected_sha256,str) or not SHA.fullmatch(a.expected_sha256)):p.error('--merge requires --expected-sha256')
 phase='preparing'
 try:
  with adapted(a.record_ids):
   if a.merge:
    phase='merging'
    with diagnostic_stages():result=importer.merge_verified(a.record_ids,expected_sha256=a.expected_sha256)
   else:
    payload,manifest=importer.prepare(a.record_ids)
    if len(payload)>128*1024:raise ValueError('preview_too_large')
    result={'mode':'preview','payload_sha256':hashlib.sha256(payload).hexdigest(),'payload_jsonl':payload.decode('ascii'),'manifest':manifest}
  print(json.dumps(result,ensure_ascii=True,sort_keys=True));return 0
 except TimeoutError as exc:
  if phase=='preparing':print(json.dumps({'state':'deferred','reason':'resource_busy_before_merge','retryable':True}));return 2
  print(json.dumps({'state':'deferred','reason':'merge_outcome_unverified','retryable':False,'diagnostic':merge_diagnostic(exc)}));return 2
 except ValueError as exc:
  if phase=='merging' and str(exc) in ('Research overlay does not match expected baseline','Research overlay does not match expected baseline inside lock'):
   print(json.dumps({'state':'deferred','reason':'overlay_baseline_changed','retryable':True}));return 2
  reason='merge_outcome_unverified' if phase=='merging' else 'rights_or_evidence_unavailable'
  print(json.dumps({'state':'deferred','reason':reason,'retryable':False,**({'diagnostic':merge_diagnostic(exc)} if phase=='merging' else {})}));return 2
 except (OSError,RuntimeError,TypeError,KeyError) as exc:
  reason='merge_outcome_unverified' if phase=='merging' else 'rights_or_evidence_unavailable'
  print(json.dumps({'state':'deferred','reason':reason,'retryable':False,**({'diagnostic':merge_diagnostic(exc)} if phase=='merging' else {})}));return 2
 except Exception as exc:
  reason='merge_outcome_unverified' if phase=='merging' else 'rights_or_evidence_unavailable'
  print(json.dumps({'state':'deferred','reason':reason,'retryable':False,**({'diagnostic':merge_diagnostic(exc)} if phase=='merging' else {})}));return 2
if __name__=='__main__':raise SystemExit(main())