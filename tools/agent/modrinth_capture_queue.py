"""Finite, single-worker source capture of untrusted saved Modrinth candidates.

No model calls, JAR downloads, selection decisions, or research-index writes.
The capture subprocess independently validates source identity and provider labels.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys, tempfile, threading, time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import nemotron_scheduler as scheduler
import nvidia_mcp
import artifact_rights
import run_bounded
from nemotron_import_coordinator import require_project_path

STATE = ROOT / '.cache/agent/modrinth-source-queue'
RESULTS = ROOT / '.cache/agent/nemotron-research/results'
RESEARCH = ROOT / 'docs/research/research-findings.jsonl'
CAPTURE = ROOT / 'tools/agent/modrinth_source_capture.py'
ID = re.compile(r'^[A-Za-z0-9]{8}$')
RID = re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$')
MAX_SAVED = 4 * 1024 * 1024
MAX_OUTPUT = 65536
TIMEOUT = 240
RETRYABLE = {'provider_unavailable', 'provider_rate_limited', 'worker_timeout', 'rights_inputs_changed', 'provider_http_500', 'provider_http_502', 'provider_http_503', 'provider_http_504', 'capture_error'}
CIRCUIT = RETRYABLE | {'provider_blocked'}


def assert_static_audit_clear():
    """Called with this producer's worker lock held; fail closed on unknown lease."""
    import nvidia_source_bound_scheduler as guard
    if (getattr(guard, 'STATIC_AUDIT_LEASE_CHECK', None) != 'eog-static-audit-child/v1'
            or not callable(getattr(guard, 'static_audit_orphan_exists', None))):
        raise ValueError('static_orphan_guard_missing')
    if guard.static_audit_orphan_exists(): raise ValueError('static_audit_child_live_or_unknown')


def utc(): return datetime.now(timezone.utc).isoformat(timespec='seconds')


def safe(path):
    require_project_path(path)
    if path.is_symlink(): raise ValueError('unsafe_path')
    return path


def atomic(path, value):
    safe(path); path.parent.mkdir(parents=True, exist_ok=True); safe(path)
    fd, name = tempfile.mkstemp(prefix='.queue-', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf8', newline='\n') as stream:
            json.dump(value, stream, sort_keys=True, ensure_ascii=True, separators=(',', ':'))
            stream.write('\n'); stream.flush(); os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name): os.unlink(name)


def read_json(path, limit):
    safe(path)
    if not path.is_file() or path.stat().st_size > limit: raise ValueError('missing_or_oversize')
    def pairs(items):
        d = {}
        for k, v in items:
            if k in d: raise ValueError('duplicate_key')
            d[k] = v
        return d
    return json.loads(path.read_text(encoding='utf8'), object_pairs_hook=pairs)


def candidate(row, saved):
    rid = row.get('record_id', '')
    item = {'record_id': rid, 'name': row.get('name'), 'research_list': row.get('research_list'),
            'source_link': row.get('source_link', ''), 'project_id': None, 'version_id': None,
            'scope': 'untrusted_saved_ids_candidate_only_not_mod_selection', 'deferred_reason': None}
    if not RID.fullmatch(rid): raise ValueError('invalid_record_id')
    if not scheduler.SLUG.fullmatch(item['source_link'] or ''):
        item['deferred_reason'] = 'not_explicit_modrinth_source'; return item
    if not isinstance(saved, dict) or saved.get('record_id') != rid:
        item['deferred_reason'] = 'missing_or_mismatched_saved_metadata'; return item
    source = saved.get('source')
    if not isinstance(source, dict): item['deferred_reason'] = 'missing_provider_metadata'; return item
    project, versions = source.get('project'), source.get('versions')
    if not isinstance(project, dict) or project.get('status') != 'ok' or not isinstance(project.get('evidence'), dict):
        item['deferred_reason'] = 'missing_project_metadata'; return item
    pid = project['evidence'].get('id')
    if not isinstance(pid, str) or not ID.fullmatch(pid):
        item['deferred_reason'] = 'invalid_candidate_project_id'; return item
    if not isinstance(versions, dict) or versions.get('status') != 'ok' or not isinstance(versions.get('evidence'), list):
        item['deferred_reason'] = 'missing_version_metadata'; return item
    eligible = []
    for v in versions['evidence']:
        if not isinstance(v, dict): continue
        vid = v.get('id')
        if (isinstance(vid, str) and ID.fullmatch(vid) and isinstance(v.get('game_versions'), list)
                and '1.21.1' in v['game_versions'] and isinstance(v.get('loaders'), list)
                and 'neoforge' in v['loaders'] and vid not in eligible): eligible.append(vid)
    if not eligible: item['deferred_reason'] = 'no_target_version_candidate'; return item
    # Stable deterministic choice among the saved candidates; not a version recommendation.
    item['project_id'], item['version_id'] = pid, sorted(eligible)[0]
    return item


def make_queue():
    raw = RESEARCH.read_bytes()
    rows = scheduler.read_rows(RESEARCH)
    policy = artifact_rights.load_current_policy()
    held, held_slugs = scheduler.held_records(rows, policy)
    seen = set(); items = []
    for row in rows:
        rid = row.get('record_id', '')
        if not RID.fullmatch(rid) or rid in seen: raise ValueError('invalid_or_duplicate_record')
        seen.add(rid)
        match = scheduler.SLUG.fullmatch(row.get('source_link') or '')
        if rid in held or (match and match.group(1).lower() in held_slugs):
            item = candidate(row, None); item['deferred_reason'] = 'rights_held'; items.append(item); continue
        try: saved = read_json(RESULTS / (rid.replace(':', '-') + '.json'), MAX_SAVED)
        except (OSError, ValueError, UnicodeError): saved = None
        items.append(candidate(row, saved))
    if len(items) > 10000: raise ValueError('queue_too_large')
    return {'schema': 'eog-modrinth-source-queue/v1', 'created_at': utc(),
            'research_sha256': hashlib.sha256(raw).hexdigest(), 'items': items}


def invoke(item):
    cmd = [sys.executable, str(CAPTURE), '--record-id', item['record_id'],
           '--project-id', item['project_id'], '--version-id', item['version_id'], '--index-only']
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    data = bytearray(); overflow = threading.Event()
    def collect():
        try:
            while True:
                block = proc.stdout.read(4096)
                if not block: return
                remaining = MAX_OUTPUT - len(data)
                data.extend(block[:remaining])
                if len(block) > remaining:
                    overflow.set(); return
        except OSError:
            return
    reader = threading.Thread(target=collect, daemon=True); reader.start()
    timed_out = False; deadline = time.monotonic() + TIMEOUT
    while proc.poll() is None and not overflow.is_set():
        if time.monotonic() >= deadline: timed_out = True; break
        try: proc.wait(timeout=min(0.1, max(0.01, deadline-time.monotonic())))
        except subprocess.TimeoutExpired: pass
    if timed_out or overflow.is_set():
        # Use the project's bounded Windows taskkill /T cleanup, not only the
        # direct child; this also closes pipes inherited by descendants.
        run_bounded.stop_tree(proc)
    reader.join(timeout=2)
    if reader.is_alive() and os.name == 'nt':
        # A malformed child can exit while an unrelated descendant retains its
        # pipe. Cancel this thread's synchronous read instead of blocking close.
        import ctypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenThread.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]
        kernel.OpenThread.restype = ctypes.c_void_p
        kernel.CancelSynchronousIo.argtypes = [ctypes.c_void_p]
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel.OpenThread(1, False, reader.native_id)
        if handle:
            kernel.CancelSynchronousIo(handle); kernel.CloseHandle(handle)
        reader.join(timeout=2)
    if not reader.is_alive() and proc.stdout: proc.stdout.close()
    if timed_out: return {'status': 'deferred', 'reason': 'worker_timeout'}
    if overflow.is_set() or reader.is_alive(): return {'status': 'deferred', 'reason': 'worker_output_limit'}
    try: result = json.loads(data.decode('utf8'))
    except (ValueError, UnicodeError): return {'status': 'deferred', 'reason': 'worker_invalid_output'}
    if not isinstance(result, dict): return {'status': 'deferred', 'reason': 'worker_invalid_output'}
    if proc.returncode == 0 and result.get('status') == 'index_only' and result.get('scope') == 'provider_project_version_list_only' and all(result.get(k) == item[k] for k in ('record_id', 'project_id', 'version_id')):
        return {'status':'index_only', 'reason':None, 'scope':'provider_project_version_list_only'}
    if proc.returncode == 0 and result.get('status') == 'captured' and all(result.get(k) == item[k] for k in ('record_id', 'project_id', 'version_id')):
        return {'status': 'captured', 'reason': None}
    reason = result.get('reason')
    if proc.returncode != 0 and result.get('status') == 'deferred' and isinstance(reason, str) and re.fullmatch(r'[a-z0-9_]{1,80}', reason):
        return {'status': 'deferred', 'reason': reason}
    return {'status': 'deferred', 'reason': 'worker_invalid_output'}


def result_path(item): return STATE / 'results' / (item['record_id'].replace(':', '-') + '.json')


def validate_queue(queue):
    if not isinstance(queue, dict) or queue.get('schema') != 'eog-modrinth-source-queue/v1' or not isinstance(queue.get('items'), list) or len(queue['items']) > 10000:
        raise ValueError('invalid_queue')
    seen = set()
    for item in queue['items']:
        if not isinstance(item, dict): raise ValueError('invalid_item')
        rid = item.get('record_id')
        if not isinstance(rid, str) or not RID.fullmatch(rid) or rid in seen: raise ValueError('invalid_item_id')
        seen.add(rid)
        if not isinstance(item.get('name'), str) or item.get('research_list') != rid.split(':')[0] or not isinstance(item.get('source_link'), str): raise ValueError('invalid_item_identity')
        if item.get('deferred_reason') is None:
            if not scheduler.SLUG.fullmatch(item['source_link']) or not isinstance(item.get('project_id'), str) or not ID.fullmatch(item['project_id']) or not isinstance(item.get('version_id'), str) or not ID.fullmatch(item['version_id']): raise ValueError('invalid_candidate')
        elif not isinstance(item['deferred_reason'], str) or not re.fullmatch(r'[a-z0-9_]{1,80}', item['deferred_reason']): raise ValueError('invalid_deferral')


def work(queue, call=invoke):
    validate_queue(queue)
    stop = STATE / 'stop.requested'; circuit = 0
    counts = {'total': len(queue['items']), 'eligible': 0, 'predeferred': 0,
              'attempted': 0, 'captured': 0, 'index_only': 0, 'deferred': 0, 'attempts': 0}
    for item in queue['items']:
        if item['deferred_reason']: counts['predeferred'] += 1; continue
        counts['eligible'] += 1
        path = result_path(item)
        if path.exists():
            record = read_json(path, MAX_OUTPUT)
            if record.get('item') != item or not isinstance(record.get('attempts'), list): raise ValueError('result_identity_changed')
            attempts = record['attempts']
            if attempts:
                status = attempts[-1].get('status')
                if status not in ('captured', 'index_only', 'deferred') or len(attempts) > 2: raise ValueError('invalid_result')
                counts['attempted'] += 1; counts[status] += 1; counts['attempts'] += len(attempts)
    def progress(status, item=None, reason=None):
        atomic(STATE / 'progress.json', {'status': status, 'observed_at': utc(), 'counts': dict(counts),
               'last_record_id': item['record_id'] if item else None, 'last_reason': reason})
    progress('running')
    for pass_no in (0, 1):
        for item in queue['items']:
            if stop.exists() or (STATE / 'slice-stop.requested').exists(): progress('stopped'); return 'stopped'
            if item['deferred_reason']: continue
            path = result_path(item)
            if path.exists():
                record = read_json(path, MAX_OUTPUT)
                if record.get('item') != item or not isinstance(record.get('attempts'), list): raise ValueError('result_identity_changed')
            else: record = {'item': item, 'attempts': []}
            attempts = record['attempts']
            if len(attempts) >= 2 or (attempts and (pass_no == 0 or attempts[-1].get('reason') not in RETRYABLE)): continue
            current = [r for r in scheduler.read_rows(RESEARCH) if r.get('record_id') == item['record_id']]
            if len(current) != 1 or any(current[0].get(k, '') != item[k] for k in ('name', 'research_list', 'source_link')):
                outcome = {'status': 'deferred', 'reason': 'record_identity_changed'}
            else: outcome = call(item)
            if attempts:
                counts[attempts[-1]['status']] -= 1
            else: counts['attempted'] += 1
            attempts.append({'observed_at': utc(), **outcome}); atomic(path, record)
            counts[outcome['status']] += 1; counts['attempts'] += 1
            reason = outcome.get('reason')
            progress('running', item, reason)
            circuit = circuit + 1 if reason in CIRCUIT else 0
            if circuit >= 3: progress('circuit_breaker', item, reason); return 'circuit_breaker'
    progress('queue_exhausted'); return 'queue_exhausted'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    g = parser.add_mutually_exclusive_group(required=True)
    for flag in ('prepare', 'work', 'resume', 'status', 'stop'): g.add_argument('--' + flag, action='store_true')
    a = parser.parse_args()
    try:
        if a.prepare:
            raise ValueError('new queues require transitive-rights-safe preparation; an existing queue may be resumed')
        safe(STATE); STATE.mkdir(parents=True, exist_ok=True); safe(STATE)
        if a.stop:
            atomic(STATE / 'stop.requested', {'requested_at': utc()}); print('Stop requested.'); return 0
        if a.status:
            q = read_json(STATE / 'queue.json', 16 * 1024 * 1024)
            progress_path = STATE / 'progress.json'
            progress = read_json(progress_path, MAX_OUTPUT) if progress_path.exists() else None
            print(json.dumps({'items': len(q['items']), 'eligible': sum(not i['deferred_reason'] for i in q['items']),
                              'results': len(list((STATE / 'results').glob('*.json'))) if (STATE / 'results').exists() else 0,
                              'stop_requested': (STATE / 'stop.requested').exists(), 'progress': progress})); return 0
        lock = STATE / 'worker.lock'; safe(lock)
        with nvidia_mcp.file_lock(lock, wait=1):
            assert_static_audit_clear()
            if a.resume: (STATE / 'stop.requested').unlink(missing_ok=True)
            q = read_json(STATE / 'queue.json', 16 * 1024 * 1024)
            status = work(q); print(status)
            return 0 if status in ('stopped', 'queue_exhausted') else 2
    except (OSError, ValueError, TypeError, KeyError, TimeoutError) as exc:
        print('Queue deferred: ' + str(exc), file=sys.stderr); return 2


if __name__ == '__main__': raise SystemExit(main())
