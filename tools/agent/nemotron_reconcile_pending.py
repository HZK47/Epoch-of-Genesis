"""Conservatively reconcile an unchanged-overlay coordinator transaction.

No research, index, coverage, candidate, batch, or provenance data is modified.
Run under run_bounded.py; inspect a failure rather than forcing reconciliation.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, sys, tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import mod_index
import nemotron_import_coordinator as coordinator

LIMIT=1024*1024
SHA=re.compile(r'^[0-9a-f]{64}$')
RESEARCH=ROOT/'docs/research/research-findings.jsonl'

def digest(data): return hashlib.sha256(data).hexdigest()
def read(path,limit=LIMIT):
    coordinator.require_project_path(path)
    if not path.is_file() or path.stat().st_size>limit: raise ValueError('missing_or_oversized_journal')
    with path.open('rb') as stream: raw=stream.read(limit+1)
    if len(raw)>limit: raise ValueError('missing_or_oversized_journal')
    return raw
def strict_json(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result: raise ValueError('duplicate_journal_key')
            result[key]=value
        return result
    return json.loads(raw.decode('utf-8'),object_pairs_hook=pairs)

def immutable(path,data):
    coordinator.require_project_path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    coordinator.require_project_path(path)
    if path.exists():
        if not path.is_file() or path.stat().st_size!=len(data) or read(path,len(data))!=data: raise ValueError('backup_conflict')
        return
    fd,name=tempfile.mkstemp(prefix='.reconcile-',suffix='.tmp',dir=path.parent); temp=Path(name)
    try:
        with os.fdopen(fd,'wb') as stream: stream.write(data); stream.flush(); os.fsync(stream.fileno())
        try: os.link(temp,path)
        except FileExistsError:
            if not path.is_file() or path.stat().st_size!=len(data) or read(path,len(data))!=data: raise ValueError('backup_conflict')
    finally: temp.unlink(missing_ok=True)

def reconcile():
    for path in (coordinator.COORD,coordinator.PROGRESS,coordinator.SCHEDULER_LOCK,RESEARCH): coordinator.require_project_path(path)
    with coordinator.coordinator_lock():
        if not coordinator.scheduler_active(): raise ValueError('scheduler_not_running')
        original=read(coordinator.PROGRESS); journal=strict_json(original)
        if not isinstance(journal,dict) or journal.get('pending_transaction') is not True: raise ValueError('no_pending_transaction')
        baseline=journal.get('baseline_sha256')
        if not isinstance(baseline,str) or not SHA.fullmatch(baseline): raise ValueError('invalid_pending_baseline')
        ids=journal.get('record_ids')
        if (not isinstance(ids,list) or not 1<=len(ids)<=coordinator.BATCH or
            any(not isinstance(x,str) or not coordinator.RID.fullmatch(x) for x in ids) or len(set(ids))!=len(ids)):
            raise ValueError('invalid_pending_ids')
        post=journal.get('post_merge_sha256')
        if post is not None and post!=baseline: raise ValueError('recorded_post_merge_differs')
        if coordinator.overlay_sha()!=baseline: raise ValueError('overlay_differs_from_baseline')
        # Both commands run in bounded children and perform --check only.
        coordinator.check_index()
        if coordinator.overlay_sha()!=baseline: raise ValueError('overlay_changed_during_checks')
        if not coordinator.scheduler_active(): raise ValueError('scheduler_stopped_during_checks')
        backup_dir=coordinator.COORD/'reconciliations'; backup_sha=digest(original)
        backup=backup_dir/('pending-journal-'+backup_sha+'.json'); immutable(backup,original)
        stamp=coordinator.utc()
        receipt={'schema':'eog-pending-reconciliation/v1','checked_at':stamp,
                 'baseline_sha256':baseline,'journal_sha256':backup_sha,
                 'journal_backup':backup.relative_to(ROOT).as_posix(),'record_ids':ids,
                 'checks':['scheduler_lock_held','overlay_equals_baseline','derived_index_check','coverage_check'],
                 'limitation':'Equal current bytes do not prove the overlay was never changed and reverted.'}
        receipt_raw=(json.dumps(receipt,sort_keys=True,ensure_ascii=True,separators=(',',':'))+'\n').encode('ascii')
        receipt_sha=digest(receipt_raw); receipt_path=backup_dir/('reconciliation-'+receipt_sha+'.json')
        immutable(receipt_path,receipt_raw)
        # Block other cooperative research writers during the final checks and checkpoint write.
        # The bounded --check children already exited, avoiding recursive lock acquisition.
        with mod_index.research_write_lock(RESEARCH,timeout=30):
            if not coordinator.scheduler_active(): raise ValueError('scheduler_stopped_before_commit')
            if coordinator.overlay_sha()!=baseline: raise ValueError('overlay_changed_before_commit')
            if read(coordinator.PROGRESS)!=original: raise ValueError('journal_changed_before_commit')
            coordinator.require_project_path(coordinator.PROGRESS)
            updated=dict(journal,state='reconciled_baseline_unchanged',pending_transaction=False,updated_at=stamp,
                         reconciliation={'journal_sha256':backup_sha,'journal_backup':backup.relative_to(ROOT).as_posix(),
                                         'receipt_sha256':receipt_sha,'receipt':receipt_path.relative_to(ROOT).as_posix()})
            coordinator.atomic(coordinator.PROGRESS,updated)
        return {'status':'reconciled_baseline_unchanged','journal_sha256':backup_sha,'receipt_sha256':receipt_sha}

def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    try: print(json.dumps(reconcile(),sort_keys=True)); return 0
    except (OSError,ValueError,TypeError,KeyError,RuntimeError,TimeoutError) as exc:
        reason=str(exc) if isinstance(exc,(ValueError,RuntimeError)) and re.fullmatch('[a-z0-9_]{1,80}',str(exc)) else 'reconciliation_error'
        print(json.dumps({'status':'deferred','reason':reason})); return 1
if __name__=='__main__': raise SystemExit(main())
