"""Inventory exact shared outer-JAR class paths without loading or executing code.

Candidate paths and byte hashes are investigation leads, never a selected-pack
classpath, loader-order or runtime-compatibility verdict.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile
import zlib
import lzma
import jar_audit
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
OUTPUT = ROOT / 'docs/research/artifact-class-overlaps.jsonl'
VERSIONED = re.compile(r'^META-INF/versions/([1-9][0-9]*)/(.+\.class)$')
LIMITS = {'catalog_bytes': 32*1024*1024, 'candidates': 10000,
          'archive_bytes_total': 8*1024*1024*1024, 'zip_entries_total': 2000000,
          'class_entries_total': 1000000, 'distinct_class_paths': 500000,
          'overlap_paths': 50000, 'participants_per_path': 200,
          'class_bytes': jar_audit.MAX_CLASS, 'read_bytes_total': 512*1024*1024,
          'read_attempts': 100000, 'error_examples': 100}
ERRORS = (ValueError, OSError, zipfile.BadZipFile, EOFError, RuntimeError,
          NotImplementedError, zlib.error, lzma.LZMAError, KeyError, UnicodeError)


def strict_pairs(pairs):
    out = {}
    for key, value in pairs:
        if key in out: raise ValueError('duplicate catalog JSON key')
        out[key] = value
    return out


def invalid_number(value):
    raise ValueError('non-finite catalog number: ' + value)


def scope_for(path):
    match = VERSIONED.fullmatch(path)
    if match:
        return 'versioned_module_descriptor' if match.group(2) == 'module-info.class' else 'versioned_jar_path'
    if path == 'module-info.class':
        return 'root_module_descriptor'
    return 'ordinary_or_unknown'


def build(rows, digest):
    policy = artifact_rights.load_policy_with_backlog(rows)
    if len(rows) > LIMITS['candidates']: raise ValueError('catalog candidate limit exceeded')
    refs = set(); paths = defaultdict(list); unavailable = []; budget = Counter()
    counts = Counter(); nested_candidates = 0; nested_count = 0
    ordered = sorted(rows, key=lambda r: (r['record_id'], r['sha256'], r['path']))
    for row in ordered:
        ref = {k: row.get(k) for k in ('record_id', 'name', 'sha256', 'source_url')}
        identity = (row['record_id'], row['sha256'])
        if identity in refs: raise ValueError('duplicate candidate identity')
        refs.add(identity)
        try:
            artifact_rights.assert_allowed(row, policy)
            path = jar_audit.local_path(row['path']); jar_audit.validate_url(row.get('source_url'))
            before = path.stat()
            if budget['archive_bytes'] + before.st_size > LIMITS['archive_bytes_total']:
                raise ValueError('aggregate archive byte limit exceeded')
            budget['archive_bytes'] += before.st_size
            with path.open('rb') as handle:
                if hashlib.file_digest(handle, 'sha256').hexdigest() != row['sha256']:
                    raise ValueError('cached JAR digest differs from catalog')
                handle.seek(0)
                with zipfile.ZipFile(handle) as archive:
                    infos = archive.infolist(); jar_audit.validate_entries(infos)
                    if budget['zip_entries'] + len(infos) > LIMITS['zip_entries_total']:
                        raise ValueError('aggregate ZIP entry limit exceeded')
                    classes = [i for i in infos if not i.is_dir() and i.filename.endswith('.class')]
                    if budget['class_entries'] + len(classes) > LIMITS['class_entries_total']:
                        raise ValueError('aggregate class entry limit exceeded')
                    if len(paths) + sum(i.filename not in paths for i in classes) > LIMITS['distinct_class_paths']:
                        raise ValueError('distinct class-path limit exceeded')
                    after = path.stat()
                    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                        raise ValueError('cached JAR changed during indexing')
                    budget['zip_entries'] += len(infos); budget['class_entries'] += len(classes)
                    nested = sum(not i.is_dir() and i.filename.endswith('.jar') for i in infos)
                    nested_count += nested; nested_candidates += int(nested > 0)
                    for info in classes:
                        paths[info.filename].append((ref, path, info.file_size))
            counts['candidates_indexed'] += 1
        except ERRORS as exc:
            counts['candidates_unavailable'] += 1
            if len(unavailable) < LIMITS['error_examples']:
                unavailable.append(dict(ref, reason=str(exc)))
    overlaps = [(name, participants) for name, participants in sorted(paths.items()) if len(participants) >= 2]
    counts['distinct_class_paths'] = len(paths); counts['observed_overlap_paths'] = len(overlaps)
    counts['overlap_paths_omitted'] = max(0, len(overlaps) - LIMITS['overlap_paths'])
    tasks = defaultdict(list); emitted = []
    for name, participants in overlaps[:LIMITS['overlap_paths']]:
        participants = sorted(participants, key=lambda x: (x[0]['record_id'], x[0]['sha256']))
        total = len(participants); shown = participants[:LIMITS['participants_per_path']]
        row = {'type': 'class_path_overlap', 'path': name, 'path_scope': scope_for(name),
               'participant_count': total, 'participants_truncated': total > len(shown),
               'distinct_record_ids': len({x[0]['record_id'] for x in participants}),
               'participants': [], 'relation': 'unknown',
               'interpretation': 'Exact outer-JAR path overlap only. Candidate selection, classloader order, shading/relocation, versioned-JAR activation and binary compatibility are unresolved; this is not proof of a conflict.'}
        if row['participants_truncated']: counts['paths_with_truncated_participants'] += 1
        for ref, path, size in shown:
            entry = dict(ref, size_bytes=size, class_sha256=None, evidence_status='not_scheduled')
            if (size <= LIMITS['class_bytes'] and budget['read_bytes'] + size <= LIMITS['read_bytes_total']
                    and budget['read_attempts'] < LIMITS['read_attempts']):
                budget['read_bytes'] += size; budget['read_attempts'] += 1
                tasks[(path, ref['sha256'])].append((name, size, entry))
            else:
                entry['evidence_status'] = 'read_budget_or_size_limit'; counts['read_skipped'] += 1
            row['participants'].append(entry)
        emitted.append(row)
    for (path, expected), group in sorted(tasks.items(), key=lambda item: (str(item[0][0]), item[0][1])):
        try:
            before = path.stat()
            with path.open('rb') as handle:
                if hashlib.file_digest(handle, 'sha256').hexdigest() != expected:
                    raise ValueError('cached JAR digest changed after indexing')
                handle.seek(0)
                with zipfile.ZipFile(handle) as archive:
                    infos = archive.infolist(); jar_audit.validate_entries(infos)
                    for name, size, entry in group:
                        try:
                            info = archive.getinfo(name)
                            if info.file_size != size: raise ValueError('class size changed after indexing')
                            data = jar_audit.read_limited(archive, info, LIMITS['class_bytes'])
                            entry['class_sha256'] = hashlib.sha256(data).hexdigest()
                            entry['evidence_status'] = 'hashed'
                        except ERRORS as exc:
                            entry['evidence_status'] = 'read_error'; entry['error'] = str(exc)
                            counts['read_errors'] += 1
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError('cached JAR changed during class inspection')
        except ERRORS as exc:
            for _, _, entry in group:
                if entry['evidence_status'] != 'read_error':
                    entry['class_sha256'] = None; entry['evidence_status'] = 'archive_error'; entry['error'] = str(exc)
                    counts['read_errors'] += 1
    for row in emitted:
        hashes = [x['class_sha256'] for x in row['participants']]
        if not row['participants_truncated'] and all(hashes):
            row['relation'] = 'identical_bytes' if len(set(hashes)) == 1 else 'different_bytes'
        counts['relation:' + row['relation']] += 1
    incomplete = bool(counts['candidates_unavailable'] or counts['overlap_paths_omitted'] or
                      counts['paths_with_truncated_participants'] or counts['read_skipped'] or
                      counts['read_errors'] or nested_count)
    coverage = {'type':'coverage', 'schema':'eog-class-path-overlaps/v1',
                'catalog_sha256_lf_canonical':digest, 'catalog_candidates':len(rows),
                'counts':dict(sorted(counts.items())), 'budget_used':dict(sorted(budget.items())),
                'limits':LIMITS, 'unavailable_examples':unavailable,
                'unavailable_examples_truncated':counts['candidates_unavailable'] > len(unavailable),
                'nested_jars_uninspected':nested_count, 'candidates_with_nested_jars':nested_candidates,
                'scan_incomplete':incomplete,
                'limitations':['Only exact case-sensitive class entry paths in outer candidate JARs are compared; nested archives and dynamically generated classes are omitted.',
                    'Unselected candidates include excluded and alternate versions; shared names do not establish simultaneous deployment.',
                    'A .class extension is not validated as a Java class. Hash matches are byte comparisons, not semantic or binary compatibility; different bytes are investigation leads, not proof of a conflict.',
                    'Loader visibility and order, relocation, shading intent, module descriptors, multi-release activation and actual runtime are unresolved.',
                    'Caps, unavailable archives, skipped reads and omitted nested JARs may hide overlaps.']}
    coverage['rights_hold_skipped'] = artifact_rights.held_refs(rows, policy)
    return [coverage] + emitted


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(); group.add_argument('--write', action='store_true'); group.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    try:
        if CATALOG.stat().st_size > LIMITS['catalog_bytes']: raise ValueError('catalog byte limit exceeded')
        raw = CATALOG.read_bytes()
        if len(raw) > LIMITS['catalog_bytes']: raise ValueError('catalog byte limit exceeded')
        canonical = raw.replace(b'\r\n', b'\n'); rows = []
        for line in canonical.decode('utf-8-sig').splitlines():
            if not line.strip(): continue
            row = json.loads(line, object_pairs_hook=strict_pairs, parse_constant=invalid_number)
            if not isinstance(row, dict) or not all(isinstance(row.get(k), str) and row[k] for k in ('record_id','path','sha256')):
                raise ValueError('invalid catalog identity')
            rows.append(row)
            if len(rows) > LIMITS['candidates']: raise ValueError('catalog candidate limit exceeded')
        report = build(rows, hashlib.sha256(canonical).hexdigest())
        text = ''.join(json.dumps(x, ensure_ascii=True, sort_keys=True, separators=(',', ':')) + '\n' for x in report)
        if args.write:
            temporary = OUTPUT.with_name(OUTPUT.name + '.tmp')
            with temporary.open('x', encoding='utf-8', newline='\n') as handle: handle.write(text)
            temporary.replace(OUTPUT); print('Wrote class-path overlap inventory for',len(rows),'candidates.')
        elif args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n') != text:
                print('ERROR: class overlap report missing or stale', file=sys.stderr); return 1
            print('Class overlap inventory matches catalog and local JARs.')
        else: print(text,end='')
        return 0
    except ERRORS + (TypeError,) as exc:
        print('ERROR: '+str(exc),file=sys.stderr); return 1


if __name__ == '__main__': raise SystemExit(main())
