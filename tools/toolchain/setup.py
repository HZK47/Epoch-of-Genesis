"""Install the pinned, project-local Packwiz build tool. Windows x64 only."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[2]
LOCK = json.loads((ROOT / 'tools/toolchain/lock.json').read_text(encoding='utf-8'))
TOOLS = ROOT / '.tools'
GO = TOOLS / 'go/bin/go.exe'
PACKWIZ = TOOLS / 'bin/packwiz.exe'

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()

def download(url, output, expected):
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and digest(output) == expected:
        print('Using verified cached archive:', output)
        return
    temp = output.with_name(output.name + '.partial')
    for attempt in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'EOG-bootstrap'}), timeout=60) as r, temp.open('wb') as f:
                shutil.copyfileobj(r, f, 1024 * 1024)
            if digest(temp) != expected:
                raise ValueError('SHA-256 mismatch for ' + url)
            temp.replace(output)
            return
        except Exception:
            temp.unlink(missing_ok=True)
            if attempt == 1:
                raise
            time.sleep(2)

def extract_go(archive):
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            path = Path(item.filename)
            if path.is_absolute() or '..' in path.parts or not path.parts or path.parts[0] != 'go' or ':' in item.filename or stat.S_ISLNK(item.external_attr >> 16):
                raise ValueError('Unsafe archive member: ' + item.filename)
        z.extractall(TOOLS)

def run_build(args, env):
    proc = subprocess.Popen(args, env=env, cwd=ROOT, stdin=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        code = proc.wait(timeout=600)
    except subprocess.TimeoutExpired:
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], timeout=15,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if proc.poll() is None: proc.kill()
        proc.wait(timeout=10)
        raise RuntimeError('Packwiz build exceeded 600 seconds')
    if code: raise subprocess.CalledProcessError(code,args)

def main():
    if sys.platform != 'win32' or os.environ.get('PROCESSOR_ARCHITECTURE') != 'AMD64':
        raise SystemExit('This installer currently supports Windows x64 only.')
    go = LOCK['go']
    archive = TOOLS / 'downloads' / go['archive']
    if not GO.exists():
        download(go['url'], archive, go['sha256'])
        extract_go(archive)
    env = os.environ.copy()
    env.update({'GOPATH': str(TOOLS / 'gopath'), 'GOMODCACHE': str(TOOLS / 'gomodcache'), 'GOCACHE': str(TOOLS / 'gocache'), 'GOBIN': str(TOOLS / 'bin'), 'GOTOOLCHAIN':'local', 'GOENV':'off', 'PIP_CONFIG_FILE':os.devnull, 'PIP_NO_INPUT':'1', 'PIP_DISABLE_PIP_VERSION_CHECK':'1', 'TEMP':str(ROOT / '.tmp'), 'TMP':str(ROOT / '.tmp')})
    Path(env['TEMP']).mkdir(exist_ok=True)
    Path(env['GOBIN']).mkdir(parents=True,exist_ok=True)
    # Go uses APPDATA for Windows telemetry, independently of GOTELEMETRY.
    # Scope this override only to Go processes; preserve credentials for all others.
    go_env = env.copy()
    go_env['APPDATA'] = str(TOOLS / 'go-appdata')
    Path(go_env['APPDATA']).mkdir(parents=True, exist_ok=True)
    version = subprocess.run([str(GO), 'version'], env=go_env, text=True, capture_output=True, timeout=20, check=True).stdout.strip()
    if go['version'] not in version:
        raise RuntimeError('Unexpected Go version: ' + version)
    print(version, flush=True)
    expected = LOCK['packwiz']['commit']
    usable = False
    if PACKWIZ.exists():
        probe = subprocess.run([str(GO), 'version', '-m', str(PACKWIZ)], env=go_env, text=True, capture_output=True, timeout=20)
        usable = expected[:12] in probe.stdout
    if not usable:
        print('Building pinned Packwiz; Go verifies module sums.', flush=True)
        run_build([str(GO), 'install', 'github.com/packwiz/packwiz@' + expected], go_env)
    subprocess.run([str(PACKWIZ), '--help'], env=env, cwd=ROOT, timeout=20, check=True, stdout=subprocess.DEVNULL)
    for item in ('packwiz_installer_bootstrap', 'packwiz_installer'):
        installer = LOCK[item]
        download(installer['url'], TOOLS / 'bin' / installer['filename'], installer['sha256'])
    print('Packwiz ready:', PACKWIZ)
    if sys.version_info[:2] != (3, 13):
        raise RuntimeError('The pinned Windows NumPy wheel requires CPython 3.13; use Python 3.13 to run setup.')
    vpython = TOOLS / 'venv/Scripts/python.exe'
    if not vpython.exists():
        subprocess.run([sys.executable, '-m', 'venv', str(TOOLS / 'venv')], env=env, cwd=ROOT, timeout=120, check=True)
    probe = [str(vpython), '-c', "import nbtlib,numpy; assert numpy.__version__ == '2.2.6'; assert nbtlib.__version__ == '2.0.4'; nbtlib.parse_nbt('{value:1b}')"]
    if subprocess.run(probe, env=env, cwd=ROOT, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        wheels = []
        for key in ('numpy', 'nbtlib'):
            item=LOCK[key]; wheel=TOOLS/'downloads'/item['filename']
            download(item['url'],wheel,item['sha256']); wheels.append(str(wheel))
        subprocess.run([str(vpython),'-m','pip','install','--no-index','--no-deps','--no-cache-dir','--force-reinstall',*wheels],env=env,cwd=ROOT,timeout=120,check=True)
    subprocess.run(probe,env=env,cwd=ROOT,timeout=30,check=True)
    print('SNBT parser ready:', vpython)

if __name__ == '__main__':
    main()
