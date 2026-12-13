"""Run a foreground command with finite wall time, root-local logs and bounded output."""
import argparse
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]


def stop_tree(proc):
    if os.name == 'nt':
        try:
            subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, check=False)
        except (OSError, subprocess.TimeoutExpired):
            pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        time.sleep(0.5)
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=10)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--seconds', type=int, required=True)
    p.add_argument('--cwd', default='.')
    p.add_argument('command', nargs=argparse.REMAINDER)
    a = p.parse_args()
    command = a.command[1:] if a.command[:1] == ['--'] else a.command
    if not command or not 1 <= a.seconds <= 7200:
        p.error('Provide a command after -- and a timeout of 1–7200 seconds')
    cwd = (ROOT / a.cwd).resolve()
    if not cwd.is_relative_to(ROOT) or not cwd.is_dir():
        p.error('Working directory must exist inside the project')
    tmp = ROOT / '.tmp'; logs = ROOT / '.cache' / 'agent' / 'logs'
    tmp.mkdir(exist_ok=True); logs.mkdir(parents=True, exist_ok=True)
    log = logs / (uuid.uuid4().hex + '.log')
    env = os.environ.copy()
    gradle_home = Path(env.get('GRADLE_USER_HOME', ROOT / '.cache' / 'gradle')).resolve()
    if not gradle_home.is_relative_to(ROOT):
        gradle_home = ROOT / '.cache' / 'gradle'
    env.update(TMP=str(tmp), TEMP=str(tmp), TMPDIR=str(tmp), PYTHONUNBUFFERED='1', GRADLE_USER_HOME=str(gradle_home), PIP_CACHE_DIR=str(ROOT/'.cache'/'pip'))
    start = time.monotonic()
    with log.open('wb') as out:
        proc = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, start_new_session=os.name!='nt', creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0)
        try:
            status = proc.wait(timeout=a.seconds)
        except subprocess.TimeoutExpired:
            stop_tree(proc); status = 124
        except KeyboardInterrupt:
            stop_tree(proc); status = 130
    # Do not print raw logs by default; they may contain credentials or sensitive data.
    print(f'exit={status} duration_seconds={time.monotonic()-start:.2f} log={log.relative_to(ROOT).as_posix()}')
    return status if status >= 0 else 128-status

if __name__ == '__main__':
    sys.exit(main())
