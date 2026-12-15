"""Install the pinned, project-local Packwiz build tool. Windows x64 only."""
import argparse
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
import uuid
import zipfile
from pathlib import PurePosixPath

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

MAX_DOWNLOAD_BYTES = 200 * 1024 * 1024
DOWNLOAD_SECONDS = 180
MAX_GO_ENTRIES = 100_000
MAX_GO_UNPACKED = 1024 * 1024 * 1024

def reparse(path):
    try: st = path.lstat()
    except FileNotFoundError: return False
    return path.is_symlink() or bool(getattr(st, 'st_file_attributes', 0) & 0x400)

def require_safe_project_path(path):
    # Never follow junctions/symlinks while repairing project-local tools.
    if not path.resolve(strict=False).is_relative_to(ROOT.resolve(strict=True)):
        raise ValueError('Tool path is outside project')
    for part in (path, *path.parents):
        if part == ROOT: break
        if reparse(part): raise ValueError('Refusing tool path reparse point: ' + str(part))

def download(url, output, expected):
    require_safe_project_path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists() and digest(output) == expected:
        print('Using verified cached archive:', output)
        return
    for attempt in range(2):
        temp = output.with_name(output.name + '.' + uuid.uuid4().hex + '.partial')
        backup = None
        created = False
        try:
            deadline = time.monotonic() + DOWNLOAD_SECONDS
            with temp.open('xb') as f:
                created = True
                with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'EOG-bootstrap'}), timeout=20) as r:
                    total = 0
                    while True:
                        if time.monotonic() >= deadline: raise TimeoutError('Download deadline exceeded')
                        block = r.read(65536)
                        if time.monotonic() >= deadline: raise TimeoutError('Download deadline exceeded')
                        if not block: break
                        total += len(block)
                        if total > MAX_DOWNLOAD_BYTES: raise ValueError('Download exceeds size limit')
                        f.write(block)
            if digest(temp) != expected: raise ValueError('SHA-256 mismatch for ' + url)
            require_safe_project_path(output)
            if output.exists():
                backup=output.with_name(output.name + '.previous-' + uuid.uuid4().hex)
                output.rename(backup)
            try: temp.rename(output)
            except BaseException:
                if backup is not None: backup.rename(output)
                raise
            if backup is not None: print('Previous cached archive preserved:', backup)
            return
        except Exception:
            if created: temp.unlink(missing_ok=True)
            if attempt == 1: raise
            time.sleep(2)

def go_entries(z):
    seen=set(); total=0; infos=z.infolist()
    if len(infos)>MAX_GO_ENTRIES: raise ValueError('Go archive entry limit exceeded')
    for item in infos:
        name=item.filename; path=PurePosixPath(name)
        if ('\\' in name or ':' in name or path.is_absolute() or '..' in path.parts or not path.parts
                or path.parts[0]!='go' or stat.S_ISLNK(item.external_attr >> 16)):
            raise ValueError('Unsafe Go archive member: ' + name)
        key=name.rstrip('/').casefold()
        if key in seen: raise ValueError('Duplicate Go archive member: ' + name)
        seen.add(key); total += item.file_size
        if total>MAX_GO_UNPACKED: raise ValueError('Go archive expansion limit exceeded')
    return infos

def verify_go(archive, go_dir):
    require_safe_project_path(go_dir)
    if not go_dir.is_dir(): return False
    with zipfile.ZipFile(archive) as z:
        entries=go_entries(z)
        if not any(i.filename=='go/bin/go.exe' and not i.is_dir() for i in entries):
            raise ValueError('Go archive missing executable')
        for info in entries:
            if info.is_dir(): continue
            target=go_dir.joinpath(*PurePosixPath(info.filename).parts[1:])
            require_safe_project_path(target)
            if not target.is_file() or target.stat().st_size != info.file_size: return False
            with z.open(info) as a, target.open('rb') as b:
                if hashlib.file_digest(a,'sha256').digest()!=hashlib.file_digest(b,'sha256').digest(): return False
    return True

def ensure_go(archive):
    dest=TOOLS/'go'; require_safe_project_path(dest)
    if verify_go(archive,dest):
        print('Go distribution matches every pinned archive file.')
        return
    stage=TOOLS/('.go-stage-'+uuid.uuid4().hex)
    stage.mkdir(exist_ok=False)
    try:
        with zipfile.ZipFile(archive) as z:
            entries=go_entries(z); z.extractall(stage,members=entries)
        staged_go=stage/'go'
        if not verify_go(archive,staged_go): raise ValueError('Staged Go verification failed')
        require_safe_project_path(dest)
        backup=None
        if dest.exists():
            backup=TOOLS/('.go-previous-'+uuid.uuid4().hex)
            dest.rename(backup)
        try: staged_go.rename(dest)
        except BaseException:
            if backup is not None: backup.rename(dest)
            raise
        if backup is not None: print('Previous Go installation preserved:', backup)
    finally:
        # Delete only an empty staging directory; preserve failed data for inspection.
        try: stage.rmdir()
        except OSError: print('Go repair staging preserved:', stage)


def run_build(args, env, timeout=600):
    proc = subprocess.Popen(args, env=env, cwd=ROOT, stdin=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        code = proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        subprocess.run(['taskkill', '/PID', str(proc.pid), '/T', '/F'], timeout=15,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if proc.poll() is None: proc.kill()
        proc.wait(timeout=10)
        raise RuntimeError('Setup child exceeded %d seconds' % timeout)
    if code: raise subprocess.CalledProcessError(code,args)

def ensure_python(selected, env):
    vpython = selected if selected is not None else TOOLS / 'venv/Scripts/python.exe'
    if not vpython.exists():
        subprocess.run([sys.executable, '-m', 'venv', str(TOOLS / 'venv')], env=env, cwd=ROOT, timeout=120, check=True)
    probe = [str(vpython), '-c', "import nbtlib,numpy; assert numpy.__version__ == '2.2.6'; assert nbtlib.__version__ == '2.0.4'; nbtlib.parse_nbt('{value:1b}')"]
    if subprocess.run(probe, env=env, cwd=ROOT, timeout=30, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
        if selected is not None:
            raise RuntimeError('Selected Python dependencies failed; use side-by-side Repair and Verify')
        wheels = []
        for key in ('numpy', 'nbtlib'):
            item=LOCK[key]; wheel=TOOLS/'downloads'/item['filename']
            download(item['url'],wheel,item['sha256']); wheels.append(str(wheel))
        subprocess.run([str(vpython),'-m','pip','install','--no-index','--no-deps','--no-cache-dir','--force-reinstall',*wheels],env=env,cwd=ROOT,timeout=120,check=True)
    subprocess.run(probe,env=env,cwd=ROOT,timeout=30,check=True)
    print('SNBT parser ready:', vpython)
    return vpython

def build_packwiz_wrapper(go_env):
    """Build the local, shell-free launcher from project source using local Go."""
    source = ROOT / 'tools/toolchain/packwiz-wrapper.go'
    directory = TOOLS / 'wrappers'
    output = directory / 'packwiz.exe'
    temporary = directory / ('packwiz-' + uuid.uuid4().hex + '.tmp.exe')
    for path in (GO, source, directory, output, temporary): require_safe_project_path(path)
    directory.mkdir(parents=True, exist_ok=True)
    local_env = go_env.copy()
    local_env.update({'GOPROXY': 'off', 'GOSUMDB': 'off', 'GOWORK': 'off', 'GO111MODULE': 'off'})
    try:
        run_build([str(GO), 'build', '-o', str(temporary), str(source)], local_env, timeout=120)
        require_safe_project_path(output); require_safe_project_path(temporary)
        os.replace(temporary, output)
    finally:
        temporary.unlink(missing_ok=True)
    return output
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--python-tag')
    args = parser.parse_args()
    selected = None
    if args.python_tag is not None:
        from selected_python import select
        selected = select(ROOT, args.python_tag)
    if sys.platform != 'win32' or os.environ.get('PROCESSOR_ARCHITECTURE') != 'AMD64':
        raise SystemExit('This installer currently supports Windows x64 only.')
    go = LOCK['go']
    archive = TOOLS / 'downloads' / go['archive']
    require_safe_project_path(archive)
    download(go['url'], archive, go['sha256'])
    ensure_go(archive)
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
    build_packwiz_wrapper(go_env)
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
    vpython = ensure_python(selected, env)
    # The installer verifies the pinned publisher checksum and every installed
    # file, and safely preserves a prior installation during repair.
    run_build([str(vpython), str(ROOT/'tools/claude-jdtls-plugin/install_jdtls.py')], env, timeout=300)
    print('Pinned JDT language server verified or repaired.')

if __name__ == '__main__':
    main()
