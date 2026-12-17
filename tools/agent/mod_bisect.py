"""Bisect which mod (with the always-on roots) triggers a log signature, on the disposable server.

Each probe copies a dependency-closed subset from --src into --dst, boots with server_commands.py
(bounded), and looks for --signature in the server log. Outcomes: HIT (signature), CLEAN (Done, no
signature) or OTHER (boot failed differently; inconclusive). Stops on the first inconclusive step.
Writes the trail to --out. Nothing is moved or deleted outside --dst.
"""
import json
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from mod_subset import index
from run_bounded import ROOT


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--src', default='.tmp/prod-server/mods-full')
    ap.add_argument('--dst', default='.tmp/prod-server/mods')
    ap.add_argument('--log', default='.tmp/prod-server/logs/latest.log')
    ap.add_argument('--signature', required=True)
    ap.add_argument('--always', nargs='+', required=True)
    ap.add_argument('--mode', choices=['split', 'remove'], default='split', help='remove = ddmin: drop chunks while the signature still appears')
    ap.add_argument('--always-files', nargs='*', default=[], help='filename globs always copied')
    ap.add_argument('--exclude', nargs='*', default=[])
    ap.add_argument('--boot-seconds', type=int, default=480)
    ap.add_argument('--out', default='.tmp/bisect.txt')
    a = ap.parse_args()
    src, dst, log, out = (ROOT / a.src, ROOT / a.dst, ROOT / a.log, ROOT / a.out)
    ids = index(src)
    cands = sorted(m for m in ids if m not in set(a.always) | set(a.exclude))
    trail = []

    def closure(roots):
        seen, todo, jars = set(), list(roots), set()
        while todo:
            m = todo.pop()
            if m in seen or m not in ids:
                continue
            seen.add(m)
            jars.add(ids[m][0])
            todo += ids[m][1]
        return jars

    def probe(roots):
        for f in dst.glob('*.jar'):
            f.unlink()
        jars = closure(list(a.always) + list(roots))
        for j in jars:
            shutil.copy2(j, dst / j.name)
        for pat in a.always_files:  # language providers have no mod id in the index
            for j in src.glob(pat):
                shutil.copy2(j, dst / j.name)
        subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('server_commands.py')), '--boot-seconds',
                        str(a.boot_seconds), '--out', '.tmp/bisect-last.txt', 'cdg era get'],
                       cwd=Path(__file__).parent, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       timeout=a.boot_seconds + 200)
        text = log.read_text(encoding='utf-8', errors='replace')
        if a.signature in text:
            res = 'HIT'
        elif 'Done (' in text:
            res = 'CLEAN'
        else:
            res = 'OTHER'
        trail.append(f'{res}: {len(roots)} candidate roots, {len(jars)} jars')
        out.write_text('\n'.join(trail) + '\n', encoding='utf-8')
        return res

    if a.mode == 'remove':
        state = ROOT / '.tmp/ddmin-state.json'
        cur = json.loads(state.read_text())['cur'] if state.exists() else cands
        n = 2
        while len(cur) > 1:
            size = max(1, len(cur) // n)
            removed = False
            for i in range(0, len(cur), size):
                rest = cur[:i] + cur[i + size:]
                if probe(rest) == 'HIT':
                    cur, removed = rest, True
                    n = max(n - 1, 2)
                    state.write_text(json.dumps({'cur': cur}), encoding='utf-8')
                    break
            if not removed:
                if size == 1:
                    break
                n = min(len(cur), n * 2)
        trail.append(f'ddmin: {len(cur)} roots still needed: ' + ', '.join(cur[:40]))
        out.write_text('\n'.join(trail) + '\n', encoding='utf-8')
        print('\n'.join(trail))
        return

    cur = cands
    while len(cur) > 1:
        half = len(cur) // 2
        left, right = cur[:half], cur[half:]
        r = probe(left)
        if r == 'HIT':
            cur = left
            continue
        if r == 'OTHER':
            trail.append('inconclusive (left half failed differently); stop')
            break
        r = probe(right)
        if r == 'HIT':
            cur = right
            continue
        trail.append('neither half alone triggers it (needs mods from both, or CLEAN/OTHER); stop')
        break
    trail.append('remaining candidates: ' + ', '.join(cur[:20]) + (' ...' if len(cur) > 20 else ''))
    out.write_text('\n'.join(trail) + '\n', encoding='utf-8')
    print('\n'.join(trail))


if __name__ == '__main__':
    main()
