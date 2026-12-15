"""Watch completed capture receipts and build unmerged source candidates only."""
from __future__ import annotations
import argparse, ctypes, hashlib, json, os, re, subprocess, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import modrinth_capture_queue as capture_queue
import nvidia_mcp, run_bounded
from nemotron_import_coordinator import require_project_path

STATE = ROOT / '.cache/agent/modrinth-candidate-queue'
CAPTURE_STATE = ROOT / '.cache/agent/modrinth-source-queue'
BUILDER = ROOT / 'tools/agent/modrinth_source_candidates.py'
MAX_OUTPUT = 65536
TIMEOUT = 180
POLL_SECONDS = 2
SHA = re.compile(r'^[0-9a-f]{64}$')


def safe(path):
    require_project_path(path)
    if path.is_symlink(): raise ValueError('unsafe_path')
    return path


def atomic(path, obj):
    # Reuse the project's unique-temp, fsync, replace writer and path checks.
    capture_queue.atomic(path, obj)


def read(path, limit=MAX_OUTPUT):
    return capture_queue.read_json(path, limit)


def is_captured(receipt, item):
    if not isinstance(receipt, dict) or receipt.get('item') != item: return False
    attempts = receipt.get('attempts')
    return (isinstance(attempts, list) and 0 < len(attempts) <= 2 and
            isinstance(attempts[-1], dict) and attempts[-1].get('status') == 'captured')


def valid_output(body, item):
    if not isinstance(body, dict) or body.get('status') != 'candidate_only' or body.get('record_id') != item['record_id']: return False
    for key in ('research_baseline_sha256', 'candidate_sha256', 'manifest_sha256'):
        if not isinstance(body.get(key), str) or not SHA.fullmatch(body[key]): return False
    rid = item['record_id'].replace(':', '-')
    base = '.cache/agent/modrinth-source-findings/candidates/' + rid + '--' + body['candidate_sha256']
    return body.get('candidate') == base + '.jsonl' and body.get('manifest') == base + '--' + body['manifest_sha256'] + '.json'


def invoke(item):
    cmd = [sys.executable, str(BUILDER), '--record-id', item['record_id'],
           '--project-id', item['project_id'], '--version-id', item['version_id']]
    proc = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    data = bytearray(); overflow = threading.Event()
    def collect():
        try:
            while True:
                block = proc.stdout.read(4096)
                if not block: return
                remaining = MAX_OUTPUT - len(data); data.extend(block[:remaining])
                if len(block) > remaining: overflow.set(); return
        except OSError: return
    reader = threading.Thread(target=collect, daemon=True); reader.start()
    deadline = time.monotonic() + TIMEOUT; timed_out = False
    while proc.poll() is None and not overflow.is_set():
        if time.monotonic() >= deadline: timed_out = True; break
        try: proc.wait(timeout=min(0.1, max(0.01, deadline-time.monotonic())))
        except subprocess.TimeoutExpired: pass
    if timed_out or overflow.is_set(): run_bounded.stop_tree(proc)
    reader.join(timeout=2)
    if reader.is_alive() and os.name == 'nt':
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenThread.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]; kernel.OpenThread.restype = ctypes.c_void_p
        kernel.CancelSynchronousIo.argtypes = [ctypes.c_void_p]; kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel.OpenThread(1, False, reader.native_id)
        if handle: kernel.CancelSynchronousIo(handle); kernel.CloseHandle(handle)
        reader.join(timeout=2)
    if not reader.is_alive() and proc.stdout: proc.stdout.close()
    if timed_out: return {'status': 'deferred', 'reason': 'worker_timeout'}
    if overflow.is_set() or reader.is_alive(): return {'status': 'deferred', 'reason': 'worker_output_limit'}
    try: body = json.loads(data.decode('utf8'))
    except (ValueError, UnicodeError): return {'status': 'deferred', 'reason': 'worker_invalid_output'}
    if proc.returncode == 0 and valid_output(body, item):
        return {k: body[k] for k in ('status','candidate','candidate_sha256','manifest','manifest_sha256','research_baseline_sha256')}
    reason = body.get('reason') if isinstance(body, dict) else None
    if proc.returncode != 0 and isinstance(body, dict) and body.get('status') == 'deferred' and isinstance(reason, str) and re.fullmatch(r'[a-z0-9_]{1,80}', reason):
        return {'status': 'deferred', 'reason': reason}
    return {'status': 'deferred', 'reason': 'worker_invalid_output'}


def result_path(item): return STATE / 'results' / (item['record_id'].replace(':','-') + '.json')


def scan(queue, call=invoke, min_mtime_ns=0):
    """One finite pass; return early on stop. Only independently built results count."""
    capture_queue.validate_queue(queue)
    counts, captured = tally(queue, min_mtime_ns)
    for item in queue['items']:
        if (STATE / 'stop.requested').exists(): return 'stopped'
        if item['deferred_reason']: continue
        source = CAPTURE_STATE / 'results' / (item['record_id'].replace(':','-') + '.json')
        if not source.exists(): continue
        safe(source)
        if source.stat().st_mtime_ns < min_mtime_ns: continue
        if not is_captured(read(source), item): continue
        if item['record_id'] not in captured:
            counts['source_captured'] += 1; captured.add(item['record_id'])
        target = result_path(item)
        record = read(target) if target.exists() else {'item': item, 'attempts': []}
        if record.get('item') != item or not isinstance(record.get('attempts'), list): raise ValueError('result_identity_changed')
        attempts = record['attempts']
        if len(attempts) >= 2 or (attempts and attempts[-1].get('reason') != 'input_changed_during_build'): continue
        outcome = call(item)
        if attempts: counts[attempts[-1]['status']] -= 1
        else: counts['attempted'] += 1
        attempts.append({'observed_at': capture_queue.utc(), **outcome})
        atomic(target, record)
        counts[outcome['status']] += 1
        write_progress(counts, 'running', item['record_id'], outcome.get('reason'))
    return 'scanned'


def tally(queue, min_mtime_ns=0):
    counts = {'total': len(queue['items']), 'source_captured': 0, 'attempted': 0, 'candidate_only': 0, 'deferred': 0}
    captured = set()
    for item in queue['items']:
        if item['deferred_reason']: continue
        source = CAPTURE_STATE / 'results' / (item['record_id'].replace(':','-') + '.json')
        if source.exists() and safe(source).stat().st_mtime_ns >= min_mtime_ns and is_captured(read(source), item): counts['source_captured'] += 1; captured.add(item['record_id'])
        result = result_path(item)
        if result.exists():
            record = read(result)
            if record.get('item') != item or not isinstance(record.get('attempts'), list): raise ValueError('result_identity_changed')
            if record['attempts']:
                status_key = record['attempts'][-1].get('status')
                if status_key not in ('candidate_only','deferred') or len(record['attempts']) > 2: raise ValueError('invalid_result')
                counts['attempted'] += 1; counts[status_key] += 1
    return counts, captured


def write_progress(counts, status, rid=None, reason=None):
    atomic(STATE / 'progress.json', {'status': status, 'observed_at': capture_queue.utc(), 'counts': counts,
           'last_record_id': rid, 'last_reason': reason})


def update_progress(queue, status, rid=None, reason=None, min_mtime_ns=0):
    counts, _ = tally(queue, min_mtime_ns)
    write_progress(counts, status, rid, reason)


def queue_binding(expected):
    path = safe(CAPTURE_STATE / 'queue.json')
    before = path.stat()
    if before.st_size > 16*1024*1024: raise ValueError('invalid_capture_queue')
    raw = path.read_bytes(); parsed = read(path, 16*1024*1024); after = path.stat()
    if before.st_size != after.st_size or before.st_mtime_ns != after.st_mtime_ns or parsed != expected or json.loads(raw) != expected:
        raise ValueError('capture_queue_changed')
    return {'schema':'eog-capture-binding/v1', 'queue_sha256':hashlib.sha256(raw).hexdigest(), 'queue_mtime_ns':after.st_mtime_ns}


def work(queue, call=invoke):
    capture_queue.validate_queue(queue)
    binding = queue_binding(queue); binding_path = STATE / 'binding.json'
    if binding_path.exists():
        if read(binding_path) != binding: raise ValueError('capture_queue_changed')
    else: atomic(binding_path, binding)
    min_mtime = binding['queue_mtime_ns']
    lock = safe(CAPTURE_STATE / 'worker.lock')
    update_progress(queue, 'waiting_for_capture', min_mtime_ns=min_mtime)
    while True:
        if queue_binding(queue) != binding: raise ValueError('capture_queue_changed')
        if (STATE / 'stop.requested').exists(): update_progress(queue, 'stopped', min_mtime_ns=min_mtime); return 'stopped'
        # Preparation itself leaves an unlocked lock file; only a published
        # progress checkpoint proves that a capture worker has actually begun.
        capture_progress = CAPTURE_STATE / 'progress.json'
        if lock.exists() and capture_progress.exists() and safe(capture_progress).stat().st_mtime_ns >= min_mtime:
            progress = read(capture_progress)
            if progress.get('status') not in ('running','stopped','queue_exhausted','circuit_breaker'): raise ValueError('invalid_capture_progress')
            try:
                # Hold the actual capture lock during the final scan, preventing
                # another capture worker from racing its completion boundary.
                with nvidia_mcp.file_lock(lock, wait=0):
                    for _ in range(2):
                        if queue_binding(queue) != binding: raise ValueError('capture_queue_changed')
                        if scan(queue, call, min_mtime) == 'stopped': update_progress(queue, 'stopped', min_mtime_ns=min_mtime); return 'stopped'
                    if queue_binding(queue) != binding: raise ValueError('capture_queue_changed')
                    update_progress(queue, 'capture_exited_final_scan_complete', min_mtime_ns=min_mtime); return 'capture_exited_final_scan_complete'
            except TimeoutError:
                if scan(queue, call, min_mtime) == 'stopped': update_progress(queue, 'stopped', min_mtime_ns=min_mtime); return 'stopped'
        time.sleep(POLL_SECONDS)


def main():
    p = argparse.ArgumentParser(description=__doc__); g = p.add_mutually_exclusive_group(required=True)
    for flag in ('work','resume','status','stop'): g.add_argument('--'+flag, action='store_true')
    args = p.parse_args()
    try:
        safe(STATE); STATE.mkdir(parents=True, exist_ok=True); safe(STATE)
        if args.stop: atomic(STATE/'stop.requested', {'requested_at':capture_queue.utc()}); print('Stop requested.'); return 0
        if args.status:
            path = STATE/'progress.json'; print(json.dumps(read(path) if path.exists() else {'status':'not_started'})); return 0
        with nvidia_mcp.file_lock(safe(STATE/'worker.lock'), wait=1):
            if args.resume: (STATE/'stop.requested').unlink(missing_ok=True)
            q = read(CAPTURE_STATE/'queue.json', 16*1024*1024)
            status = work(q); print(status)
            return 0 if status in ('stopped','capture_exited_final_scan_complete') else 2
    except (OSError, ValueError, TypeError, KeyError, TimeoutError) as exc:
        print('Queue deferred: '+str(exc), file=sys.stderr); return 2


if __name__ == '__main__': raise SystemExit(main())
