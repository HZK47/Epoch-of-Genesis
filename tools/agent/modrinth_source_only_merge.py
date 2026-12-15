"""Safely merge finitely queued, freshly revalidated Modrinth source candidates.

This process makes no network/model calls. It waits for exclusive producer and
JAR-coordinator locks, journals before each merge, and leaves pending work for
manual reconciliation if a merge or derived check fails. It is not auto-started.
"""
from __future__ import annotations
import argparse, contextlib, hashlib, io, json, os, re, sys, tempfile, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import mod_index
import modrinth_candidate_queue as watcher
import modrinth_capture_queue as producer
import modrinth_source_candidates as builder
import nemotron_import as importer
import nemotron_import_coordinator as jar_coord
import nvidia_mcp

STATE=ROOT/'.cache/agent/modrinth-source-only-merge'
PROGRESS=STATE/'progress.json'
LEDGER=STATE/'processed.json'
STOP=STATE/'stop.requested'
INSPECTIONS=ROOT/'docs/research/inspections'
MAX_STATE=16*1024*1024
SHA=re.compile(r'^[0-9a-f]{64}$')
BATCH=10
QUARANTINE={'rights_held':'rights_held','rights_identity_unverified':'identity_changed','candidate_project_ambiguous':'identity_changed','candidate_payload_stale':'stale_candidate','candidate_context_changed':'stale_candidate','capture_identity_changed':'identity_changed','record_identity_changed':'identity_changed','project_identity_mismatch':'identity_changed','version_identity_mismatch':'identity_changed','version_game_mismatch':'identity_changed','version_loader_mismatch':'identity_changed','receipt_identity_mismatch':'identity_changed','candidate_manifest_mismatch':'integrity_mismatch','candidate_hash_mismatch':'integrity_mismatch','invalid_candidate_manifest':'integrity_mismatch','invalid_receipt':'integrity_mismatch','capture_hash_mismatch':'integrity_mismatch','watcher_result_changed':'integrity_mismatch','malformed_source':'integrity_mismatch','invalid_capture':'integrity_mismatch','invalid_dependency':'integrity_mismatch','invalid_dependencies':'integrity_mismatch','too_many_scope_labels':'integrity_mismatch','failed_requires_separate_review':'status_review_required','candidate_status_invalid':'status_review_required'}

def digest(data): return hashlib.sha256(data).hexdigest()
def safe(path): jar_coord.require_project_path(path); return path
def read(path,limit=MAX_STATE): return builder.read(safe(path),limit)
def parse(raw): return builder.capture.parse(raw)
def atomic(path,value): jar_coord.atomic(safe(path),value)
def stopped(): return STOP.exists()

def existing_pending(path):
    if not path.exists(): return False
    obj=parse(read(path,1024*1024))
    if not isinstance(obj,dict): raise ValueError('invalid_checkpoint')
    if type(obj.get('pending_transaction')) is not bool: raise ValueError('invalid_checkpoint')
    return obj.get('pending_transaction') is True

def valid_result(result,item):
    # The watcher validates the builder's record_id and stores it in the
    # enclosing item, not in its compact per-attempt output.
    if not isinstance(result,dict) or result.get('record_id',item['record_id'])!=item['record_id']: return False
    return watcher.valid_output(dict(result,record_id=item['record_id']),item)

def guarded_work_outcome(record):
    # The producer owns the crash-safe budget schema. Never fall back to old
    # attempts when the guarded journal is missing, unfinished, or invalid.
    try:
        state=watcher.work_state(record)
    except (ValueError,TypeError,KeyError,AttributeError):
        return None
    if state not in ('candidate_only','deferred'): return None
    work=record['guarded_work'];last=work['builds'][-1]
    if last.get('status')!='done': return None
    return last['outcome']

def check_result_binding(entry):
    expected=entry.get('result_sha256')
    if not isinstance(expected,str) or not SHA.fullmatch(expected): raise ValueError('watcher_result_changed')
    item=entry['item']
    with builder.guarded_candidate(item['record_id'],item['project_id']):
        raw=read(safe(watcher.result_path(item)),65536)
    if digest(raw)!=expected: raise ValueError('watcher_result_changed')
    saved=parse(raw)
    if not isinstance(saved,dict) or not isinstance(saved.get('item'),dict): raise ValueError('watcher_result_changed')
    if any(saved['item'].get(k)!=v for k,v in entry['item'].items()): raise ValueError('watcher_result_changed')
    outcome=guarded_work_outcome(saved)
    if not isinstance(outcome,dict) or outcome.get('status')!='candidate_only': raise ValueError('watcher_result_changed')
    if any(outcome.get(k)!=v for k,v in entry['result'].items()): raise ValueError('watcher_result_changed')

def validate_candidate(item,result):
    """Rebuild from retained bytes and require exact saved candidate equality."""
    if not valid_result(result,item): raise ValueError('invalid_candidate_result')
    path=safe(ROOT/result['candidate']); manifest_path=safe(ROOT/result['manifest'])
    with builder.guarded_candidate(item['record_id'],item['project_id']):
        payload=read(path,builder.MAX_OUTPUT); manifest_raw=read(manifest_path,65536)
    if digest(payload)!=result['candidate_sha256'] or digest(manifest_raw)!=result['manifest_sha256']:
        raise ValueError('candidate_hash_mismatch')
    manifest=parse(manifest_raw)
    if not isinstance(manifest,dict): raise ValueError('invalid_candidate_manifest')
    expected={'schema':'eog-modrinth-source-candidate/v1','record_id':item['record_id'],
              'project_id':item['project_id'],'version_id':item['version_id'],
              'candidate_sha256':result['candidate_sha256'],
              'research_baseline_sha256':result['research_baseline_sha256']}
    if any(manifest.get(k)!=v for k,v in expected.items()): raise ValueError('candidate_manifest_mismatch')
    identity=builder.capture.identity(item['record_id'],item['project_id'])
    if (manifest.get('rights_policy_sha256')!=identity['policy'] or
        manifest.get('source_list_sha256')!=builder.source_list_hashes()): raise ValueError('candidate_context_changed')
    version_source=manifest.get('version_source')
    if version_source not in (None,'version_index'): raise ValueError('candidate_manifest_mismatch')
    if version_source=='version_index':
        rebuilt,baseline=builder.build(item['record_id'],item['project_id'],item['version_id'],version_source='version_index')
    else:
        rebuilt,baseline=builder.build(item['record_id'],item['project_id'],item['version_id'])
    if rebuilt!=payload: raise ValueError('candidate_payload_stale')
    if not SHA.fullmatch(baseline): raise ValueError('invalid_baseline')
    row,current_baseline,_=builder.current_row(item['record_id']); proposed=parse(payload)
    if current_baseline!=baseline or not isinstance(proposed,dict): raise ValueError('candidate_context_changed')
    if row['status']=='failed': raise ValueError('failed_requires_separate_review')
    expected_status='in_progress' if row['status']=='pending' else row['status']
    if (proposed.get('status')!=expected_status or not isinstance(proposed.get('attempts'),list) or
        not proposed['attempts'] or not isinstance(proposed.get('findings'),list) or not proposed['findings']):
        raise ValueError('candidate_status_invalid')
    return payload,baseline,manifest

@contextlib.contextmanager
def guarded_merge_inputs(entries,batch,batch_sha):
    """Pin rights inputs and batch during the merge; caller holds research lock.

    Windows-only: the overlay itself is excluded from the Windows handles so
    its atomic replacement can proceed under the cooperative research lock.
    Writers that ignore that lock remain outside this protection.
    """
    import nemotron_terminal_receipt as terminal
    import nemotron_rights_prefilter as rights
    import nemotron_rights_state_gate as state
    if os.name!='nt': raise ValueError('merge_guard_unavailable')
    with state.hold(wait=30):
        guard=rights._WindowsGuard()
        try:
            docs=ROOT/'docs/research'; run=ROOT/'.cache/agent/nemotron-research'
            for path in (docs/'artifact-rights-hold.json',docs/'artifact-catalog.jsonl',docs/'artifact-acquisition-backlog.jsonl',run/'enrich-queue.json'):
                terminal.safe(ROOT,path);guard.add(path);terminal.safe(ROOT,path)
            first=rights.metadata(ROOT)
            state_dir=Path(first['files']['capture_state_directory'])
            for path in sorted(set(first['receipt_files'])|set(first['capture_files'])):
                if Path(path).parent==state_dir: continue
                terminal.safe(ROOT,Path(path));guard.add(Path(path));terminal.safe(ROOT,Path(path))
            snap=rights.metadata(ROOT)
            for key in ('binding','content_sha256','receipt_files','capture_files','artifact_names_sha256','capture_state_versions'):
                if first[key]!=snap[key]: raise ValueError('rights_inputs_changed')
            snap['_guard']=guard
            if existing_pending(jar_coord.PROGRESS):
                raise ValueError('jar_transaction_requires_review')
            for entry in entries:
                item=entry['item'];rid=item['record_id'];key='modrinth:'+item['project_id'].lower()
                if snap['statuses'].get(rid)=='held' or key in snap['held_keys']:raise ValueError('rights_held')
                if snap['statuses'].get(rid)!='allowed':raise ValueError('rights_identity_unverified')
                if set(snap['project_candidates'].get(rid,[]))!={key}:raise ValueError('candidate_project_ambiguous')
            rights.check_unchanged(ROOT,snap)
            safe(batch);guard.add(batch);safe(batch)
            if digest(read(batch,builder.MAX_OUTPUT*BATCH))!=batch_sha:raise ValueError('batch_changed_before_merge')
            yield
        finally:guard.close()

def run_worker(request):
    entries=request['entries']; mode=request['mode']
    if not isinstance(entries,list) or not 1<=len(entries)<=BATCH or any(not isinstance(e,dict) or set(e)!={'item','result','result_sha256'} for e in entries): raise ValueError('invalid_worker_batch')
    items=[e['item'] for e in entries]
    producer.validate_queue({'schema':'eog-modrinth-source-queue/v1','items':items})
    if any(item.get('deferred_reason') is not None for item in items): raise ValueError('ineligible_candidate')
    hashes={e['item']['record_id']:e['result']['candidate_sha256'] for e in entries}
    def revalidate():
        pairs=[]
        for e in entries:
            check_result_binding(e)
            pairs.append(validate_candidate(e['item'],e['result']))
        baselines={p[1] for p in pairs}
        if len(baselines)!=1: raise ValueError('batch_baselines_differ')
        return pairs,baselines.pop()
    if mode=='verify':
        verified={}; quarantined={}; baselines=set()
        for e in entries:
            rid=e['item']['record_id']
            try:
                check_result_binding(e)
                _,baseline,_=validate_candidate(e['item'],e['result'])
                baselines.add(baseline);verified[rid]=e['result']['candidate_sha256']
            except (OSError,ValueError,TypeError,KeyError) as exc:
                if isinstance(exc,builder.capture.artifact_rights.RightsHoldError): category='rights_held'; reason='rights_held'
                elif isinstance(exc,(json.JSONDecodeError,UnicodeError)): category='integrity_mismatch'; reason='malformed_source'
                else:
                    reason=str(exc) if isinstance(exc,ValueError) else ''
                    category=QUARANTINE.get(reason)
                if category is None: raise
                quarantined[rid]={'status':'quarantined','category':category,'reason_code':reason,'result_sha256':e['result_sha256'],
                                  'candidate_sha256':e['result']['candidate_sha256']}
        if len(baselines)>1: raise ValueError('batch_baselines_differ')
        return {'status':'verified_batch','baseline_sha256':next(iter(baselines),None),
                'candidate_hashes':verified,'quarantined':quarantined}
    if mode!='merge': raise ValueError('invalid_worker_mode')
    expected=request.get('baseline')
    if not isinstance(expected,str) or not SHA.fullmatch(expected): raise ValueError('invalid_baseline')
    queue_sha=request.get('queue_sha256')
    if not isinstance(queue_sha,str) or not SHA.fullmatch(queue_sha): raise ValueError('invalid_queue_binding')
    def require_pending():
        pending=parse(read(PROGRESS,1024*1024))
        if (not isinstance(pending,dict) or pending.get('pending_transaction') is not True or
            pending.get('source_phase_sha256')!=source_phase_binding() or
            pending.get('state')!='merging' or pending.get('queue_sha256')!=queue_sha or
            pending.get('record_ids')!=[item['record_id'] for item in items] or pending.get('baseline_sha256')!=expected or
            pending.get('candidate_hashes')!=hashes):
            raise ValueError('pending_journal_mismatch')
    require_pending()
    with mod_index.research_write_lock(builder.RESEARCH,timeout=30):
        if not producers_completed(): raise ValueError('producer_completion_changed')
        pairs,baseline=revalidate()
        if baseline!=expected: raise ValueError('baseline_changed_before_merge')
        require_pending()
        # Batch/sidecar are immutable and are created only after the parent has
        # checkpointed pending. Existing differing contents are never replaced.
        safe(INSPECTIONS)
        payload=b''.join(pair[0] for pair in pairs)
        batch_sha=digest(payload);stem='verified-source-'+batch_sha
        batch=INSPECTIONS/(stem+'.jsonl')
        provenance={'schema':'eog-verified-source-batch/v1','batch_sha256':batch_sha,
          'records':[{'record_id':e['item']['record_id'],'project_id':e['item']['project_id'],
            'version_id':e['item']['version_id'],'candidate_sha256':e['result']['candidate_sha256'],
            'candidate':e['result']['candidate'],'manifest':e['result']['manifest'],
            'manifest_sha256':e['result']['manifest_sha256'],'source_list_sha256':pair[2]['source_list_sha256'],
            'rights_policy_sha256':pair[2]['rights_policy_sha256']} for e,pair in zip(entries,pairs)],
          'merge_baseline_sha256':baseline,'source_phase_sha256':source_phase_binding(),
          'scope':'Literal provider declarations only; no JAR research completion, model, selected release, runtime or compatibility claim.'}
        raw=(json.dumps(provenance,sort_keys=True,ensure_ascii=True,separators=(',',':'))+'\n').encode('ascii')
        sidecar=INSPECTIONS/(stem+'--provenance-'+digest(raw)+'.json')
        safe(batch); safe(sidecar); importer.write_immutable(batch,payload); importer.write_immutable(sidecar,raw)
        # Revalidate immediately before writing while the cooperative lock is held.
        latest,again=revalidate()
        if b''.join(pair[0] for pair in latest)!=payload or again!=expected: raise ValueError('candidate_changed_before_merge')
        if not producers_completed(): raise ValueError('producer_completion_changed')
        require_pending()
        output=io.StringIO()
        with guarded_merge_inputs(entries,batch,batch_sha):
            with contextlib.redirect_stdout(output): code=mod_index._merge_research_locked(batch,expected)
        if code: raise ValueError('merge_failed')
        report=json.loads(output.getvalue())
        post=digest(builder.read(builder.RESEARCH,builder.MAX_RESEARCH))
        return {'status':'merged_batch','baseline_sha256':expected,'post_merge_sha256':post,
                'changed':report.get('changed'),'candidate_hashes':hashes,'batch_sha256':batch_sha}

def call_worker(mode,entries,baseline=None,queue_sha=None):
    request={'mode':mode,'entries':entries,'baseline':baseline,'queue_sha256':queue_sha}
    # Bounded project-local request file avoids Windows command-line limits;
    # only metadata, never response bodies or credentials, is stored here.
    raw=json.dumps(request,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii')
    if len(raw)>128*1024: raise ValueError('worker_request_too_large')
    safe(STATE);STATE.mkdir(parents=True,exist_ok=True);safe(STATE)
    fd,name=tempfile.mkstemp(prefix='.worker-request-',suffix='.json',dir=STATE);path=Path(name)
    try:
        with os.fdopen(fd,'wb') as output: output.write(raw);output.flush();os.fsync(output.fileno())
        return jar_coord.operation('source_'+mode,jar_coord.bounded,
          [sys.executable,str(Path(__file__).resolve()),'--worker-file',str(path),digest(raw)],1800,True)
    finally: path.unlink(missing_ok=True)

class SourceScanStopped(Exception):
    pass

def read_watcher_batches(items):
    """Yield protected results in groups of at most four, never held bytes."""
    import nemotron_rights_prefilter as rights
    import nemotron_rights_state_gate as state
    for offset in range(0,len(items),4):
        if stopped():raise SourceScanStopped()
        group=items[offset:offset+4]; output=[]
        eligible=[item for item in group if item['deferred_reason'] is None and safe(watcher.result_path(item)).exists()]
        if eligible:
            with state.hold(wait=30),rights.guarded_metadata(ROOT) as snapshot:
                rights.check_unchanged(ROOT,snapshot)
                for item in eligible:
                    rid=item['record_id'];key='modrinth:'+item['project_id'].lower()
                    if snapshot['statuses'].get(rid)!='allowed' or key in snapshot['held_keys'] or set(snapshot['project_candidates'].get(rid,[]))!={key}:continue
                    output.append((rid,read(safe(watcher.result_path(item)),65536)))
                rights.check_unchanged(ROOT,snapshot)
        by_id=dict(output)
        for item in group:yield item,by_id.get(item['record_id'])

def frozen_candidates():
    queue=producer.read_json(safe(watcher.CAPTURE_STATE/'queue.json'),MAX_STATE)
    producer.validate_queue(queue)
    binding=producer.read_json(safe(watcher.STATE/'binding.json'),65536)
    if watcher.queue_binding(queue)!=binding: raise ValueError('producer_queue_changed')
    progress=producer.read_json(safe(watcher.STATE/'progress.json'),65536)
    if progress.get('status')!='capture_exited_final_scan_complete': raise ValueError('watcher_not_finished')
    candidates=[]; prequarantined={};deferred=0
    for item,raw in read_watcher_batches(queue['items']):
        if raw is None: deferred+=1; continue
        try: record=parse(raw)
        except (ValueError,UnicodeError):
            prequarantined[item['record_id']]={'status':'quarantined','category':'integrity_mismatch','reason_code':'watcher_result_changed',
                                               'result_sha256':digest(raw),'candidate_sha256':None};continue
        if not isinstance(record,dict) or record.get('item')!=item:
            prequarantined[item['record_id']]={'status':'quarantined','category':'integrity_mismatch','reason_code':'watcher_result_changed',
                                               'result_sha256':digest(raw),'candidate_sha256':None};continue
        result=guarded_work_outcome(record)
        if result is None: deferred+=1; continue
        if result.get('status')=='deferred':
            reason=result.get('reason'); category=QUARANTINE.get(reason) if isinstance(reason,str) else None
            prequarantined[item['record_id']]={'status':'quarantined','category':category or 'upstream_deferred',
               'reason_code':reason if category else 'upstream_deferred','result_sha256':digest(raw),'candidate_sha256':None};continue
        if not valid_result(result,item):
            prequarantined[item['record_id']]={'status':'quarantined','category':'integrity_mismatch','reason_code':'invalid_candidate_result',
                                               'result_sha256':digest(raw),'candidate_sha256':None};continue
        candidate_item={k:item.get(k) for k in ('record_id','name','research_list','source_link','project_id','version_id','scope','deferred_reason')}
        candidate_result={k:result[k] for k in ('status','candidate','candidate_sha256','manifest','manifest_sha256','research_baseline_sha256')}
        candidates.append({'item':candidate_item,'result':candidate_result,'result_sha256':digest(raw)})
    frozen={'binding':binding,'candidates':candidates,'prequarantined':prequarantined,'deferred_count':deferred}
    return frozen,digest(json.dumps(frozen,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii'))

def watcher_finished():
    path=safe(watcher.STATE/'progress.json')
    if not path.exists(): return False
    obj=producer.read_json(path,65536)
    if not isinstance(obj,dict): raise ValueError('invalid_watcher_progress')
    state=obj.get('status')
    if state=='capture_exited_final_scan_complete': return True
    if state in ('waiting_for_capture','running','stopped'): return False
    raise ValueError('invalid_watcher_progress')

def capture_completed():
    """The final watcher scan must postdate a successfully exhausted capture run."""
    captured=safe(watcher.CAPTURE_STATE/'progress.json');watched=safe(watcher.STATE/'progress.json')
    if not captured.exists() or not watched.exists(): return False
    capture_progress=producer.read_json(captured,65536);watch_progress=producer.read_json(watched,65536)
    if not isinstance(capture_progress,dict) or not isinstance(watch_progress,dict): raise ValueError('invalid_producer_progress')
    queue=safe(watcher.CAPTURE_STATE/'queue.json')
    if not queue.is_file(): return False
    return (capture_progress.get('status')=='queue_exhausted' and
            watch_progress.get('status')=='capture_exited_final_scan_complete' and
            captured.stat().st_mtime_ns>=queue.stat().st_mtime_ns and
            watched.stat().st_mtime_ns>captured.stat().st_mtime_ns)

def source_phase_binding():
    """Bind the exact completed source and candidate metadata, never a JAR receipt."""
    if not capture_completed(): return None
    source=safe(watcher.CAPTURE_STATE);candidate=safe(watcher.STATE)
    source_raw=read(source/'progress.json',65536)
    watcher_raw=read(candidate/'progress.json',65536)
    queue_raw=read(source/'queue.json',MAX_STATE)
    binding_raw=read(candidate/'binding.json',65536)
    queue=parse(queue_raw);binding=parse(binding_raw)
    producer.validate_queue(queue)
    if watcher.queue_binding(queue)!=binding: raise ValueError('producer_queue_changed')
    envelope={'schema':'eog-source-only-phase-binding/v1',
      'source_progress_sha256':digest(source_raw),'candidate_progress_sha256':digest(watcher_raw),
      'source_queue_sha256':digest(queue_raw),'candidate_binding_sha256':digest(binding_raw)}
    return digest(json.dumps(envelope,sort_keys=True,separators=(',',':')).encode('ascii'))

def producers_completed():
    return source_phase_binding() is not None and not existing_pending(jar_coord.PROGRESS)

def process(frozen,queue_sha,source_sha):
    if existing_pending(PROGRESS): raise ValueError('pending_transaction_requires_review')
    if existing_pending(jar_coord.PROGRESS): raise ValueError('jar_transaction_requires_review')
    if not isinstance(source_sha,str) or not SHA.fullmatch(source_sha) or source_phase_binding()!=source_sha: raise ValueError('invalid_source_phase_binding')
    if not producers_completed(): raise ValueError('producer_completion_changed')
    ledger=parse(read(LEDGER)) if LEDGER.exists() else {'queue_sha256':queue_sha,'completed':{},'quarantined':{}}
    if not isinstance(ledger,dict) or ledger.get('queue_sha256')!=queue_sha or not isinstance(ledger.get('completed'),dict) or not isinstance(ledger.get('quarantined'),dict):
        raise ValueError('source_queue_changed')
    for rid,entry in frozen.get('prequarantined',{}).items():
        previous=ledger['quarantined'].get(rid)
        if previous is not None and previous!=entry: raise ValueError('quarantined_candidate_changed')
        if rid in ledger['completed']: raise ValueError('completed_candidate_changed')
        ledger['quarantined'][rid]=entry
    if frozen.get('prequarantined'): atomic(LEDGER,ledger)
    jar_coord.check_index()
    remaining=[]
    for entry in frozen['candidates']:
        rid=entry['item']['record_id'];candidate_sha=entry['result']['candidate_sha256']
        if rid in ledger['completed']:
            if ledger['completed'][rid]!=candidate_sha: raise ValueError('completed_candidate_changed')
        elif rid in ledger['quarantined']:
            previous=ledger['quarantined'][rid]
            if not isinstance(previous,dict) or previous.get('candidate_sha256')!=candidate_sha or previous.get('result_sha256')!=entry['result_sha256']:
                raise ValueError('quarantined_candidate_changed')
        else: remaining.append(entry)
    for offset in range(0,len(remaining),BATCH):
        if source_phase_binding()!=source_sha: raise ValueError('invalid_source_phase_binding')
        if stopped(): atomic(PROGRESS,{'state':'stopped','pending_transaction':False,'queue_sha256':queue_sha}); return 'stopped'
        entries=remaining[offset:offset+BATCH]
        for attempt in range(3):
            try: verified=call_worker('verify',entries);break
            except jar_coord.OperationError:
                atomic(PROGRESS,{'state':'verification_retry','pending_transaction':False,'queue_sha256':queue_sha,
                                 'consecutive_systemic_errors':attempt+1,'updated_at':jar_coord.utc()})
                if attempt==2: raise
                if stopped(): atomic(PROGRESS,{'state':'stopped','pending_transaction':False,'queue_sha256':queue_sha});return 'stopped'
                time.sleep(1)
        quarantined=verified.get('quarantined');hashes=verified.get('candidate_hashes')
        all_entries={e['item']['record_id']:e for e in entries}
        if (verified.get('status')!='verified_batch' or not isinstance(quarantined,dict) or not isinstance(hashes,dict) or
            set(quarantined).intersection(hashes) or set(quarantined).union(hashes)!=set(all_entries)):
            raise ValueError('verification_failed')
        for rid,entry in quarantined.items():
            original=all_entries[rid]
            if (not isinstance(entry,dict) or entry.get('status')!='quarantined' or entry.get('category') not in set(QUARANTINE.values()) or
                QUARANTINE.get(entry.get('reason_code'))!=entry.get('category') or
                entry.get('result_sha256')!=original['result_sha256'] or
                entry.get('candidate_sha256')!=original['result']['candidate_sha256']): raise ValueError('verification_failed')
        if quarantined:
            ledger['quarantined'].update(quarantined);atomic(LEDGER,ledger)
        entries=[e for e in entries if e['item']['record_id'] in hashes]
        if any(hashes[e['item']['record_id']]!=e['result']['candidate_sha256'] for e in entries): raise ValueError('verification_failed')
        if not entries: continue
        ids=[e['item']['record_id'] for e in entries]
        baseline=verified.get('baseline_sha256')
        if (not isinstance(baseline,str) or not SHA.fullmatch(baseline) or jar_coord.overlay_sha()!=baseline):
            raise ValueError('verification_failed')
        pending={'state':'merging','pending_transaction':True,'queue_sha256':queue_sha,'record_ids':ids,
                 'baseline_sha256':baseline,'candidate_hashes':hashes,
                 'source_phase_sha256':source_sha,'updated_at':jar_coord.utc()}
        if source_phase_binding()!=source_sha or not producers_completed(): raise ValueError('producer_completion_changed')
        atomic(PROGRESS,pending)
        merged=call_worker('merge',entries,baseline,queue_sha)
        post=merged.get('post_merge_sha256')
        if (merged.get('status')!='merged_batch' or merged.get('baseline_sha256')!=baseline or
            merged.get('candidate_hashes')!=hashes or not isinstance(post,str) or not SHA.fullmatch(post)):
            raise ValueError('merge_result_invalid')
        if jar_coord.overlay_sha()!=post: raise ValueError('overlay_changed_after_merge')
        pending.update(state='refreshing',post_merge_sha256=post,updated_at=jar_coord.utc());atomic(PROGRESS,pending)
        jar_coord.refresh_index(post)
        if source_phase_binding()!=source_sha: raise ValueError('invalid_source_phase_binding')
        ledger['completed'].update(hashes);atomic(LEDGER,ledger)
        atomic(PROGRESS,{'state':'working','pending_transaction':False,'queue_sha256':queue_sha,
                         'completed':len(ledger['completed']),'updated_at':jar_coord.utc()})
    if source_phase_binding()!=source_sha: raise ValueError('invalid_source_phase_binding')
    jar_coord.check_index()
    if source_phase_binding()!=source_sha: raise ValueError('invalid_source_phase_binding')
    atomic(PROGRESS,{'state':'finished','scope':'source_candidates_only_jar_research_not_assessed','pending_transaction':False,'queue_sha256':queue_sha,'source_phase_sha256':source_sha,
                     'completed':len(ledger['completed']),'quarantined':len(ledger['quarantined']),
                     'deferred':frozen['deferred_count'],'updated_at':jar_coord.utc()})
    return 'finished'

def run(resume=False):
    for p in (STATE,PROGRESS,LEDGER,STOP,watcher.STATE,watcher.CAPTURE_STATE,jar_coord.COORD,jar_coord.PROGRESS): safe(p)
    STATE.mkdir(parents=True,exist_ok=True)
    with nvidia_mcp.file_lock(safe(STATE/'worker.lock'),wait=0):
        try:
            if existing_pending(PROGRESS): raise ValueError('pending_transaction_requires_review')
            if resume: STOP.unlink(missing_ok=True)
            atomic(PROGRESS,{'state':'waiting_for_producers','pending_transaction':False,'updated_at':jar_coord.utc()})
            while True:
                if stopped(): atomic(PROGRESS,{'state':'stopped','pending_transaction':False}); return 'stopped'
                stack=contextlib.ExitStack()
                try:
                    try:
                        stack.enter_context(nvidia_mcp.file_lock(safe(watcher.CAPTURE_STATE/'supervisor.lock'),wait=0))
                        stack.enter_context(nvidia_mcp.file_lock(safe(watcher.STATE/'worker.lock'),wait=0))
                        # Release the lock while the watcher has not completed,
                        # so it can start or resume without manual follow-up.
                        if not watcher_finished(): stack.close();time.sleep(2);continue
                        stack.enter_context(nvidia_mcp.file_lock(safe(watcher.CAPTURE_STATE/'worker.lock'),wait=0))
                        if not capture_completed(): stack.close();time.sleep(2);continue
                        stack.enter_context(jar_coord.coordinator_lock())
                        if jar_coord.scheduler_active(): stack.close();time.sleep(2);continue
                        # Owning the scheduler's actual lock prevents a new
                        # scheduler process starting during the source session.
                        stack.enter_context(nvidia_mcp.file_lock(safe(jar_coord.SCHEDULER_LOCK),wait=0))
                        # Shared NVIDIA phase lock excludes both NVIDIA work
                        # and the serial README phase. A crashed NVIDIA parent
                        # may leave children after releasing its own lock.
                        global_lock=ROOT/'.cache/agent/nvidia-source-bound/jobs/global-scheduler.lock'
                        safe(global_lock);global_lock.parent.mkdir(parents=True,exist_ok=True);safe(global_lock)
                        stack.enter_context(nvidia_mcp.file_lock(global_lock,wait=0))
                        try: import github_readme_phase as readme_phase
                        except ImportError: raise ValueError('nvidia_orphan_proof_unavailable') from None
                        if readme_phase.nvidia_orphan_exists(): stack.close();time.sleep(2);continue
                        if existing_pending(jar_coord.PROGRESS): raise ValueError('jar_transaction_requires_review')
                        source_sha=source_phase_binding()
                        if not source_sha: stack.close();time.sleep(2);continue
                    except TimeoutError:
                        stack.close();time.sleep(2);continue
                    except RuntimeError as exc:
                        stack.close()
                        if str(exc)=='coordinator_already_running': time.sleep(2);continue
                        raise
                    frozen,queue_sha=frozen_candidates()
                    return process(frozen,queue_sha,source_sha)
                finally: stack.close()
        except SourceScanStopped:
            atomic(PROGRESS,{'state':'stopped','pending_transaction':False,'updated_at':jar_coord.utc()});return 'stopped'
        except (OSError,ValueError,TypeError,KeyError,RuntimeError,TimeoutError) as exc:
            try: checkpoint_error(exc)
            except (OSError,ValueError,TypeError): pass
            raise

def checkpoint_error(exc):
    old=parse(read(PROGRESS,1024*1024)) if PROGRESS.exists() else {}
    if not isinstance(old,dict): return
    # Preserve the full pending transaction, but never raw exception text.
    old.update(state='error',pending_transaction=bool(old.get('pending_transaction')),
               error_category=type(exc).__name__,updated_at=jar_coord.utc())
    if isinstance(exc,jar_coord.OperationError) and exc.operation in ('source_verify','source_merge','index_rebuild','index_check','coverage_refresh','coverage_check','overlay_fingerprint'):
        old['operation']=exc.operation
    else: old.pop('operation',None)
    atomic(PROGRESS,old)

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    for flag in ('work','resume','status','stop'):g.add_argument('--'+flag,action='store_true')
    a=p.parse_args();safe(STATE);STATE.mkdir(parents=True,exist_ok=True)
    if a.status:
        print(json.dumps(parse(read(PROGRESS,1024*1024)) if PROGRESS.exists() else {'state':'not_started'}));return 0
    if a.stop: atomic(STOP,{'requested_at':jar_coord.utc()});print('Stop requested.');return 0
    try: print(run(resume=a.resume));return 0
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,TimeoutError) as exc:
        print(json.dumps({'status':'stopped_on_error','category':type(exc).__name__}));return 1

if __name__=='__main__':
    if len(sys.argv)==4 and sys.argv[1]=='--worker-file':
        try:
            path=Path(sys.argv[2]);safe(path)
            if not path.resolve().is_relative_to(STATE.resolve()) or not path.name.startswith('.worker-request-') or path.suffix!='.json' or not SHA.fullmatch(sys.argv[3]): raise ValueError('invalid_worker_request')
            raw=read(path,128*1024)
            if digest(raw)!=sys.argv[3]: raise ValueError('invalid_worker_request')
            print(json.dumps(run_worker(parse(raw)),sort_keys=True))
        except Exception as exc:
            print(json.dumps({'status':'error','error_code':'worker_error','category':type(exc).__name__}));raise SystemExit(1)
    else: raise SystemExit(main())
