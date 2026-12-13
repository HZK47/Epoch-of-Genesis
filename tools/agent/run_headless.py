"""Run a bounded headless command; request stop before terminating its process tree."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid

from run_bounded import ROOT, stop_tree


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seconds', type=int, required=True, help='maximum test time before requesting stop')
    parser.add_argument('--grace-seconds', type=int, default=60)
    parser.add_argument('--cwd', default='.')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if not command or not 1 <= args.seconds <= 7200 or not 1 <= args.grace_seconds <= 60:
        parser.error('A command, a 1-7200 second limit, and a 1-60 second grace period are required')
    cwd=(ROOT / args.cwd).resolve()
    if not cwd.is_relative_to(ROOT) or not cwd.is_dir():
        parser.error('Working directory must exist inside the project')
    tmp=ROOT/'.tmp'; logs=ROOT/'.cache/agent/logs';tmp.mkdir(exist_ok=True);logs.mkdir(parents=True,exist_ok=True)
    env=os.environ.copy();gradle_home=Path(env.get('GRADLE_USER_HOME',ROOT/'.cache/gradle')).resolve()
    if not gradle_home.is_relative_to(ROOT):gradle_home=ROOT/'.cache/gradle'
    env.update(TEMP=str(tmp),TMP=str(tmp),TMPDIR=str(tmp),GRADLE_USER_HOME=str(gradle_home))
    log=logs/(uuid.uuid4().hex+'.log');start=time.monotonic()
    with log.open('wb') as out:
        proc=subprocess.Popen(command,cwd=cwd,env=env,stdin=subprocess.PIPE,stdout=out,stderr=subprocess.STDOUT,
                              start_new_session=os.name!='nt',creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name=='nt' else 0)
        try:
            try:
                code=proc.wait(timeout=args.seconds)
            except subprocess.TimeoutExpired:
                print('Time limit reached; requesting stop and waiting for graceful shutdown.',flush=True)
                try:
                    proc.stdin.write(b'stop\n');proc.stdin.flush();proc.stdin.close()
                except (BrokenPipeError,OSError,ValueError):
                    pass
                try:
                    proc.wait(timeout=args.grace_seconds)
                except subprocess.TimeoutExpired:
                    stop_tree(proc)
                code=124
        except KeyboardInterrupt:
            stop_tree(proc);code=130
        finally:
            if proc.stdin and not proc.stdin.closed:proc.stdin.close()
    print(f'exit={code} duration_seconds={time.monotonic()-start:.2f} log={log.relative_to(ROOT).as_posix()}')
    return code if code >= 0 else 128-code

if __name__=='__main__':sys.exit(main())
