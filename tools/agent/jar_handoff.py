"""One bounded quiescent JAR-evidence slice, restoring workers afterward.

This controller never clears the source coordinator's stop or old claims. It
records the stop markers it creates and refuses to resume a changed marker.
It does not prove legacy orphan absence or claim index completeness.
"""
import hashlib, json, os, re, subprocess, sys, time, uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import research_slice_coordinator as census
import nvidia_source_bound_scheduler as scheduler
import resume_stable_handoff_000001 as handoff
import nvidia_mcp as bridge

STATE = ROOT / '.cache/agent/jar-handoff'
RUNNER = ROOT / 'tools/agent/run_bounded.py'
PY = Path(sys.executable)
NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
SCRIPTS = {'nvidia': 'nvidia_driver_supervisor.py',
           'static': 'static_import_queue.py',
           'source': 'modrinth_source_only_merge.py',
           'readme': 'github_readme_phase.py'}
MARKERS = handoff.MARKERS
OLD = ((17860, 134418356791573796), (12576, 134418356791426073),
       (20252, 134418356791722837))

def save(value):
    STATE.mkdir(parents=True, exist_ok=True)
    temp = STATE / ('.status-' + uuid.uuid4().hex)
    temp.write_text(json.dumps(value, sort_keys=True), encoding='utf8')
    os.replace(temp, STATE / 'status.json')

def bounded(script, args, seconds):
    return handoff.bounded(script, args, seconds)

def stopped():
    n = handoff.read(handoff.NVIDIA / 'journal.json')
    s = handoff.read(handoff.STATIC / 'supervisor-state.json')
    q = handoff.read(handoff.STATIC / 'ledger.json')
    a = handoff.read(handoff.SOURCE / 'progress.json')
    b = handoff.read(handoff.README / 'phase-progress.json')
    return (n.get('state') == 'stopped' and n.get('pending') is None and
            s.get('state') == 'stopped' and s.get('pending') is None and
            q.get('pending') is None and a.get('state') == 'stopped' and
            a.get('pending_transaction') is False and b.get('status') == 'stopped')

def restore_static(identity, tag):
    if not handoff.unchanged(MARKERS['static'], identity): return 'marker_changed'
    state = handoff.read(handoff.STATIC / 'supervisor-state.json')
    if state.get('state') != 'stopped' or state.get('pending') is not None or handoff.read(handoff.STATIC / 'ledger.json').get('pending') is not None:
        return 'not_safely_stopped'
    result, log = bounded('static_import_queue.py', ['--resume', '--max-records', '1'], 1800)
    ledger = handoff.read(handoff.STATIC / 'ledger.json')
    if result not in ('pass_finished', 'batch_limit_reached', 'watch_deadline', 'stopped') or ledger.get('pending') is not None or MARKERS['static'].exists():
        raise RuntimeError('static_resume_unverified')
    return {'pid': handoff.spawn('static', [str(ROOT/'tools/agent/static_import_supervisor.py'), '--work', '--max-cycles', '16'], tag), 'check_log': log}

def ready_to_resume(name):
    if name == 'nvidia':
        x=handoff.read(handoff.NVIDIA/'journal.json')
        return x.get('state')=='stopped' and x.get('pending') is None
    if name == 'static':
        x=handoff.read(handoff.STATIC/'supervisor-state.json')
        return x.get('state')=='stopped' and x.get('pending') is None and handoff.read(handoff.STATIC/'ledger.json').get('pending') is None
    if name == 'source':
        x=handoff.read(handoff.SOURCE/'progress.json')
        return x.get('state')=='stopped' and x.get('pending_transaction') is False
    return handoff.read(handoff.README/'phase-progress.json').get('status')=='stopped'

def run(max_wait=11400, batch_size=8):
    if type(max_wait) is not int or not 1 <= max_wait <= 11400 or type(batch_size) is not int or not 1 <= batch_size <= 16:
        raise ValueError('invalid_budget')
    tag = uuid.uuid4().hex
    result = {'schema':'eog-jar-handoff/v1', 'state':'starting', 'tag':tag, 'pid':os.getpid(),
              'scan':'not_started', 'markers':{}, 'restarts':{},
              'limitation':'Legacy candidate child launches lack durable leases; process census cannot prove historical orphan absence.'}
    identities = {}
    save(result)
    try:
        if any(p.exists() for p in MARKERS.values()): raise RuntimeError('preexisting_stop_marker')
        if not census.STOP.exists(): raise RuntimeError('coordinator_not_stopped')
        for name in ('nvidia','static','source','readme'):
            if MARKERS[name].exists(): raise RuntimeError('stop_marker_appeared')
            bounded(SCRIPTS[name], ['--stop'], 60)
            identities[name] = handoff.marker_identity(MARKERS[name])
            dev,ino,size,mtime,raw=identities[name]
            result['markers'][name] = {'device':dev,'inode':ino,'size':size,'mtime_ns':mtime,'sha256':hashlib.sha256(raw).hexdigest()}
            save(result)
        result['state'] = 'waiting_for_clean_stop'; save(result)
        deadline = time.monotonic() + max_wait
        while time.monotonic() < deadline:
            if any(not handoff.unchanged(MARKERS[k], v) for k,v in identities.items()): raise RuntimeError('stop_marker_changed')
            if stopped(): break
            time.sleep(min(5, max(0, deadline-time.monotonic())))
        else: raise TimeoutError('handoff_deadline')
        deadline = time.monotonic() + 60
        while not census.no_matching_processes():
            if time.monotonic() >= deadline: raise RuntimeError('related_process_live_or_unknown')
            if any(not handoff.unchanged(MARKERS[k], v) for k,v in identities.items()): raise RuntimeError('stop_marker_changed')
            time.sleep(2)
        if not census.STOP.exists() or any(not scheduler.original_process_dead(pid, created) for pid,created in OLD):
            raise RuntimeError('legacy_process_live_or_unknown')
        if any(not handoff.unchanged(MARKERS[k], v) for k,v in identities.items()): raise RuntimeError('stop_marker_changed')
        result['state'] = 'scanning'; save(result)
        output, log = bounded('static_jar_batch.py', ['--batch', '--batch-size', str(batch_size)], 1800)
        if output not in ('batch_complete','queue_exhausted'): raise RuntimeError('scanner_result_unverified')
        result.update(scan=output, scan_log=log)
    except Exception as exc:
        result.update(state='blocked', error_category=type(exc).__name__,
                      error_code=str(exc) if re.fullmatch('[a-z_]{1,80}',str(exc)) else 'handoff_error')
    finally:
        # A stop request may have been sent just before an error. Wait for its
        # worker to reach a safe checkpoint instead of racing a still-live job.
        deadline = time.monotonic() + max_wait
        for name, fn in (
            ('nvidia', lambda: handoff.resume_nvidia(identities['nvidia'],tag)),
            ('source', lambda: handoff.resume_waiter('source','modrinth_source_only_merge.py',identities['source'],tag)),
            ('readme', lambda: handoff.resume_waiter('readme','github_readme_phase.py',identities['readme'],tag)),
            ('static', lambda: restore_static(identities['static'],tag))):
            if name not in identities: continue
            try:
                while handoff.unchanged(MARKERS[name],identities[name]) and not ready_to_resume(name) and time.monotonic()<deadline:
                    time.sleep(5)
                result['restarts'][name] = fn() if ready_to_resume(name) else 'not_safely_stopped'
            except Exception as exc: result['restarts'][name] = 'restart_failed_'+type(exc).__name__
            save(result)
        restarted = result['restarts']
        restored = (all(type(restarted.get(k)) is int and restarted[k] > 0 for k in ('nvidia','source','readme')) and
                    isinstance(restarted.get('static'),dict) and type(restarted['static'].get('pid')) is int and restarted['static']['pid'] > 0)
        result['state'] = ('finished' if restored else 'restoration_incomplete') if result['scan'] in ('batch_complete','queue_exhausted') else 'blocked'
        save(result)
    return result

if __name__ == '__main__':
    try:
        STATE.mkdir(parents=True,exist_ok=True)
        # This is this controller's own single-instance lock, not a shared
        # research phase lock. A duplicate must not overwrite live status.
        with bridge.file_lock(STATE/'controller.lock',wait=0):
            try: run()
            except Exception as exc: save({'state':'startup_blocked','error_category':type(exc).__name__})
    except TimeoutError:
        print('controller_already_running')
