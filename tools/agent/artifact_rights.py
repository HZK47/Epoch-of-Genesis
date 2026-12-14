"""Project-local artifact content hold, including known same-byte aliases."""
from __future__ import annotations
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
POLICY_PATH = ROOT / 'docs/research/artifact-rights-hold.json'
BACKLOG_PATH = ROOT / 'docs/research/artifact-acquisition-backlog.jsonl'
CATALOG_PATH = ROOT / 'docs/research/artifact-catalog.jsonl'
MAX_CATALOG_BYTES = 64 * 1024 * 1024
MAX_CATALOG_ROWS = 10000
MAX_BACKLOG_BYTES = 32 * 1024 * 1024
MAX_BACKLOG_ROWS = 10_000
ID = re.compile(r'^(manifest|excluded|reserve):[0-9]{6}$')
SHA = re.compile(r'^[0-9a-f]{64}$')


class RightsHoldError(ValueError):
    """Artifact content must not be read pending review."""


def unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError('duplicate rights-hold policy key')
        obj[key] = value
    return obj


def load_policy(catalog_rows=()):
    """Load validated policy and derive hashes of all held IDs in supplied rows."""
    try:
        obj = json.loads(POLICY_PATH.read_text(encoding='utf-8'), object_pairs_hook=unique_pairs)
        if not isinstance(obj, dict) or obj.get('schema') != 'eog-artifact-rights-hold/v1':
            raise ValueError('unsupported policy schema')
        ids, hashes = obj.get('record_ids'), obj.get('sha256')
        if (not isinstance(ids, list) or not ids or len(set(ids)) != len(ids) or
                any(not isinstance(x, str) or not ID.fullmatch(x) for x in ids)):
            raise ValueError('invalid rights-held record IDs')
        if (not isinstance(hashes, list) or len(set(hashes)) != len(hashes) or
                any(not isinstance(x, str) or not SHA.fullmatch(x) for x in hashes)):
            raise ValueError('invalid rights-held SHA-256 values')
        if not isinstance(obj.get('reason'), str) or not obj['reason'].strip():
            raise ValueError('missing rights-hold reason')
        ids = frozenset(ids)
        hashes = set(hashes)
        for row in catalog_rows:
            if not isinstance(row, dict) or not isinstance(row.get('record_id'), str):
                raise ValueError('invalid candidate identity in policy input')
            if row['record_id'] in ids:
                sha = row.get('sha256')
                if not isinstance(sha, str) or not SHA.fullmatch(sha):
                    raise ValueError('held candidate lacks valid SHA-256')
                hashes.add(sha)
        return {'record_ids': ids, 'sha256': frozenset(hashes), 'reason': obj['reason']}
    except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
        raise ValueError('Rights-hold policy unavailable or invalid: ' + str(exc)) from exc


def load_policy_with_backlog(catalog_rows=()):
    """Include held IDs in the acquisition backlog when deriving hash aliases.

    Backlog rows are inputs to the policy only; callers must not treat them as
    catalogued candidates or open their artifacts. Missing or malformed backlog
    data fails closed, including a missing digest for a held ID.
    """
    try:
        if BACKLOG_PATH.stat().st_size > MAX_BACKLOG_BYTES:
            raise ValueError('backlog byte limit exceeded')
        raw = BACKLOG_PATH.read_bytes()
        if len(raw) > MAX_BACKLOG_BYTES:
            raise ValueError('backlog byte limit exceeded')
        backlog = []
        for line in raw.decode('utf-8-sig').splitlines():
            if not line.strip():
                continue
            row = json.loads(line, object_pairs_hook=unique_pairs,
                             parse_constant=lambda value: (_ for _ in ()).throw(ValueError('non-finite JSON number')))
            if not isinstance(row, dict) or not isinstance(row.get('record_id'), str):
                raise ValueError('invalid backlog candidate identity')
            backlog.append(row)
            if len(backlog) > MAX_BACKLOG_ROWS:
                raise ValueError('backlog row limit exceeded')
        return load_policy(list(catalog_rows) + backlog)
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise ValueError('Rights backlog unavailable or invalid: ' + str(exc)) from exc


def load_current_policy():
    """Include held-ID hashes in both project catalog and backlog; fail closed."""
    try:
        if CATALOG_PATH.stat().st_size > MAX_CATALOG_BYTES:
            raise ValueError('catalog byte limit exceeded')
        raw = CATALOG_PATH.read_bytes()
        if len(raw) > MAX_CATALOG_BYTES:
            raise ValueError('catalog byte limit exceeded')
        rows = []
        for line in raw.decode('utf-8-sig').splitlines():
            if not line.strip():
                continue
            row = json.loads(line, object_pairs_hook=unique_pairs,
                             parse_constant=lambda value: (_ for _ in ()).throw(ValueError('non-finite JSON number')))
            if not isinstance(row, dict) or not isinstance(row.get('record_id'), str):
                raise ValueError('invalid catalog candidate identity')
            rows.append(row)
            if len(rows) > MAX_CATALOG_ROWS:
                raise ValueError('catalog row limit exceeded')
        return load_policy_with_backlog(rows)
    except (OSError, UnicodeError, ValueError, TypeError) as exc:
        raise ValueError('Rights catalog unavailable or invalid: ' + str(exc)) from exc


def backlog_fingerprint(path):
    """Bounded canonical hash for comparing cross-worktree backlog inputs."""
    import hashlib
    path = Path(path)
    if path.stat().st_size > MAX_BACKLOG_BYTES:
        raise ValueError('Rights backlog byte limit exceeded')
    raw = path.read_bytes()
    if len(raw) > MAX_BACKLOG_BYTES:
        raise ValueError('Rights backlog byte limit exceeded')
    return hashlib.sha256(raw.replace(b'\r\n', b'\n')).hexdigest()


def is_held(row, policy):
    if not isinstance(row, dict) or not isinstance(row.get('record_id'), str):
        raise ValueError('candidate record identity is required for rights check')
    sha = row.get('sha256')
    if not isinstance(sha, str) or not SHA.fullmatch(sha):
        raise ValueError('valid candidate SHA-256 is required for rights check')
    return row['record_id'] in policy['record_ids'] or sha in policy['sha256']


def assert_allowed(row, policy):
    if is_held(row, policy):
        raise RightsHoldError('rights review hold for ' + row['record_id'] + '; artifact content not inspected')


def held_refs(rows, policy):
    return sorted(({'record_id': r['record_id'], 'sha256': r['sha256']} for r in rows if is_held(r, policy)),
                  key=lambda r: (r['record_id'], r['sha256']))


def assert_named_path_allowed(value, policy=None):
    """Guard canonical cache names without opening content; row checks remain authoritative."""
    policy = policy if policy is not None else load_policy_with_backlog()
    name = str(value).replace('\\', '/').rsplit('/', 1)[-1]
    stem = name.rsplit('.', 1)[0].lower()
    parts = stem.split('--')
    id_part = parts[0].replace('-', ':', 1)
    if id_part in policy['record_ids'] or any(part in policy['sha256'] for part in parts[1:]):
        raise RightsHoldError('rights review hold for canonical artifact path; content not inspected')
