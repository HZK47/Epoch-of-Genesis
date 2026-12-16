"""Bounded boot-triage loop for the disposable root-local server (.tmp/prod-server).

Boots the server, reads the newest crash report, moves jars that fail to load into
.tmp/disabled-mods (never deleting them) and repeats up to --rounds times. Writes
.tmp/boot-triage.json describing every jar disabled and why. Never touches pack/.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
SRV = os.path.join(ROOT, '.tmp', 'prod-server')
MODS = os.path.join(SRV, 'mods')
OFF = os.path.join(ROOT, '.tmp', 'disabled-mods')
PROTECT = ('cdg_core', 'neoforge')


def mod_ids():
    ids = {}
    for j in glob.glob(os.path.join(MODS, '*.jar')):
        try:
            z = zipfile.ZipFile(j)
            for e in ('META-INF/neoforge.mods.toml', 'META-INF/mods.toml'):
                if e in z.namelist():
                    for m in re.finditer(r'modId\s*=\s*"([^"]+)"', z.read(e).decode('utf-8', 'replace')):
                        ids.setdefault(m.group(1), os.path.basename(j))
        except Exception:
            pass
    return ids


def newest_crash():
    c = sorted(glob.glob(os.path.join(SRV, 'crash-reports', '*.txt')), key=os.path.getmtime)
    return c[-1] if c else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rounds', type=int, default=8)
    ap.add_argument('--seconds', type=int, default=420)
    a = ap.parse_args()
    os.makedirs(OFF, exist_ok=True)
    log = []
    py = sys.executable
    for rnd in range(a.rounds):
        before = newest_crash()
        cmd = [py, '-B', os.path.join(ROOT, 'tools', 'agent', 'run_headless.py'), '--seconds', str(a.seconds),
               '--grace-seconds', '60', '--cwd', SRV, '--', 'java', '@user_jvm_args.txt',
               '@libraries/net/neoforged/neoforge/21.1.268/win_args.txt', 'nogui']
        subprocess.run(cmd, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=a.seconds + 200)
        crash = newest_crash()
        lat = open(os.path.join(SRV, 'logs', 'latest.log'), encoding='utf-8', errors='replace').read()
        if re.search(r'Done \([\d.,]+s\)!', lat):
            log.append({'round': rnd, 'result': 'BOOTED'})
            break
        text = open(crash, encoding='utf-8', errors='replace').read() if crash and crash != before else lat
        ids = mod_ids()
        victims = {}
        for m in re.finditer(r'File (\S+\.jar) is (?:a Fabric mod|for Minecraft Forge)', text):
            victims[os.path.basename(m.group(1).replace('\\', '/'))] = 'wrong loader'
        for m in re.finditer(r'\((\w+)\) (?:has failed to load correctly|encountered an error while dispatching)', text):
            if m.group(1) in ids and m.group(1) not in PROTECT:
                victims[ids[m.group(1)]] = 'failed to load'
        for m in re.finditer(r'(?:Critical injection failure|Attach error for|FAILED during|@Overwrite method)[^\n]*?from mod (\w+)', text):
            if m.group(1) in ids and m.group(1) not in PROTECT:
                victims.setdefault(ids[m.group(1)], 'mixin failure')
        for m in re.finditer(r'Mod (\w+) requires (\w+)', text):
            if m.group(1) in ids and m.group(1) not in PROTECT:
                victims[ids[m.group(1)]] = 'missing dependency ' + m.group(2)
        moved = {}
        for j, why in victims.items():
            p = os.path.join(MODS, j)
            if os.path.exists(p):
                shutil.move(p, os.path.join(OFF, j))
                moved[j] = why
        log.append({'round': rnd, 'result': 'FAILED', 'disabled': moved})
        json.dump(log, open(os.path.join(ROOT, '.tmp', 'boot-triage.json'), 'w'), indent=1)
        if not moved:
            break
    json.dump(log, open(os.path.join(ROOT, '.tmp', 'boot-triage.json'), 'w'), indent=1)


main()
