"""Install or verify the pinned Eclipse Java language server inside this checkout."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import sys
import tarfile
import time
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[2]
DEST = ROOT / '.tools' / 'jdtls-1.60.0'
CACHE = ROOT / '.tools' / 'downloads'
MANIFEST = Path(__file__).with_name('jdtls-files.sha256.json')
NAME = 'jdt-language-server-1.60.0-202606262232.tar.gz'
URL = 'https://download.eclipse.org/jdtls/milestones/1.60.0/' + NAME
SHA256 = 'e94c303d8198f977930803582738771fd18c52c5492878410bf222b1aa81ef1d'
MAX_ARCHIVE = 100 * 1024 * 1024
MAX_EXPANDED = 250 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def expected_files():
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    if manifest.get('archive_sha256') != SHA256 or len(manifest.get('files', {})) != 128:
        raise ValueError('Invalid pinned distribution manifest')
    return manifest['files']


def reparse(path):
    st = path.lstat()
    return path.is_symlink() or bool(getattr(st, 'st_file_attributes', 0) & 0x400)


def verify_install(target, files):
    if not target.is_dir() or reparse(target):
        return False, 'installation missing or unsafe'
    for name, expected in files.items():
        path = target.joinpath(*PurePosixPath(name).parts)
        for parent in (path, *path.parents):
            if parent == target:
                break
            if not parent.exists() or reparse(parent):
                return False, 'missing or unsafe: ' + name
        if not path.is_file() or sha(path.read_bytes()) != expected:
            return False, 'hash mismatch: ' + name
    for path in target.rglob('*'):
        rel = path.relative_to(target).as_posix()
        if reparse(path):
            return False, 'link or reparse point: ' + rel
        if path.is_file() and rel not in files and not rel.startswith('config_win/org.eclipse.'):
            return False, 'unexpected file: ' + rel
    return True, 'verified %d pinned files' % len(files)


def safe_members(archive):
    members = archive.getmembers()
    if len(members) > 2000:
        raise ValueError('archive has too many entries')
    seen, total = set(), 0
    for member in members:
        name = member.name
        path = PurePosixPath(name)
        if (path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name
                or not (member.isdir() or member.isfile())):
            raise ValueError('unsafe archive entry: ' + name)
        canonical = str(path).casefold()
        if canonical in seen:
            raise ValueError('duplicate archive entry: ' + name)
        seen.add(canonical)
        if member.isfile():
            total += member.size
            if member.size > MAX_ARCHIVE or total > MAX_EXPANDED:
                raise ValueError('archive expansion limit exceeded')
    return members


def extract_verified(data, target, files):
    if sha(data) != SHA256:
        raise ValueError('archive SHA-256 mismatch')
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
        members = safe_members(archive)
        archive_files = {str(PurePosixPath(m.name)) for m in members if m.isfile()}
        if archive_files != set(files):
            raise ValueError('archive files do not match distribution manifest')
        target.mkdir(parents=True, exist_ok=False)
        archive.extractall(target, members=members, filter='data')
    valid, reason = verify_install(target, files)
    if not valid:
        raise ValueError('extraction integrity failed: ' + reason)


def fetch(url, limit):
    for attempt in range(1, 3):
        try:
            deadline = time.monotonic() + 120
            with urllib.request.urlopen(url, timeout=30) as response:
                chunks, size = [], 0
                while True:
                    if time.monotonic() > deadline:
                        raise TimeoutError('download exceeded total deadline')
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        return b''.join(chunks)
                    size += len(chunk)
                    if size > limit:
                        raise ValueError('download exceeds size limit')
                    chunks.append(chunk)
        except (OSError, TimeoutError, ValueError) as exc:
            print('Attempt %d/2 failed: %s' % (attempt, exc), file=sys.stderr)
    raise RuntimeError('Unable to retrieve ' + url)


def archive_bytes():
    DEST.parent.mkdir(parents=True, exist_ok=True)
    if reparse(DEST.parent):
        raise ValueError('refusing project tools directory reparse point')
    CACHE.mkdir(parents=True, exist_ok=True)
    if reparse(CACHE):
        raise ValueError('refusing download cache reparse point')
    cached = CACHE / NAME
    if cached.is_file() and not reparse(cached):
        data = cached.read_bytes() if cached.stat().st_size <= MAX_ARCHIVE else b''
        if sha(data) == SHA256:
            print('Using verified project-local archive cache')
            return data
        print('Cached archive failed verification; downloading replacement', file=sys.stderr)
    sidecar = fetch(URL + '.sha256', 4096).decode('ascii').strip()
    match = re.fullmatch(r'([0-9a-fA-F]{64})(?:\s+\*?[^\r\n]+)?', sidecar)
    if not match or match.group(1).lower() != SHA256:
        raise ValueError('publisher checksum differs from pinned SHA-256')
    data = fetch(URL, MAX_ARCHIVE)
    if sha(data) != SHA256:
        raise ValueError('downloaded archive SHA-256 mismatch')
    temp = CACHE / (NAME + '.' + uuid.uuid4().hex + '.tmp')
    temp.write_bytes(data)
    os.replace(temp, cached)
    return data


def install():
    files = expected_files()
    valid, detail = verify_install(DEST, files)
    if valid:
        print('JDT LS 1.60.0:', detail, '(no download)')
        return
    print('JDT LS repair required:', detail)
    data = archive_bytes()
    staging = DEST.parent / ('.jdtls-1.60.0-staging-' + uuid.uuid4().hex)
    backup = DEST.parent / ('.jdtls-1.60.0-previous-' + uuid.uuid4().hex)
    try:
        extract_verified(data, staging, files)
        had_existing = DEST.exists()
        if had_existing:
            if reparse(DEST):
                raise ValueError('refusing to replace installation reparse point')
            DEST.rename(backup)
        try:
            staging.rename(DEST)
        except BaseException:
            if had_existing:
                backup.rename(DEST)
            raise
        print('JDT LS 1.60.0 installed and verified:', DEST)
        if had_existing:
            print('Previous installation preserved:', backup)
    finally:
        if staging.exists():
            shutil.rmtree(staging)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify', action='store_true', help='verify locally without downloading or repairing')
    args = parser.parse_args()
    if args.verify:
        valid, detail = verify_install(DEST, expected_files())
        print(('PASS: ' if valid else 'FAIL: ') + detail)
        return 0 if valid else 1
    install()
    return 0


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (OSError, ValueError, RuntimeError, tarfile.TarError) as exc:
        print('JDT LS setup failed:', exc, file=sys.stderr)
        raise SystemExit(1)