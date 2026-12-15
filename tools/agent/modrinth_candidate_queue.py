"""Watch completed capture receipts and build unmerged source candidates only."""
from __future__ import annotations
import argparse, ctypes, hashlib, json, os, re, subprocess, sys, threading, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import modrinth_capture_queue as capture_queue
import nvidia_mcp, run_bounded
import nemotron_rights_prefilter as rights
import nemotron_rights_state_gate as state_gate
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


PARTIAL_REASONS=frozenset(('provider_http_500','provider_http_502','provider_http_503','provider_http_504'))

def source_kind(receipt,item):
    if is_captured(receipt,item):return 'captured'
    if not isinstance(receipt,dict) or receipt.get('item')!=item:return None
    attempts=receipt.get('attempts')
    if not isinstance(attempts,list) or not 0<len(attempts)<=2 or not isinstance(attempts[-1],dict):return None
    last=attempts[-1]
    if last.get('status')=='index_only' and last.get('scope')=='provider_project_version_list_only':return 'partial_index_candidate'
    if last.get('status')=='deferred' and last.get('reason') in PARTIAL_REASONS:return 'partial_index_candidate'
    return None

class Eligible(set):
    def __init__(self):super().__init__();self.partial=set()


def valid_output(body, item):
    if not isinstance(body, dict) or body.get('status') != 'candidate_only' or body.get('record_id') != item['record_id']: return False
    for key in ('research_baseline_sha256', 'candidate_sha256', 'manifest_sha256'):
        if not isinstance(body.get(key), str) or not SHA.fullmatch(body[key]): return False
    rid = item['record_id'].replace(':', '-')
    base = '.cache/agent/modrinth-source-findings/candidates/' + rid + '--' + body['candidate_sha256']
    return body.get('candidate') == base + '.jsonl' and body.get('manifest') == base + '--' + body['manifest_sha256'] + '.json'


def invoke_child(item,worker,timeout,is_capture=False):
    cmd = [sys.executable, str(worker), '--record-id', item['record_id'],
           '--project-id', item['project_id'], '--version-id', item['version_id']]
    if is_capture:cmd.append('--index-only')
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
    deadline = time.monotonic() + timeout; timed_out = False; stopped = False
    while proc.poll() is None and not overflow.is_set():
        if (STATE / 'stop.requested').exists(): stopped = True; break
        if time.monotonic() >= deadline: timed_out = True; break
        try: proc.wait(timeout=min(0.1, max(0.01, deadline-time.monotonic())))
        except subprocess.TimeoutExpired: pass
    if timed_out or stopped or overflow.is_set(): run_bounded.stop_tree(proc)
    reader.join(timeout=2)
    if reader.is_alive() and os.name == 'nt':
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.OpenThread.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_uint32]; kernel.OpenThread.restype = ctypes.c_void_p
        kernel.CancelSynchronousIo.argtypes = [ctypes.c_void_p]; kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = kernel.OpenThread(1, False, reader.native_id)
        if handle: kernel.CancelSynchronousIo(handle); kernel.CloseHandle(handle)
        reader.join(timeout=2)
    if not reader.is_alive() and proc.stdout: proc.stdout.close()
    if stopped: return {'status': 'deferred', 'reason': 'stop_requested'}
    if timed_out: return {'status': 'deferred', 'reason': 'worker_timeout'}
    if overflow.is_set() or reader.is_alive(): return {'status': 'deferred', 'reason': 'worker_output_limit'}
    try: body = json.loads(data.decode('utf8'))
    except (ValueError, UnicodeError): return {'status': 'deferred', 'reason': 'worker_invalid_output'}
    if is_capture and proc.returncode == 0 and isinstance(body,dict) and body.get('status')=='index_only' and body.get('scope')=='provider_project_version_list_only' and all(body.get(k)==item[k] for k in ('record_id','project_id','version_id')):
        return {'status':'index_only','reason':None,'scope':'provider_project_version_list_only'}
    if is_capture and proc.returncode == 0 and isinstance(body,dict) and body.get('status')=='captured' and all(body.get(k)==item[k] for k in ('record_id','project_id','version_id')):
        return {'status':'captured','reason':None}
    if not is_capture and proc.returncode == 0 and valid_output(body, item):
        return {k: body[k] for k in ('status','candidate','candidate_sha256','manifest','manifest_sha256','research_baseline_sha256')}
    reason = body.get('reason') if isinstance(body, dict) else None
    if proc.returncode != 0 and isinstance(body, dict) and body.get('status') == 'deferred' and isinstance(reason, str) and re.fullmatch(r'[a-z0-9_]{1,80}', reason):
        return {'status': 'deferred', 'reason': reason}
    return {'status': 'deferred', 'reason': 'worker_invalid_output'}



def invoke(item):return invoke_child(item,BUILDER,TIMEOUT)


def invoke_refresh(item):return invoke_child(item,capture_queue.CAPTURE,capture_queue.TIMEOUT,True)


def result_path(item): return STATE / 'results' / (item['record_id'].replace(':','-') + '.json')


def permitted(snapshot,item):
    rid=item['record_id'];key='modrinth:'+item['project_id'].lower()
    return (snapshot['statuses'].get(rid)=='allowed' and key not in snapshot['held_keys'] and
            set(snapshot['project_candidates'].get(rid,[]))=={key})


def work_state(record):
    journal=record.get('guarded_work')
    if journal is None:return None
    if not isinstance(journal,dict) or journal.get('schema')!='eog-guarded-candidate-work/v1':raise ValueError('invalid_guarded_work')
    builds=journal.get('builds');refresh=journal.get('refresh');retry=journal.get('refresh_retry')
    if not isinstance(builds,list) or len(builds)>6:raise ValueError('invalid_guarded_work')
    order={'initial':0,'refresh_check':1,'post_refresh':2};phases=[]
    for entry in builds:
        if not isinstance(entry,dict) or entry.get('status') not in ('started','done') or entry.get('phase') not in order:raise ValueError('invalid_guarded_work')
        if entry['status']=='done' and (not isinstance(entry.get('outcome'),dict) or entry['outcome'].get('status') not in ('candidate_only','deferred')):raise ValueError('invalid_guarded_work')
        phases.append(entry['phase'])
    if phases.count('initial')>2 or phases.count('refresh_check')>2 or phases.count('post_refresh')>2 or phases!=sorted(phases,key=order.get):raise ValueError('invalid_guarded_work')
    initial=[b for b in builds if b['phase']=='initial'];checks=[b for b in builds if b['phase']=='refresh_check']
    for phase in ('initial','refresh_check','post_refresh'):
        selected=[b for b in builds if b['phase']==phase]
        if len(selected)==2 and selected[0]['status']=='done':
            outcome=selected[0]['outcome']
            if outcome.get('status')!='deferred' or outcome.get('reason')!='input_changed_during_build':raise ValueError('invalid_guarded_work')
    for entry in (refresh,retry):
        if entry is not None and (not isinstance(entry,dict) or entry.get('status') not in ('started','done')):raise ValueError('invalid_guarded_work')
        if entry is not None and entry['status']=='done' and (not isinstance(entry.get('outcome'),dict) or entry['outcome'].get('status') not in ('captured','index_only','deferred')):raise ValueError('invalid_guarded_work')
    if refresh is not None and (not initial or initial[-1]['status']!='done' or initial[-1]['outcome'].get('status')!='deferred' or initial[-1]['outcome'].get('reason')!='candidate_version_unattested'):raise ValueError('invalid_guarded_work')
    stopped=(refresh is not None and refresh['status']=='done' and refresh['outcome'].get('status')=='deferred' and refresh['outcome'].get('reason')=='stop_requested')
    if checks and not stopped:raise ValueError('invalid_guarded_work')
    if retry is not None and (not stopped or not checks or checks[-1]['status']!='done' or checks[-1]['outcome'].get('status')!='deferred' or checks[-1]['outcome'].get('reason')!='candidate_version_unattested'):raise ValueError('invalid_guarded_work')
    if 'post_refresh' in phases:
        active=retry if retry is not None else refresh
        if active is None or (active['status']=='done' and active['outcome'].get('status') not in ('captured','index_only') and active['outcome'].get('reason')!='stop_requested'):raise ValueError('invalid_guarded_work')
        if stopped and retry is None:raise ValueError('invalid_guarded_work')
    if not builds:return None
    last=builds[-1]
    return last['outcome']['status'] if last['status']=='done' else 'deferred'


def snapshot_jobs(queue,min_mtime_ns=0):
    """Read only currently allowed receipt bytes under the publication gate.

    Publisher writes its compact result atomically outside this gate; each
    parsed receipt must bind the complete queue item and current queue epoch.
    No process, provider call, or overlay write runs under the gate.
    """
    counts={'total':len(queue['items']),'source_captured':0,'attempted':0,'candidate_only':0,'deferred':0,'rights_unverified':0,'source_index_partial':0}
    captured=Eligible(); records={}
    with state_gate.hold(wait=30):
        with rights.guarded_metadata(ROOT) as gate:
            rights.check_unchanged(ROOT,gate)
            for item in queue['items']:
                if item['deferred_reason']:continue
                if not permitted(gate,item):counts['rights_unverified']+=1;continue
                source=CAPTURE_STATE/'results'/(item['record_id'].replace(':','-')+'.json')
                if source.exists() and safe(source).stat().st_mtime_ns>=min_mtime_ns:
                    kind=source_kind(read(source),item)
                    if kind:
                        captured.add(item['record_id'])
                        if kind=='captured':counts['source_captured']+=1
                        else:counts['source_index_partial']+=1;captured.partial.add(item['record_id'])
                target=result_path(item)
                if target.exists():
                    record=read(target)
                    if record.get('item')!=item or not isinstance(record.get('attempts'),list):raise ValueError('result_identity_changed')
                    if len(record['attempts'])>2:raise ValueError('invalid_result')
                    key=work_state(record)
                    if key:
                        counts['attempted']+=1;counts[key]+=1
                    records[item['record_id']]=record
            rights.check_unchanged(ROOT,gate)
    return counts,captured,records


def guarded_store(item,record,min_mtime_ns=0):
    """Recheck exact capture and rights before publishing a result or budget."""
    with state_gate.hold(wait=30):
        with rights.guarded_metadata(ROOT) as gate:
            if not permitted(gate,item):return False
            rights.check_unchanged(ROOT,gate,item['record_id'])
            source=CAPTURE_STATE/'results'/(item['record_id'].replace(':','-')+'.json')
            if not source.exists() or safe(source).stat().st_mtime_ns<min_mtime_ns or not source_kind(read(source),item):return False
            target=result_path(item)
            if target.exists():
                old=read(target)
                if old.get('item')!=item or not isinstance(old.get('attempts'),list):raise ValueError('result_identity_changed')
            rights.check_unchanged(ROOT,gate,item['record_id'])
            atomic(target,record)
    return True


def scan(queue,call=invoke,min_mtime_ns=0,refresh=invoke_refresh):
    """Advance each item promptly with durable, phase-specific budgets."""
    capture_queue.validate_queue(queue)
    counts,captured,records=snapshot_jobs(queue,min_mtime_ns)
    for item in queue['items']:
        if ((STATE/'stop.requested').exists() or (STATE/'slice-stop.requested').exists()):return 'stopped'
        rid=item['record_id']
        if item['deferred_reason'] or rid not in captured:continue
        record=records.get(rid,{'item':item,'attempts':[]})
        for _ in range(6):
            if ((STATE/'stop.requested').exists() or (STATE/'slice-stop.requested').exists()):return 'stopped'
            prior=work_state(record)
            journal=record.setdefault('guarded_work',{'schema':'eog-guarded-candidate-work/v1','builds':[],'refresh':None})
            builds=journal['builds'];initial=[b for b in builds if b['phase']=='initial'];checks=[b for b in builds if b['phase']=='refresh_check'];post=[b for b in builds if b['phase']=='post_refresh']
            if checks and checks[-1]['status']=='done' and checks[-1]['outcome']['status']=='candidate_only':break
            phase='initial'
            if post:
                last_post=post[-1]
                if len(post)>=2 or (last_post['status']=='done' and (last_post['outcome'].get('status')!='deferred' or last_post['outcome'].get('reason')!='input_changed_during_build')):break
                phase='post_refresh'
            elif initial:
                last=initial[-1]
                if last['status']=='started':
                    if len(initial)>=2:break
                else:
                    first=last['outcome'];reason=first.get('reason')
                    if first.get('status')!='deferred':break
                    if reason=='input_changed_during_build':
                        if len(initial)>=2:break
                    elif reason=='candidate_version_unattested':
                        if rid in captured.partial:break  # Offline evidence only; never refresh this partial source.
                        refresh_state=journal['refresh']
                        if refresh_state is None:
                            journal['refresh']={'status':'started','observed_at':capture_queue.utc()}
                            if not guarded_store(item,record,min_mtime_ns):break
                            if (STATE/'stop.requested').exists():return 'stopped'
                            refreshed=refresh(item)
                            journal['refresh']={'status':'done','observed_at':capture_queue.utc(),'outcome':refreshed}
                            if not guarded_store(item,record,min_mtime_ns):break
                            refresh_state=journal['refresh']
                            if ((STATE/'stop.requested').exists() or (STATE/'slice-stop.requested').exists()):return 'stopped'
                        stopped=(refresh_state['status']=='done' and refresh_state['outcome'].get('status')=='deferred' and refresh_state['outcome'].get('reason')=='stop_requested')
                        if stopped:
                            if not checks or checks[-1]['status']=='started':
                                if len(checks)>=2:break
                                phase='refresh_check'
                            elif checks[-1]['outcome'].get('status')=='deferred' and checks[-1]['outcome'].get('reason')=='input_changed_during_build':
                                if len(checks)>=2:break
                                phase='refresh_check'
                            elif checks[-1]['outcome'].get('status')=='deferred' and checks[-1]['outcome'].get('reason')=='candidate_version_unattested':
                                retry=journal.get('refresh_retry')
                                if retry is None:
                                    journal['refresh_retry']={'status':'started','observed_at':capture_queue.utc()}
                                    if not guarded_store(item,record,min_mtime_ns):break
                                    if (STATE/'stop.requested').exists():return 'stopped'
                                    refreshed=refresh(item)
                                    journal['refresh_retry']={'status':'done','observed_at':capture_queue.utc(),'outcome':refreshed}
                                    if not guarded_store(item,record,min_mtime_ns):break
                                    retry=journal['refresh_retry']
                                    if ((STATE/'stop.requested').exists() or (STATE/'slice-stop.requested').exists()):return 'stopped'
                                if retry['status']=='done' and retry['outcome'].get('status') not in ('captured','index_only') and retry['outcome'].get('reason')!='stop_requested':break
                                phase='post_refresh'
                            else:break
                        else:
                            if refresh_state['status']=='done' and refresh_state['outcome'].get('status') not in ('captured','index_only'):break
                            phase='post_refresh'
                    else:break
            builds.append({'status':'started','phase':phase,'observed_at':capture_queue.utc()})
            if not guarded_store(item,record,min_mtime_ns):break
            if (STATE/'stop.requested').exists():return 'stopped'
            outcome=call(item)
            # A stopped local process may have completed some work; leave the
            # durable claim interrupted and allow only the remaining budget.
            if outcome.get('status')=='deferred' and outcome.get('reason')=='stop_requested':return 'stopped'
            builds[-1]={'status':'done','phase':phase,'observed_at':capture_queue.utc(),'outcome':outcome}
            if not guarded_store(item,record,min_mtime_ns):break
            if prior:counts[prior]-=1
            else:counts['attempted']+=1
            counts[outcome['status']]+=1
            write_progress(counts,'running',rid,outcome.get('reason'))
    return 'scanned'


def tally(queue,min_mtime_ns=0):
    counts,captured,_=snapshot_jobs(queue,min_mtime_ns)
    return counts,captured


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


def work(queue, call=invoke, refresh=invoke_refresh):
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
        if ((STATE / 'stop.requested').exists() or (STATE / 'slice-stop.requested').exists()): update_progress(queue, 'stopped', min_mtime_ns=min_mtime); return 'stopped'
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
                    for _ in range(3):
                        if queue_binding(queue) != binding: raise ValueError('capture_queue_changed')
                        if scan(queue, call, min_mtime, refresh) == 'stopped': update_progress(queue, 'stopped', min_mtime_ns=min_mtime); return 'stopped'
                    if queue_binding(queue) != binding: raise ValueError('capture_queue_changed')
                    update_progress(queue, 'capture_exited_final_scan_complete', min_mtime_ns=min_mtime); return 'capture_exited_final_scan_complete'
            except TimeoutError:
                if scan(queue, call, min_mtime, refresh) == 'stopped': update_progress(queue, 'stopped', min_mtime_ns=min_mtime); return 'stopped'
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
            capture_queue.assert_static_audit_clear()
            if args.resume: (STATE/'stop.requested').unlink(missing_ok=True)
            q = read(CAPTURE_STATE/'queue.json', 16*1024*1024)
            status = work(q); print(status)
            return 0 if status in ('stopped','capture_exited_final_scan_complete') else 2
    except (OSError, ValueError, TypeError, KeyError, TimeoutError) as exc:
        print('Queue deferred: '+str(exc), file=sys.stderr); return 2


if __name__ == '__main__': raise SystemExit(main())
