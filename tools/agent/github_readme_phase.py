"""Run offline README triage after the active Modrinth source/candidate phase.

Waits without an overall deadline; each lock attempt is nonblocking. The user
may --stop or explicitly --resume. No NVIDIA/network calls, JAR reads or merges.
"""
from __future__ import annotations
import argparse,contextlib,importlib,json,os,re,sys,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import github_readme_triage as triage,modrinth_capture_queue as producer,modrinth_candidate_queue as watcher
import nemotron_import_coordinator as jar,nvidia_mcp
from nemotron_import_coordinator import require_project_path

STATE=ROOT/'.cache/agent/github-readme-triage'
PHASE_LOCK=STATE/'phase.lock';TRIAGE_LOCK=STATE/'worker.lock';STOP=STATE/'stop.requested';PROGRESS=STATE/'phase-progress.json'
SOURCE=ROOT/'.cache/agent/modrinth-source-queue';WATCHER=ROOT/'.cache/agent/modrinth-candidate-queue'
SOURCE_SUPERVISOR_LOCK=SOURCE/'supervisor.lock';SOURCE_LOCK=SOURCE/'worker.lock';WATCHER_LOCK=WATCHER/'worker.lock'
JAR_COORD_LOCK=jar.COORD/'coordinator.lock';SCHEDULER_LOCK=jar.SCHEDULER_LOCK
NVIDIA_GLOBAL_LOCK=ROOT/'.cache/agent/nvidia-source-bound/jobs/global-scheduler.lock'
NVIDIA_SCHEDULER=ROOT/'tools/agent/nvidia_source_bound_scheduler.py'
NVIDIA_JOB_ID=re.compile(r'^[0-9a-f]{32}$')
POLL=2
class PhaseIncomplete(Exception):pass
class NvidiaOrphan(Exception):pass

def read(path,limit=65536):return producer.read_json(path,limit)
def progress(status,reason=None):producer.atomic(PROGRESS,{'status':status,'reason':reason,'observed_at':producer.utc()})
def stopped():return STOP.exists()
def source_complete():
    """Check terminal checkpoints and exact producer queue identity under locks."""
    source_path=SOURCE/'progress.json';watcher_path=WATCHER/'progress.json';binding_path=WATCHER/'binding.json'
    if not source_path.is_file() or not watcher_path.is_file() or not binding_path.is_file():return False
    source=read(source_path);candidate=read(watcher_path);binding=read(binding_path)
    if not isinstance(source,dict) or not isinstance(candidate,dict) or not isinstance(binding,dict):raise ValueError('invalid_phase_checkpoint')
    if source.get('status')!='queue_exhausted' or candidate.get('status')!='capture_exited_final_scan_complete':return False
    queue=read(SOURCE/'queue.json',16*1024*1024);producer.validate_queue(queue)
    if watcher.queue_binding(queue)!=binding:raise ValueError('source_queue_binding_changed')
    if source_path.stat().st_mtime_ns<(SOURCE/'queue.json').stat().st_mtime_ns:raise ValueError('source_checkpoint_stale')
    if watcher_path.stat().st_mtime_ns<=source_path.stat().st_mtime_ns:raise ValueError('candidate_checkpoint_stale')
    return True

def jar_safe():
    """A stopped/not-started JAR pipeline is fine; pending writes are not."""
    if not jar.PROGRESS.exists():return True
    data=read(jar.PROGRESS,1024*1024)
    if not isinstance(data,dict) or type(data.get('pending_transaction')) is not bool:raise ValueError('invalid_jar_checkpoint')
    if data['pending_transaction']:raise ValueError('jar_pending_reconciliation')
    return True

def preliminary_complete():
    # Metadata-only hint: actual completion is independently rechecked after
    # owning all relevant worker locks. Do not block a still-running producer.
    source_path=SOURCE/'progress.json';candidate_path=WATCHER/'progress.json'
    if not source_path.exists() or not candidate_path.exists():return False
    try:source=read(source_path);candidate=read(candidate_path)
    except (OSError,ValueError,TypeError,KeyError) as exc:raise ValueError('invalid_phase_checkpoint') from exc
    if not isinstance(source,dict) or not isinstance(candidate,dict):raise ValueError('invalid_phase_checkpoint')
    if source.get('status') not in ('running','stopped','queue_exhausted','circuit_breaker') or candidate.get('status') not in ('running','stopped','waiting_for_capture','capture_exited_final_scan_complete'):raise ValueError('invalid_phase_checkpoint')
    return source['status']=='queue_exhausted' and candidate['status']=='capture_exited_final_scan_complete'

def nvidia_orphan_exists():
    """Called only while owning the NVIDIA global lock; unknown is blocked."""
    jobs=NVIDIA_GLOBAL_LOCK.parent;require_project_path(jobs)
    static_lease=ROOT/'.cache/agent/static-jar-evidence-pass/active-child.json';require_project_path(static_lease)
    try:
        with os.scandir(jobs) as entries:
            names=[entry.name for entry in entries if NVIDIA_JOB_ID.fullmatch(entry.name)]
    except FileNotFoundError:names=[]
    if len(names)>10000:raise ValueError('too_many_nvidia_jobs')
    if not names and not static_lease.exists():return False
    require_project_path(NVIDIA_SCHEDULER)
    if not NVIDIA_SCHEDULER.is_file():raise ValueError('nvidia_orphan_proof_unavailable')
    try:module=importlib.import_module('nvidia_source_bound_scheduler')
    except (ImportError,OSError) as exc:raise ValueError('nvidia_orphan_proof_unavailable') from exc
    if (Path(module.__file__).resolve()!=NVIDIA_SCHEDULER.resolve() or Path(module.STATE).resolve()!=jobs.resolve() or
        getattr(module,'STATIC_AUDIT_LEASE_CHECK',None)!='eog-static-audit-child/v1' or not callable(getattr(module,'global_orphan_exists',None))):
        raise ValueError('nvidia_orphan_proof_unavailable')
    try:value=module.global_orphan_exists()
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:raise ValueError('nvidia_orphan_proof_unavailable') from exc
    if type(value) is not bool:raise ValueError('nvidia_orphan_proof_unavailable')
    return value

@contextlib.contextmanager
def phase_locks():
    # All acquisitions are nonblocking and ExitStack releases every partial
    # acquisition before a retry. Candidate -> source -> JAR -> scheduler is
    # compatible with source-merger ordering; supervisor prevents a new restart.
    with contextlib.ExitStack() as stack:
        for path in (SOURCE_SUPERVISOR_LOCK,WATCHER_LOCK,SOURCE_LOCK,JAR_COORD_LOCK,SCHEDULER_LOCK,NVIDIA_GLOBAL_LOCK):
            require_project_path(path);path.parent.mkdir(parents=True,exist_ok=True)
            require_project_path(path)
            stack.enter_context(nvidia_mcp.file_lock(path,wait=0))
        yield

def run(sleep=time.sleep):
    while True:
        if stopped():progress('stopped');return 'stopped'
        if not preliminary_complete():progress('waiting_for_source_phase');sleep(POLL);continue
        try:
            with phase_locks():
                if stopped():progress('stopped');return 'stopped'
                if not source_complete():raise PhaseIncomplete()
                jar_safe()
                if nvidia_orphan_exists():raise NvidiaOrphan()
                progress('running');result=triage.work()
                if result=='stopped':progress('stopped');return 'stopped'
                if result!='queue_exhausted':raise ValueError('unexpected_triage_status')
                progress('finished');return 'finished'
        except TimeoutError:
            progress('waiting_for_phase_locks');sleep(POLL)
        except PhaseIncomplete:
            progress('waiting_for_source_phase');sleep(POLL)
        except NvidiaOrphan:
            progress('waiting_for_nvidia_orphan');sleep(POLL)

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    for flag in ('work','status','stop','resume'):g.add_argument('--'+flag,action='store_true')
    args=p.parse_args()
    owns_phase=False
    try:
        require_project_path(STATE);STATE.mkdir(parents=True,exist_ok=True)
        if args.status:
            print(json.dumps(read(PROGRESS) if PROGRESS.exists() else {'status':'not_started'}));return 0
        if args.stop:producer.atomic(STOP,{'requested_at':producer.utc()});print(json.dumps({'status':'stop_requested'}));return 0
        with nvidia_mcp.file_lock(PHASE_LOCK,wait=1):
            owns_phase=True
            with nvidia_mcp.file_lock(TRIAGE_LOCK,wait=1):
                if args.resume:STOP.unlink(missing_ok=True)
                result=run()
        print(json.dumps({'status':result}));return 0
    except (OSError,ValueError,TypeError,KeyError,TimeoutError) as exc:
        reason=str(exc) if isinstance(exc,ValueError) and re.fullmatch('[a-z0-9_]{1,80}',str(exc)) else 'phase_error'
        if owns_phase:
            try:progress('deferred',reason)
            except (OSError,ValueError,TypeError):pass
        print(json.dumps({'status':'deferred','reason':reason}));return 2
if __name__=='__main__':raise SystemExit(main())
