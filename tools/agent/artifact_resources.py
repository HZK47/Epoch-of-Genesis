"""Find same-path resource evidence across isolated JAR candidates, without extraction."""
from __future__ import annotations
import argparse
from collections import defaultdict
import hashlib
from itertools import groupby
import json
import lzma
from pathlib import Path
import sqlite3
import tempfile
import sys
import zipfile
import zlib
import jar_audit
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
OUTPUT = ROOT / 'docs/research/artifact-resource-overlaps.jsonl'
MAX_RESOURCE_BYTES = 8 * 1024 * 1024
MAX_TOTAL_BYTES = 704 * 1024 * 1024
MAX_CATALOG_ARTIFACTS = 10_000
# Bounded archive work and a project-local temporary candidate index.
MAX_INDEXED_ENTRIES = 4_000_000
MAX_INDEX_DB_BYTES = 2 * 1024 * 1024 * 1024
MAX_READ_ATTEMPTS = 100_000
ARCHIVE_ERRORS = (ValueError, OSError, zipfile.BadZipFile, NotImplementedError, RuntimeError,
                  EOFError, zlib.error, lzma.LZMAError, KeyError)


def _hash_open(handle):
    digest = hashlib.sha256()
    for block in iter(lambda: handle.read(1024 * 1024), b''):
        digest.update(block)
    handle.seek(0)
    return digest.hexdigest()


def _inspect_content(entry, name, data):
    entry['resource_sha256'] = hashlib.sha256(data).hexdigest()
    entry['evidence_status'] = 'hashed'
    parts = name.split('/')
    if len(parts) > 3 and parts[0] == 'data' and parts[2] in ('tags', 'data_maps') and name.endswith('.json'):
        try:
            parsed = json.loads(data.decode('utf-8-sig'))
            if not isinstance(parsed, dict):
                entry['evidence_status'] = 'hashed_json_shape_unknown'
            else:
                replace = parsed.get('replace', False)
                values = parsed.get('values')
                if not isinstance(replace, bool):
                    entry['evidence_status'] = 'hashed_json_shape_unknown'
                elif parts[2] == 'tags':
                    if values is not None and not isinstance(values, list):
                        entry['evidence_status'] = 'hashed_json_shape_unknown'
                    else:
                        entry['tag_replace'] = replace
                elif parts[2] == 'data_maps':
                    if values is not None and not isinstance(values, dict):
                        entry['evidence_status'] = 'hashed_json_shape_unknown'
                    else:
                        entry['data_map_replace'] = replace
                        if isinstance(values, dict):
                            keys = sorted(values)
                            entry['data_map_keys'] = keys[:4096]
                            entry['data_map_keys_truncated'] = len(keys) > 4096
        except (ValueError, UnicodeError, RecursionError):
            entry['evidence_status'] = 'hashed_json_parse_unknown'


def build(rows):
    # No third-party contents are extracted. The disposable index stores only
    # resource paths and references, stays inside the project, and is bounded.
    temp_root = ROOT / '.tmp'
    temp_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='resource-index-', dir=temp_root) as directory:
        conn = sqlite3.connect(str(Path(directory) / 'candidates.sqlite3'))
        try:
            conn.execute('PRAGMA page_size = 4096')
            conn.execute('PRAGMA journal_mode = OFF')
            conn.execute('PRAGMA temp_store = MEMORY')
            conn.execute('PRAGMA cache_size = -32768')
            conn.execute('PRAGMA max_page_count = %d' % (MAX_INDEX_DB_BYTES // 4096))
            conn.execute('CREATE TABLE candidates (name TEXT, ordinal INTEGER, size INTEGER, '
                         'PRIMARY KEY (name, ordinal)) WITHOUT ROWID')
            return _build(rows, conn)
        finally:
            conn.close()


def _build(rows, conn):
    policy = artifact_rights.load_policy_with_backlog(rows)
    references = []
    missing, inspected, skipped = [], [], []
    ordered = sorted(rows, key=lambda x:(x['record_id'], x['sha256']))
    catalog_skipped = max(0, len(ordered) - MAX_CATALOG_ARTIFACTS)
    indexed_entries = 0
    for r in ordered[:MAX_CATALOG_ARTIFACTS]:
        ref = {'record_id': r['record_id'], 'sha256': r['sha256'], 'source_url': r['source_url']}
        try:
            artifact_rights.assert_allowed(r, policy)
            path = jar_audit.local_path(r['path'])
            with path.open('rb') as handle:
                if _hash_open(handle) != r['sha256']:
                    raise ValueError('cached JAR digest differs from catalog')
                with zipfile.ZipFile(handle) as z:
                    infos = z.infolist()
                    jar_audit.validate_entries(infos)
                    if indexed_entries + len(infos) > MAX_INDEXED_ENTRIES:
                        raise ValueError('aggregate ZIP entry index limit exceeded')
                    indexed_entries += len(infos)
                    ordinal = len(references)
                    conn.executemany('INSERT INTO candidates VALUES (?, ?, ?)',
                        ((info.filename, ordinal, info.file_size) for info in infos
                         if not info.is_dir() and info.filename.startswith(('assets/', 'data/'))))
                    references.append((ref, path))
            inspected.append(ref)
        except ARCHIVE_ERRORS as e:
            missing.append(dict(ref, reason=str(e)))

    # Allocate bounded read work with datapack paths first, then assets. Failed
    # reads consume their allocation too, so malformed data cannot evade budgets.
    remaining, attempts = MAX_TOTAL_BYTES, 0
    overlap_entries, tasks = [], defaultdict(list)
    # Prefix ranges stream directly in primary-key order, avoiding a whole
    # index sort; ordinal follows the deterministic (record_id, sha256) order.
    def groups():
        for prefix in ('data/', 'assets/'):
            cursor = conn.execute('SELECT name, ordinal, size FROM candidates '
                                  'WHERE name >= ? AND name < ? ORDER BY name, ordinal',
                                  (prefix, prefix[:-1] + '0'))
            for name, group in groupby(cursor, key=lambda row: row[0]):
                yield name, [(references[ordinal][0], references[ordinal][1], size)
                             for _, ordinal, size in group]

    for name, items in groups():
        if len({item[0]['record_id'] for item in items}) < 2:
            continue
        entries = []
        for ref, path, size in sorted(items, key=lambda x:(x[0]['record_id'], x[0]['sha256'])):
            entry = dict(ref, size=size, resource_sha256=None, tag_replace=None, data_map_replace=None,
                         data_map_keys=None, data_map_keys_truncated=False, evidence_status='observed_path_only')
            if size <= MAX_RESOURCE_BYTES and size <= remaining and attempts < MAX_READ_ATTEMPTS:
                remaining -= size
                attempts += 1
                tasks[(path, ref['sha256'])].append((name, size, entry))
            else:
                entry['evidence_status'] = 'resource_size_or_budget_limit'
                skipped.append(dict(ref, path=name, reason='resource size, total byte or read-attempt budget exceeded'))
            entries.append(entry)
        overlap_entries.append((name, entries))

    # Each JAR is reopened only once for all allocated reads. Hash the same open
    # handle before inspection so a replaced cache file is not silently trusted.
    for (path, expected_sha), group in sorted(tasks.items(), key=lambda item:(str(item[0][0]),item[0][1])):
        try:
            with path.open('rb') as handle:
                if _hash_open(handle) != expected_sha:
                    raise ValueError('cached JAR digest changed after indexing')
                with zipfile.ZipFile(handle) as z:
                    for name, size, entry in group:
                        try:
                            info = z.getinfo(name)
                            if info.file_size != size:
                                raise ValueError('resource metadata changed after indexing')
                            data = jar_audit.read_limited(z, info, MAX_RESOURCE_BYTES)
                            _inspect_content(entry, name, data)
                        except ARCHIVE_ERRORS as e:
                            entry['evidence_status'] = 'read_error'
                            skipped.append(dict({k:entry[k] for k in ('record_id','sha256','source_url')}, path=name, reason=str(e)))
        except ARCHIVE_ERRORS as e:
            for name, _, entry in group:
                if entry['evidence_status'] == 'observed_path_only':
                    entry['evidence_status'] = 'read_error'
                    skipped.append(dict({k:entry[k] for k in ('record_id','sha256','source_url')}, path=name, reason=str(e)))

    result = []
    for name, entries in sorted(overlap_entries, key=lambda item: item[0]):
        hashes = [x['resource_sha256'] for x in entries]
        relation = 'unknown' if any(x is None for x in hashes) else ('identical_bytes' if len(set(hashes)) == 1 else 'different_bytes')
        key_owners = defaultdict(set)
        for entry in entries:
            for key in entry['data_map_keys'] or []:
                key_owners[key].add(entry['record_id'])
        shared_keys = sorted(key for key, owners in key_owners.items() if len(owners) > 1)
        result.append({'type':'resource_overlap','path':name,'byte_relation':relation,'participants':entries,
            'shared_data_map_keys':shared_keys,
            'interpretation':'Candidate paths only; selection, pack ordering, resource merge semantics, nested JARs and runtime behavior are not evaluated. Shared data-map keys are literal only; conditions, removals, per-entry replacement and tag expansion are not evaluated.'})
    skipped.sort(key=lambda x:(x['record_id'],x['sha256'],x['path'],x['reason']))
    json_unknown = sum(entry['evidence_status'].startswith('hashed_json_')
                       for _, entries in overlap_entries for entry in entries)
    truncated_maps = sum(entry['data_map_keys_truncated']
                         for _, entries in overlap_entries for entry in entries)
    header = {'type':'scan_summary','schema':'eog-resource-overlaps/v1','catalog_artifacts':len(rows),
              'inspected':inspected,'unavailable':missing,'skipped':skipped,'overlapping_paths':len(result),
              'scan_incomplete':bool(missing or skipped or catalog_skipped or json_unknown or truncated_maps),
              'resource_json_unknown':json_unknown,'data_maps_with_truncated_keys':truncated_maps,
              'catalog_skipped_due_to_limit':catalog_skipped,'indexed_zip_entries':indexed_entries,
              'scheduled_read_attempts':attempts,'reserved_resource_bytes':MAX_TOTAL_BYTES-remaining,
              'allocation_priority':'data paths first, then asset paths; lexicographic within each group',
              'limits':{'max_resource_bytes':MAX_RESOURCE_BYTES,'max_total_bytes':MAX_TOTAL_BYTES,
                        'max_catalog_artifacts':MAX_CATALOG_ARTIFACTS,'max_indexed_entries':MAX_INDEXED_ENTRIES,
                        'max_index_db_bytes':MAX_INDEX_DB_BYTES,'max_read_attempts':MAX_READ_ATTEMPTS},
              'interpretation':'Exact path overlap is not by itself a conflict. Candidate JARs are unselected and nested JARs are not inspected. An incomplete scan cannot rule out additional overlaps.'}
    header['rights_hold_skipped'] = artifact_rights.held_refs(rows, policy)
    return [header] + result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group()
    action.add_argument('--write',action='store_true')
    action.add_argument('--check',action='store_true')
    args=parser.parse_args()
    rows=[json.loads(s) for s in CATALOG.read_text(encoding='utf-8').splitlines() if s]
    try:
        report=build(rows)
    except (sqlite3.Error, OSError) as e:
        print('Resource scan INCOMPLETE: temporary candidate index failed; no report written: '+str(e),file=sys.stderr)
        return 1
    text=''.join(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for x in report)
    if args.write:
        OUTPUT.write_text(text,encoding='utf-8',newline='\n'); print('Wrote',len(report)-1,'overlapping paths; unavailable',len(report[0]['unavailable']),'skipped',len(report[0]['skipped'])); return 0
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n') != text:
            print('Resource overlap report is missing or stale, or local JAR availability changed.',file=sys.stderr); return 1
        print('Resource overlap report matches locally available artifacts.'); return 0
    print(text,end=''); return 0


if __name__=='__main__':
    raise SystemExit(main())
