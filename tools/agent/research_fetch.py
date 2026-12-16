"""Fetch one explicitly identified research candidate; never install or execute it."""
from __future__ import annotations
import argparse, csv, hashlib, json, os, re, tempfile, time, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIMIT = 128 * 1024 * 1024
LIMIT = 512 * 1024 * 1024


def https_url(url):
    if not isinstance(url, str):
        raise ValueError('URL must be text')
    p = urlsplit(url)
    if p.scheme != 'https' or not p.hostname or p.username or p.password or p.query or p.fragment:
        raise ValueError('URL must be HTTPS without credentials, query, or fragment')
    return url


def check_spec(spec, root):
    for key in ('record_id', 'name', 'version', 'url', 'sha256', 'checksum_source', 'scope'):
        if not isinstance(spec.get(key), str) or not spec[key].strip():
            raise ValueError('Missing or empty field: ' + key)
    if not re.fullmatch(r'(manifest|excluded|reserve):\d{6}', spec['record_id']):
        raise ValueError('Invalid record ID')
    if not re.fullmatch(r'[0-9a-f]{64}', spec['sha256']):
        raise ValueError('Expected lowercase SHA-256 hex')
    https_url(spec['url']); https_url(spec['checksum_source'])
    group, number = spec['record_id'].split(':')
    files = {'manifest': 'mod_manifest.csv', 'excluded': 'mods_excluded.csv', 'reserve': 'mods_reserve.csv'}
    ordinal = int(number)
    if ordinal < 1:
        raise ValueError('Invalid record ID')
    with (root / 'docs/spec/csv' / files[group]).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or len(reader.fieldnames) != len(set(reader.fieldnames)) or 'Mod' not in reader.fieldnames:
            raise ValueError('Invalid source list')
        record = next((row for index, row in enumerate(reader, 1) if index == ordinal), None)
    if record is None or record.get('Mod') != spec['name']:
        raise ValueError('Identity does not match source list')
    known=[]
    for name in ('artifact-catalog.jsonl','artifact-acquisition-backlog.jsonl'):
        with (root/'docs/research'/name).open(encoding='utf-8') as handle:
            known.extend(json.loads(line) for line in handle if line.strip())
    policy=artifact_rights.load_policy(known+[spec])
    artifact_rights.assert_allowed(spec,policy)


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urlsplit(newurl)
        if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password:
            raise ValueError('Unsafe redirect')
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def sha_file(path):
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(spec, root=ROOT, opener=None, max_bytes=DEFAULT_LIMIT, timeout=20, deadline_seconds=120):
    root = root.resolve(); check_spec(spec, root)
    if not 1 <= max_bytes <= LIMIT or not 1 <= timeout <= 30 or not 1 <= deadline_seconds <= 180:
        raise ValueError('Invalid size or time limit')
    cache = (root / '.cache/mod-research/artifacts').resolve()
    if not cache.is_relative_to(root): raise ValueError('Cache escapes project')
    cache.mkdir(parents=True, exist_ok=True)
    safe_id = spec['record_id'].replace(':', '-')
    dest = cache / (safe_id + '--' + spec['sha256'] + '.jar')
    receipt_path = dest.with_suffix('.json')
    if dest.is_symlink() or receipt_path.is_symlink(): raise ValueError('Refusing symlink cache entry')
    if dest.exists():
        if not dest.is_file() or dest.stat().st_size > max_bytes or sha_file(dest) != spec['sha256'] or not zipfile.is_zipfile(dest):
            raise ValueError('Existing cached file is invalid; refusing to replace it')
        if not receipt_path.is_file(): raise ValueError('Existing cached file has no provenance receipt')
        previous = json.loads(receipt_path.read_text(encoding='utf-8'))
        for old_key, new_key in (('record_id','record_id'), ('name','name'), ('version','version'),
                                 ('source_url','url'), ('checksum_source','checksum_source'), ('sha256','sha256')):
            if previous.get(old_key) != spec[new_key]:
                raise ValueError('Existing provenance differs; refusing to overwrite it')
        return dict(previous, reused=True)
    else:
        reused = False
        fd, temp_name = tempfile.mkstemp(prefix='.download-', suffix='.part', dir=cache)
        temp = Path(temp_name)
        try:
            deadline = time.monotonic() + deadline_seconds
            request = urllib.request.Request(spec['url'], headers={'User-Agent':'EOG-Research/1.0'})
            client = opener or urllib.request.build_opener(SafeRedirect())
            with os.fdopen(fd, 'wb') as out, client.open(request, timeout=timeout) as response:
                if urlsplit(response.geturl()).scheme != 'https': raise ValueError('Unsafe final URL')
                total = 0; digest = hashlib.sha256()
                while True:
                    if time.monotonic() > deadline: raise TimeoutError('Overall download deadline exceeded')
                    block = response.read(min(1024*1024, max_bytes + 1 - total))
                    if not block: break
                    total += len(block)
                    if total > max_bytes: raise ValueError('Download exceeds size limit')
                    digest.update(block); out.write(block)
                if digest.hexdigest() != spec['sha256']: raise ValueError('Downloaded SHA-256 mismatch')
            if not zipfile.is_zipfile(temp): raise ValueError('Downloaded artifact is not a ZIP/JAR')
            os.replace(temp, dest)
        finally:
            if temp.exists(): temp.unlink()
    receipt = {'record_id':spec['record_id'],'name':spec['name'],'version':spec['version'],
               'source_url':spec['url'],'checksum_source':spec['checksum_source'], 'sha256':spec['sha256'],
               'size_bytes':dest.stat().st_size,'path':dest.relative_to(root).as_posix(), 'scope':spec['scope'],
               'observed_at':datetime.now(timezone.utc).isoformat(timespec='seconds'),
               'checksum_note':'Expected digest was supplied by the operator; this tool did not independently authenticate the checksum source.',
               'reused':reused}
    fd, temp_name = tempfile.mkstemp(prefix='.receipt-', suffix='.tmp', dir=cache)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as out: json.dump(receipt, out, indent=2); out.write('\n')
        os.replace(temp_name, receipt_path)
    finally:
        if os.path.exists(temp_name): os.unlink(temp_name)
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, help='Project-local JSON file with exact identity, URL and verified SHA-256')
    parser.add_argument('--max-bytes',type=int,default=DEFAULT_LIMIT, help='Explicit byte limit; default 128 MiB, maximum 512 MiB')
    args=parser.parse_args(); source=Path(args.input).resolve()
    if not source.is_relative_to(ROOT) or not source.is_file(): parser.error('Input must be a project-local JSON file')
    try:
        with source.open(encoding='utf-8') as handle: spec=json.load(handle)
        print(json.dumps(fetch(spec, max_bytes=args.max_bytes), ensure_ascii=True))
    except (ValueError,OSError,TimeoutError,KeyError) as e: parser.exit(1, 'Research fetch failed: '+str(e)+'\n')

if __name__ == '__main__': main()
