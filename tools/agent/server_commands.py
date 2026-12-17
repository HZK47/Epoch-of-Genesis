"""Boot the disposable root-local server, wait for 'Done', send console commands, then stop it.

Everything is bounded: --boot-seconds to reach 'Done', --reply-seconds per command, a graceful
'stop' with --grace-seconds, then a process-tree kill. The server log is copied to
.cache/agent/logs and the command replies are written to the --out file inside the project.
"""
import argparse
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from run_bounded import ROOT, stop_tree


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--server', default='.tmp/prod-server')
    ap.add_argument('--boot-seconds', type=int, default=300)
    ap.add_argument('--reply-seconds', type=int, default=8)
    ap.add_argument('--grace-seconds', type=int, default=45)
    ap.add_argument('--out', default='.tmp/server-commands.txt')
    ap.add_argument('--reply-filter', default='', help='regex; keep only reply lines matching it (useful in chatty packs)')
    ap.add_argument('commands', nargs='+', help='console commands, without the leading slash')
    a = ap.parse_args()
    server = (ROOT / a.server).resolve()
    out = (ROOT / a.out).resolve()
    if not server.is_relative_to(ROOT) or not out.is_relative_to(ROOT) or not server.is_dir():
        sys.exit('server and out must be inside the project')
    cmd = ['java', '@user_jvm_args.txt', '@libraries/net/neoforged/neoforge/21.1.268/win_args.txt', 'nogui']
    proc = subprocess.Popen(cmd, cwd=server, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == 'nt' else 0)
    lines = []
    lock = threading.Lock()

    def pump():
        for raw in iter(proc.stdout.readline, b''):
            with lock:
                lines.append(raw.decode('utf-8', 'replace').rstrip())

    threading.Thread(target=pump, daemon=True).start()

    def wait_for(pattern, seconds, start=0):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            with lock:
                for i in range(start, len(lines)):
                    if re.search(pattern, lines[i]):
                        return i
            if proc.poll() is not None:
                return -1
            time.sleep(0.25)
        return -1

    report = []
    try:
        done = wait_for(r'Done \(', a.boot_seconds)
        report.append(f'boot: {"Done" if done >= 0 else "NOT REACHED"}')
        if done >= 0:
            for c in a.commands:
                with lock:
                    mark = len(lines)
                proc.stdin.write((c + '\n').encode())
                proc.stdin.flush()
                time.sleep(a.reply_seconds)
                with lock:
                    reply = [l for l in lines[mark:] if ('[Server thread/INFO]' in l or 'ERROR' in l) and (not a.reply_filter or re.search(a.reply_filter, l))]
                report.append(f'> {c}')
                report += ['  ' + re.sub(r'^\[[^\]]*\] \[[^\]]*\] \[[^\]]*\]: ', '', l)[:300] for l in reply[:8]]
    finally:
        try:
            proc.stdin.write(b'stop\n')
            proc.stdin.flush()
        except OSError:
            pass
        try:
            proc.wait(timeout=a.grace_seconds)
            report.append('shutdown: graceful')
        except subprocess.TimeoutExpired:
            stop_tree(proc)
            report.append('shutdown: process tree killed after grace period')
    out.write_text('\n'.join(report) + '\n', encoding='utf-8')
    print('\n'.join(report))


if __name__ == '__main__':
    main()
