"""Build a deterministic, source-cited JSONL index of the supplied mod research.

This is a research index, not a lockfile, current compatibility audit, install
manifest, or exhaustive description of functionality. No network is accessed.
"""
from __future__ import annotations

import argparse
import importlib.util
import contextlib
from datetime import datetime, timezone
import csv
from collections import Counter, defaultdict
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import time
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / 'docs/spec/csv'
OUT = ROOT / 'docs/research'
SCHEMA = 'eog-mod-research-index/v1'
INPUTS = {
    'manifest': 'mod_manifest.csv',
    'excluded': 'mods_excluded.csv',
    'reserve': 'mods_reserve.csv',
    'atlas': 'atlas_mods.csv',
    'dependencies': 'atlas_dependencies.csv',
    'connections': 'atlas_connections.csv',
    'systems': 'atlas_system_members.csv',
    'changes': 'mod_changes.csv',
    'configurations': 'config_changes.csv',
    'requirements': 'requirements.csv',
    'design_items': 'design_items.csv',
    'spec_tables': 'spec_tables.csv',
    'custom_content': 'custom_content.csv',
}
OUTPUTS = ('mod-index.jsonl', 'mod-index.sources.json', 'mod-index-unresolved.jsonl')


def load_csv(filename):
    path = BASE / filename
    raw_data = path.read_bytes()
    canonical_data = raw_data.replace(b'\r\n', b'\n')
    digest = hashlib.sha256(canonical_data).hexdigest()
    # Verify field text after canonicalizing embedded CRLF to LF.
    original_rows = list(csv.DictReader(io.StringIO(raw_data.decode('utf-8-sig'), newline='')))
    reader = csv.DictReader(io.StringIO(canonical_data.decode('utf-8-sig'), newline=''))
    fields = reader.fieldnames
    if not fields or len(fields) != len(set(fields)):
        raise ValueError(f'Invalid or duplicate CSV headers: {filename}')
    previous_line = reader.line_num
    records = []
    for number, row in enumerate(reader, 1):
        if number > len(original_rows) or None in row or any(value is None for value in row.values()):
            raise ValueError(f'Invalid CSV record {number}: {filename}')
        original = original_rows[number - 1]
        if None in original or any(value is None for value in original.values()):
            raise ValueError(f'Invalid original CSV record {number}: {filename}')
        normalized_original = {key.replace('\r\n', '\n'): value.replace('\r\n', '\n')
                               for key, value in original.items()}
        if row != normalized_original:
            raise ValueError(f'Normalization changes non-line-ending CSV text in {filename}, record {number}')
        records.append({
            'source': {
                'path': path.relative_to(ROOT).as_posix(),
                'sha256_lf_canonical': digest,
                'record': number,
                'line_start': previous_line + 1,
                'line_end': reader.line_num,
            },
            'fields': row,
        })
        previous_line = reader.line_num
    if len(records) != len(original_rows):
        raise ValueError(f'Line-ending normalization changes CSV record count: {filename}')
    return {'path': path.relative_to(ROOT).as_posix(), 'sha256_lf_canonical': digest,
            'record_count': len(records), 'columns': fields, 'records': records}


def dump_json(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


RESEARCH_FILE = 'research-findings.jsonl'
RESEARCH_STATUSES = {'pending', 'in_progress', 'blocked', 'researched', 'failed'}
ATTEMPT_OUTCOMES = {'success', 'not_found', 'no_information', 'irrelevant', 'blocked', 'rate_limited', 'error'}
NEGATIVE_OUTCOMES = {'not_found', 'no_information', 'irrelevant'}


def _required_text(obj, key):
    value = obj.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'Research field {key} must be nonempty text')
    return value


def _utc(value):
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
            raise ValueError('not UTC')
    except (ValueError, TypeError):
        raise ValueError(f'Research timestamp must be an ISO-8601 UTC timestamp: {value!r}') from None


def _source_url(value):
    parts = urlsplit(value)
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
        raise ValueError('Research source_url must be an HTTP(S) URL without credentials')


def validate_research(row, subject):
    """Validate stored structure; target strings do not authenticate distinct leads."""
    if not isinstance(row, dict):
        raise ValueError('Each research row must be an object')
    for key in ('record_id', 'name', 'research_list', 'source_link', 'status', 'attempts', 'findings'):
        if key not in row:
            raise ValueError(f'Missing research field: {key}')
    identity = (row['record_id'], row['name'], row['research_list'], row['source_link'])
    expected = (subject['record_id'], subject['name'], subject['research_list'],
                subject['list_entry']['fields'].get('Link', ''))
    if identity != expected:
        raise ValueError(f'Research identity guard does not match source record: {row["record_id"]!r}')
    if not isinstance(row['status'], str) or row['status'] not in RESEARCH_STATUSES:
        raise ValueError(f'Invalid research status: {row["status"]!r}')
    if not isinstance(row['attempts'], list) or not isinstance(row['findings'], list):
        raise ValueError('Research attempts and findings must be arrays')
    attempts = {}
    negative_leads = set()
    for attempt in row['attempts']:
        if not isinstance(attempt, dict):
            raise ValueError('Each attempt must be an object')
        aid = _required_text(attempt, 'attempt_id')
        method = _required_text(attempt, 'method')
        target = _required_text(attempt, 'target')
        _utc(_required_text(attempt, 'observed_at'))
        outcome = _required_text(attempt, 'outcome')
        _required_text(attempt, 'evidence')
        if outcome not in ATTEMPT_OUTCOMES:
            raise ValueError(f'Invalid research attempt outcome: {outcome!r}')
        http_status = attempt.get('http_status')
        if http_status is not None:
            if isinstance(http_status, bool) or not isinstance(http_status, int) or not 100 <= http_status <= 599:
                raise ValueError('Optional HTTP status must be an integer from 100 to 599')
            if (http_status in (401, 403, 408, 429) or http_status >= 500) and outcome not in ('blocked', 'rate_limited', 'error'):
                raise ValueError('An inaccessible, rate-limited or server-error response cannot be a success or definitive negative')
        if aid in attempts:
            raise ValueError(f'Duplicate attempt_id: {aid!r}')
        attempts[aid] = attempt
        if outcome in NEGATIVE_OUTCOMES:
            negative_leads.add(target.strip().casefold())  # Changing a method label does not create a new lead.
    seen_findings = set()
    for finding in row['findings']:
        if not isinstance(finding, dict):
            raise ValueError('Each finding must be an object')
        field = _required_text(finding, 'field')
        summary = _required_text(finding, 'summary')
        source_url = _required_text(finding, 'source_url')
        scope = _required_text(finding, 'scope')
        _utc(_required_text(finding, 'observed_at'))
        aid = _required_text(finding, 'attempt_id')
        _source_url(source_url)
        if aid not in attempts or attempts[aid]['outcome'] != 'success':
            raise ValueError(f'Finding must reference a successful attempt: {aid!r}')
        fingerprint = (field, summary, source_url, scope, aid)
        if fingerprint in seen_findings:
            raise ValueError('Duplicate research finding')
        seen_findings.add(fingerprint)
    if row['status'] == 'pending' and (attempts or row['findings']):
        raise ValueError('Pending records cannot contain attempted research')
    if row['status'] == 'researched' and not row['findings']:
        raise ValueError('Researched status requires at least one sourced finding')
    if row['status'] == 'failed' and (len(negative_leads) < 10 or row['findings'] or
                                      any(a['outcome'] == 'success' for a in attempts.values())):
        raise ValueError('Failure requires at least ten distinct definitive negative leads and no success or finding')
    return len(negative_leads)


def _no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Duplicate JSON key: {key}')
        result[key] = value
    return result


def read_research(path, subjects, *, partial=False):
    if not path.exists():
        return {}
    result = {}
    with path.open(encoding='utf-8-sig', newline='') as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                raise ValueError(f'Blank research JSONL line {number}')
            try:
                row = json.loads(line, object_pairs_hook=_no_duplicate_keys)
            except json.JSONDecodeError as exc:
                raise ValueError(f'Invalid research JSON at line {number}: {exc.msg}') from None
            if not isinstance(row, dict) or not isinstance(row.get('record_id'), str):
                raise ValueError(f'Invalid research row at line {number}')
            key = row['record_id']
            if key in result:
                raise ValueError(f'Duplicate research identity: {key!r}')
            if key not in subjects:
                raise ValueError(f'Unknown research record: {key!r}')
            if partial:
                required = ('record_id', 'name', 'research_list', 'source_link', 'status', 'attempts', 'findings')
                if any(field not in row for field in required) or not isinstance(row['attempts'], list) or not isinstance(row['findings'], list):
                    raise ValueError(f'Invalid partial research row: {key!r}')
                subject = subjects[key]
                if (row['record_id'], row['name'], row['research_list'], row['source_link']) != (subject['record_id'], subject['name'], subject['research_list'], subject['list_entry']['fields'].get('Link', '')):
                    raise ValueError(f'Research identity guard does not match source record: {key!r}')
            else:
                validate_research(row, subjects[key])
            result[key] = row
    return result


def research_subjects():
    subjects = {}
    for group in ('manifest', 'excluded', 'reserve'):
        for item in load_csv(INPUTS[group])['records']:
            number = item['source']['record']
            record_id = f'{group}:{number:06d}'
            subjects[record_id] = {'record_id': record_id, 'name': item['fields']['Mod'],
                                   'research_list': group, 'list_entry': item}
    return subjects


@contextlib.contextmanager
def research_write_lock(destination, timeout=30):
    """Serialize cooperating merges for the same resolved overlay path.

    External writers that ignore this lock are not excluded.
    """
    lock_dir=ROOT/'.cache/agent/research-merge-locks'
    if not lock_dir.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError('Research merge lock directory escapes project')
    lock_dir.mkdir(parents=True,exist_ok=True)
    key=hashlib.sha256(os.path.normcase(str(Path(destination).resolve())).encode('utf-8')).hexdigest()
    deadline=time.monotonic()+timeout
    with (lock_dir/(key+'.lock')).open('a+b') as handle:
        handle.seek(0,2)
        if not handle.tell(): handle.write(b'0'); handle.flush()
        while True:
            try:
                handle.seek(0)
                if os.name=='nt':
                    import msvcrt
                    msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(handle.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic()>=deadline: raise TimeoutError('Timed out waiting for research merge lock')
                time.sleep(min(0.05,max(0,deadline-time.monotonic())))
        try: yield
        finally:
            handle.seek(0)
            if os.name=='nt': msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)
            else: fcntl.flock(handle.fileno(),fcntl.LOCK_UN)

def merge_research(input_file, expected_sha256=None):
    if expected_sha256 is not None and not re.fullmatch(r'[0-9a-f]{64}',expected_sha256):
        raise ValueError('Expected research SHA-256 must be 64 lowercase hexadecimal characters')
    destination=OUT/RESEARCH_FILE
    with research_write_lock(destination):
        return _merge_research_locked(input_file,expected_sha256)

@contextlib.contextmanager
def permission_stage(name):
    """Annotate PermissionError with a fixed operation label, never a path or message."""
    try: yield
    except PermissionError as exc:
        if not hasattr(exc,'eog_stage'): exc.eog_stage=name
        raise

def _replace_research_overlay(temp, destination, baseline):
    """Retry transient Windows sharing denials while retaining the caller's lock.

    Cooperating writers are serialized by the caller. External writers remain
    outside that lock; the baseline check is not an OS compare-and-swap.
    """
    retry_delays=(0.1,0.2,0.4,0.8,1.0,1.0,1.0)
    for attempt in range(len(retry_delays)+1):
        try:
            with permission_stage('merge_replace'): os.replace(temp,destination)
            return
        except PermissionError as exc:
            if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32) or attempt==len(retry_delays):
                raise
            time.sleep(retry_delays[attempt])
            with permission_stage('merge_retry_baseline_read'):
                current=destination.read_bytes() if destination.exists() else b''
            if current!=baseline:
                raise ValueError('Research overlay changed during merge') from None

def _merge_research_locked(input_file,expected_sha256):
    input_file = Path(input_file).resolve()
    if not input_file.is_relative_to(ROOT) or not input_file.is_file():
        raise ValueError('Research batch must be an existing project-local file')
    destination = OUT / RESEARCH_FILE
    with permission_stage('merge_baseline_read'):
        baseline=destination.read_bytes() if destination.exists() else b''
    if expected_sha256 is not None and hashlib.sha256(baseline).hexdigest()!=expected_sha256:
        raise ValueError('Research overlay SHA-256 does not match the expected baseline')
    with permission_stage('merge_input_read'):
        subjects = research_subjects()
        if input_file == destination.resolve():
            raise ValueError('Research batch must differ from the destination overlay')
        existing = read_research(destination, subjects)
        batch = read_research(input_file, subjects, partial=True)
    for key, incoming in batch.items():
        # Existing failed rows are retained, but unverified target strings are
        # insufficient to authorize a new failed status.
        if incoming['status'] == 'failed' and (key not in existing or existing[key]['status'] != 'failed'):
            raise ValueError('new_failed_status_requires_verified_leads')
        batch_ids = [_required_text(attempt, 'attempt_id') for attempt in incoming['attempts'] if isinstance(attempt, dict)]
        if len(batch_ids) != len(incoming['attempts']) or len(set(batch_ids)) != len(batch_ids):
            raise ValueError(f'Invalid or duplicate batch attempts: {key!r}')
        if len({dump_json(item) for item in incoming['findings']}) != len(incoming['findings']):
            raise ValueError(f'Duplicate batch findings: {key!r}')
        if key not in existing:
            validate_research(incoming, subjects[key])
            existing[key] = incoming
            continue
        old = existing[key]
        attempts = {item['attempt_id']: item for item in old['attempts']}
        for attempt in incoming['attempts']:
            aid = attempt['attempt_id']
            if aid in attempts and dump_json(attempts[aid]) != dump_json(attempt):
                raise ValueError(f'Attempt {aid!r} already exists with different evidence')
            attempts[aid] = attempt
        findings = list(old['findings'])
        for finding in incoming['findings']:
            if finding not in findings:
                findings.append(finding)
        # Partial candidates must not discard or silently change owner fields.
        core_fields = {'record_id', 'name', 'research_list', 'source_link', 'status', 'attempts', 'findings'}
        for field_name, value in incoming.items():
            if field_name not in core_fields and field_name in old and dump_json(old[field_name]) != dump_json(value):
                raise ValueError('extra_research_field_conflict')
        merged = dict(old)
        merged.update(incoming)
        merged['attempts'] = sorted(attempts.values(), key=lambda item: (item['observed_at'], item['attempt_id']))
        merged['findings'] = sorted(findings, key=lambda item: (item['field'], item['source_url'], item['scope'], item['attempt_id'], item['summary']))
        validate_research(merged, subjects[key])
        existing[key] = merged
    OUT.mkdir(parents=True, exist_ok=True)
    contents = ''.join(dump_json(existing[key]) + '\n' for key in sorted(existing)).encode('utf-8')
    with permission_stage('merge_overlay_reread'):
        current = destination.read_bytes() if destination.exists() else b''
    if current!=baseline:
        raise ValueError('Research overlay changed during merge')
    changed = contents != current.replace(b'\r\n', b'\n')
    if changed:
        with permission_stage('merge_temp_create'):
            fd, tmp = tempfile.mkstemp(prefix='.research-', suffix='.tmp', dir=OUT)
        try:
            with permission_stage('merge_temp_write'):
                with os.fdopen(fd, 'wb') as handle:
                    handle.write(contents)
                    handle.flush()
                    os.fsync(handle.fileno())
            _replace_research_overlay(tmp, destination, baseline)
        finally:
            with permission_stage('merge_temp_cleanup'):
                if os.path.exists(tmp):
                    os.unlink(tmp)
    print(dump_json({'status': 'PASS', 'changed': changed, 'records': len(existing),
                     'note': 'Run build --check; after reviewing changes run build --force to update derived index.'}))
    return 0


def generate():
    tables = {key: load_csv(value) for key, value in INPUTS.items()}
    entries = []
    all_names = defaultdict(list)
    folded_names = defaultdict(list)
    manifest_names = defaultdict(list)
    for group in ('manifest', 'excluded', 'reserve'):
        for source_row in tables[group]['records']:
            name = source_row['fields'].get('Mod', '')
            if not name:
                raise ValueError(f'Missing mod name in {group} record {source_row["source"]["record"]}')
            entry = {
                'schema': SCHEMA,
                'record_id': f'{group}:{source_row["source"]["record"]:06d}',
                'name': name,
                'research_list': group,
                'list_entry': source_row,
                'atlas_entry': None,
                'dependencies_outgoing': [],
                'dependencies_incoming': [],
                'connections': [],
                'pack_systems': [],
                'config_changes': [],
                'historical_changes': [],
                'requirements': [],
                'possible_design_mentions': [],
            }
            entries.append(entry)
            all_names[name].append(entry)
            folded_names[name.casefold()].append(entry)
            if group == 'manifest':
                manifest_names[name].append(entry)

    subjects = {entry['record_id']: entry for entry in entries}
    research = read_research(OUT / RESEARCH_FILE, subjects)
    for entry in entries:
        row = research.get(entry['record_id'])
        if row is None:
            entry['fresh_research'] = {'status': 'pending', 'attempts': [], 'findings': [], 'distinct_definitive_negative_leads': 0}
        else:
            entry['fresh_research'] = {'status': row['status'], 'attempts': row['attempts'],
                                       'findings': row['findings'],
                                       'distinct_definitive_negative_leads': validate_research(row, entry)}

    unresolved = []
    join_counts = Counter()

    def issue(kind, source_row, field, value, reason, candidates=()):
        unresolved.append({'kind': kind, 'field': field, 'value': value,
                           'reason': reason, 'candidate_record_ids': list(candidates),
                           'source_row': source_row})

    def source_owner(source_row, field, kind):
        value = source_row['fields'][field]
        matches = manifest_names.get(value, [])
        if len(matches) != 1:
            issue(kind, source_row, field, value,
                  'No unique exact manifest-name match within the atlas source scope.',
                  (e['record_id'] for e in matches))
            return None
        return matches[0]

    # Atlas rows originated from the manifest; require the exact name and link
    # within that source scope. Never merge independent reserve/excluded rows.
    for row in tables['atlas']['records']:
        owner = source_owner(row, 'Mod', 'atlas_owner')
        if owner is None:
            continue
        if owner['atlas_entry'] is not None:
            issue('atlas_owner', row, 'Mod', row['fields']['Mod'],
                  'More than one atlas row matched this manifest entry.', [owner['record_id']])
        elif owner['list_entry']['fields'].get('Link', '') != row['fields'].get('Link', ''):
            issue('atlas_owner', row, 'Link', row['fields'].get('Link', ''),
                  'Atlas and manifest links differ; automatic join withheld.', [owner['record_id']])
        else:
            owner['atlas_entry'] = row
            join_counts['atlas_rows_attached'] += 1
    for entry in entries:
        if entry['research_list'] == 'manifest' and entry['atlas_entry'] is None:
            issue('manifest_atlas_missing', entry['list_entry'], 'Mod', entry['name'],
                  'No unambiguous matching atlas row was attached.', [entry['record_id']])

    for row in tables['dependencies']['records']:
        owner = source_owner(row, 'Mod', 'dependency_owner')
        if owner is not None:
            owner['dependencies_outgoing'].append(row)
            join_counts['dependency_rows_outgoing'] += 1
        target = row['fields']['Depends on']
        matches = manifest_names.get(target, [])
        if len(matches) == 1 and row['fields']['In pack'] == 'Yes':
            matches[0]['dependencies_incoming'].append(row)
            join_counts['dependency_rows_incoming'] += 1
        else:
            issue('dependency_target', row, 'Depends on', target,
                  'Target has no unique exact in-manifest match marked Yes; '
                  'it may be external, an alias, a version mismatch, or a data gap.',
                  (e['record_id'] for e in matches))

    for row in tables['connections']['records']:
        for field, role in (('Mod A', 'A'), ('Mod B', 'B')):
            owner = source_owner(row, field, 'connection_endpoint')
            if owner is not None:
                owner['connections'].append({'endpoint': role, 'source_row': row})
                join_counts['connection_endpoints_attached'] += 1

    for row in tables['systems']['records']:
        owner = source_owner(row, 'Mod', 'system_member')
        if owner is not None:
            owner['pack_systems'].append(row)
            join_counts['system_members_attached'] += 1

    # The other ledgers can refer to groups, aliases, exclusions, or composite
    # labels. A raw exact match is the only allowed automatic join across lists.
    for table, field, output in (('configurations', 'Mod', 'config_changes'),
                                 ('changes', 'Mod', 'historical_changes'),
                                 ('requirements', 'Mods involved', 'requirements')):
        for row in tables[table]['records']:
            value = row['fields'][field]
            matches = all_names.get(value, [])
            if len(matches) == 1:
                matches[0][output].append(row)
                join_counts[table + '_rows_attached'] += 1
            else:
                issue(table + '_reference', row, field, value,
                      'No unique exact name match across all research-list entries; '
                      'group labels, aliases, and ambiguous names are not inferred.',
                      (e['record_id'] for e in matches))

    # Lexical leads only: strict literal and case-sensitive whole-name matches
    # against distinctive names that are unique across all research lists.
    # These are not identity, feature, compatibility, or implementation claims.
    eligible = [entry for entry in entries
                if len(all_names[entry['name']]) == 1
                and len(folded_names[entry['name'].casefold()]) == 1
                and sum(char.isalnum() for char in entry['name']) >= 5]
    for entry in eligible:
        literal = entry['name']
        pattern = re.compile(r'(?<!\w)' + re.escape(literal) + r'(?!\w)')
        for table in ('design_items', 'spec_tables', 'custom_content'):
            for row in tables[table]['records']:
                for field, value in row['fields'].items():
                    if literal in value and pattern.search(value):
                        entry['possible_design_mentions'].append({
                            'matched_field': field,
                            'matched_literal': literal,
                            'source_row': row,
                            'interpretation': 'Possible lexical mention only; association and functionality are unverified.',
                        })
    for entry in entries:
        exact = all_names[entry['name']]
        folded = folded_names[entry['name'].casefold()]
        atlas = entry['atlas_entry']['fields'] if entry['atlas_entry'] else {}
        entry['identity_ambiguity'] = {
            'exact_name_record_ids': [e['record_id'] for e in exact] if len(exact) > 1 else [],
            'casefold_name_record_ids': [e['record_id'] for e in folded] if len(folded) > 1 else [],
            'interpretation': 'Name equality does not establish project identity; compare source links and records.',
        }
        entry['research_analysis'] = {
            'scope': 'Supplied historical research snapshot, not verified current metadata.',
            'snapshot_fields_present': {
                'provider_link': bool(entry['list_entry']['fields'].get('Link', '').strip()),
                'atlas_summary': bool(atlas.get('What it does (summary)', '').strip()),
                'atlas_main_features': bool(atlas.get('Main features', '').strip()),
                'atlas_license': bool(atlas.get('License', '').strip()),
                'atlas_version_date': bool(atlas.get('Version date', '').strip()),
            },
            'relationship_counts': {
                key: len(entry[key]) for key in ('dependencies_outgoing', 'dependencies_incoming',
                                                'connections', 'pack_systems', 'config_changes',
                                                'historical_changes', 'requirements')
            },
            'possible_design_mention_count': len(entry['possible_design_mentions']),
            'limits': ['Blank fields are unknown, not negative evidence.',
                       'Installation, exact artifacts, current compatibility, license rights and runtime behavior are not verified.',
                       'Feature and dependency descriptions may be abbreviated or stale in the supplied sources.',
                       'Possible design mentions can be false positives; absent mentions do not imply no association.'],
        }

    manifest_entries = [entry for entry in entries if entry['research_list'] == 'manifest']
    data_quality = {
        'research_lists': {
            group: {
                'records': sum(entry['research_list'] == group for entry in entries),
                'missing_links': sum(entry['research_list'] == group and
                                     not entry['list_entry']['fields'].get('Link', '').strip()
                                     for entry in entries),
            }
            for group in ('manifest', 'excluded', 'reserve')
        },
        'manifest_atlas_fields': {
            'records': len(manifest_entries),
            'missing_atlas_row': sum(entry['atlas_entry'] is None for entry in manifest_entries),
            **{
                label: sum(not (entry['atlas_entry']['fields'].get(field, '').strip()
                                    if entry['atlas_entry'] else '')
                           for entry in manifest_entries)
                for label, field in (
                    ('missing_summaries', 'What it does (summary)'),
                    ('missing_main_features', 'Main features'),
                    ('missing_licenses', 'License'),
                    ('missing_version_dates', 'Version date'),
                )
            },
        },
        'interpretation': 'Counts describe blank or absent fields in supplied historical sources, not the actual existence of features or rights.',
    }
    stats = {
        'schema': SCHEMA,
        'generator': 'tools/agent/mod_index.py',
        'description': 'Deterministic index of supplied source rows; no external data or runtime verification.',
        'source_fingerprint_scheme': 'SHA-256 of source bytes after replacing CRLF with LF, including embedded quoted newlines. Field text is compared after the same normalization; other text is preserved.',
        'output_comparison_scheme': 'Generated LF and CRLF line endings are equivalent for build --check; embedded JSON strings remain escaped.',
        'source_tables': {key: {k: value[k] for k in ('path', 'sha256_lf_canonical', 'record_count', 'columns')}
                          for key, value in tables.items()},
        'output_records': len(entries),
        'output_by_research_list': dict(Counter(entry['research_list'] for entry in entries)),
        'joins': dict(sorted(join_counts.items())),
        'data_quality': data_quality,
        'possible_design_mentions': {
            'eligible_unique_distinctive_entries': len(eligible),
            'entries_with_mentions': sum(bool(entry['possible_design_mentions']) for entry in entries),
            'matched_fields': sum(len(entry['possible_design_mentions']) for entry in entries),
            'matching_policy': 'Case-sensitive literal whole-name text match; only names unique by exact and casefold comparison and containing at least five alphanumeric characters are eligible.',
            'interpretation': 'Lexical leads only: may be false positives; omissions do not imply absence.',
        },
        'unresolved_references': len(unresolved),
        'unresolved_by_kind': dict(sorted(Counter(item['kind'] for item in unresolved).items())),
        'ambiguous_exact_names': {name: [entry['record_id'] for entry in values]
                                  for name, values in sorted(all_names.items()) if len(values) > 1},
        'ambiguous_casefold_names': {name: [entry['record_id'] for entry in values]
                                     for name, values in sorted(folded_names.items()) if len(values) > 1},
        'matching_policy': 'Atlas relationships: exact case-sensitive names scoped to manifest; atlas additionally requires matching source link. Other ledgers: unique exact name across all lists. Casefold is used only to flag potential collisions.',
        'research_overlay': {
            'path': 'docs/research/' + RESEARCH_FILE,
            'sha256_lf_canonical': hashlib.sha256((OUT / RESEARCH_FILE).read_bytes().replace(b'\r\n', b'\n') if (OUT / RESEARCH_FILE).exists() else b'').hexdigest(),
            'records_with_research': len(research),
            'attempt_count': sum(len(row['attempts']) for row in research.values()),
            'finding_count': sum(len(row['findings']) for row in research.values()),
            'status_counts_including_pending': {status: sum(entry['fresh_research']['status'] == status for entry in entries) for status in sorted(RESEARCH_STATUSES)},
            'by_research_list': {
                group: {
                    'records': sum(entry['research_list'] == group for entry in entries),
                    'status_counts': {status: sum(entry['research_list'] == group and entry['fresh_research']['status'] == status for entry in entries) for status in sorted(RESEARCH_STATUSES)},
                    'attempt_count': sum(len(entry['fresh_research']['attempts']) for entry in entries if entry['research_list'] == group),
                    'finding_count': sum(len(entry['fresh_research']['findings']) for entry in entries if entry['research_list'] == group),
                } for group in ('manifest', 'excluded', 'reserve')
            },
            'interpretation': 'New source-cited observations remain scoped claims; researched does not mean exhaustive. Failed requires ten distinct definitive negative leads and no success.',
        },
        'verification': 'Historical source data is not independently verified. Research observations are attributed and scoped, not proof of installation, artifact hashes, permissions or runtime success.',
    }
    rendered = {
        OUTPUTS[0]: ''.join(dump_json(row) + '\n' for row in entries).encode('utf-8'),
        OUTPUTS[1]: (json.dumps(stats, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8'),
        OUTPUTS[2]: ''.join(dump_json(row) + '\n' for row in unresolved).encode('utf-8'),
    }
    return rendered, stats


def build(check=False, force=False):
    # Coordinate the entire derived-index snapshot/write cycle with research merges.
    with research_write_lock(OUT / RESEARCH_FILE):
        return _build_locked(check, force)


def _build_locked(check=False, force=False):
    output, stats = generate()
    mismatches = []
    for name, value in output.items():
        path = OUT / name
        if not path.exists() or path.read_bytes().replace(b'\r\n', b'\n') != value:
            mismatches.append(name)
    if check:
        print(dump_json({'status': 'PASS' if not mismatches else 'FAIL',
                         'mismatches': mismatches, 'records': stats['output_records'],
                         'unresolved': stats['unresolved_references']}))
        return int(bool(mismatches))
    existing_different = [name for name in mismatches if (OUT / name).exists()]
    if existing_different and not force:
        raise RuntimeError('Generated files differ; inspect changes and rerun with --force: ' + ', '.join(existing_different))
    OUT.mkdir(parents=True, exist_ok=True)
    for name in mismatches:
        path = OUT / name
        fd, temporary = tempfile.mkstemp(prefix='.' + path.name + '-', suffix='.tmp', dir=OUT)
        try:
            with os.fdopen(fd, 'wb') as handle:
                handle.write(output[name])
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temporary, path)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
    print(dump_json({'status': 'PASS', 'written': mismatches,
                     'records': stats['output_records'], 'unresolved': stats['unresolved_references'],
                     'joins': stats['joins']}))
    return 0


def load_offsets_module():
    """Load only the adjacent project helper, even in isolated Python."""
    module_path = Path(__file__).resolve().with_name('mod_index_offsets.py')
    if module_path.is_symlink() or not module_path.is_file():
        raise RuntimeError('offset_module_unavailable')
    spec = importlib.util.spec_from_file_location('eog_mod_index_offsets', module_path)
    if spec is None or spec.loader is None: raise RuntimeError('offset_module_unavailable')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def _input_stamps(mod_index_offsets):
    """Stat the fixed builder inputs without reading their content."""
    paths = [BASE / name for name in INPUTS.values()] + [OUT / RESEARCH_FILE]
    result = {}
    for path in paths:
        mod_index_offsets.safe(path)
        try:
            st = path.stat()
            result[str(path.relative_to(ROOT)).replace('\\', '/')] = [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns]
        except FileNotFoundError:
            result[str(path.relative_to(ROOT)).replace('\\', '/')] = None
    return result


def build_offsets():
    """Build only a cache sidecar when current canonical index matches generated bytes."""
    mod_index_offsets = load_offsets_module()
    with research_write_lock(OUT / RESEARCH_FILE):
        inputs_before = _input_stamps(mod_index_offsets)
        output, _ = generate()
        if _input_stamps(mod_index_offsets) != inputs_before:
            raise ValueError('index_inputs_changed')
        expected = output[OUTPUTS[0]]
        path = mod_index_offsets.safe(OUT / OUTPUTS[0])
        with path.open('rb', buffering=0) as handle:
            before = os.fstat(handle.fileno())
            if before.st_size != len(expected):
                raise ValueError('canonical_index_differs')
            position = 0
            while position < len(expected):
                chunk = handle.read(min(1024 * 1024, len(expected) - position))
                if not chunk or chunk != expected[position:position + len(chunk)]:
                    raise ValueError('canonical_index_differs')
                position += len(chunk)
            if handle.read(1): raise ValueError('canonical_index_differs')
            after = os.fstat(handle.fileno())
        stamp = lambda x: (x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns)
        if stamp(before) != stamp(after) or stamp(after) != stamp(path.stat()):
            raise ValueError('canonical_index_changed')

        if _input_stamps(mod_index_offsets) != inputs_before:
            raise ValueError('index_inputs_changed')
        if not mod_index_offsets.publish_generated(expected,path,expected_stamp=stamp(after),input_stamps=inputs_before):
            raise ValueError('canonical_index_differs')
    print(dump_json({'status':'PASS','cache':'project-local mod-index offsets','canonical_index':'unchanged'}))
    return 0

def find(query, limit, summary=False):
    path = OUT / OUTPUTS[0]
    needle = query.casefold()
    found = []
    with path.open(encoding='utf-8') as handle:
        for line in handle:
            row = json.loads(line)
            if needle in row['name'].casefold() or needle == row['record_id'].casefold():
                found.append(row)
                if len(found) >= limit:
                    break
    output = ([{
        'record_id': row['record_id'],
        'name': row['name'],
        'research_list': row['research_list'],
        'source_link': row['list_entry']['fields'].get('Link', ''),
        'relationship_counts': row['research_analysis']['relationship_counts'],
        'snapshot_fields_present': row['research_analysis']['snapshot_fields_present'],
        'possible_design_mention_count': row['research_analysis']['possible_design_mention_count'],
        'fresh_research_status': row['fresh_research']['status'],
        'research_attempt_count': len(row['fresh_research']['attempts']),
        'research_finding_count': len(row['fresh_research']['findings']),
    } for row in found] if summary else found)
    print(json.dumps(output, ensure_ascii=True, indent=2))  # Safe on Windows legacy console encodings.
    return 0 if found else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    make = commands.add_parser('build', help='Build index deterministically from local source CSVs')
    make.add_argument('--check', action='store_true', help='Compare output without modifying files')
    make.add_argument('--force', action='store_true', help='Replace differing generated files after review')
    commands.add_parser('offsets-build', help='Build only a verified local offset cache; do not rewrite index')
    merge = commands.add_parser('research-merge', help='Validate and atomically merge a project-local JSONL research batch')
    merge.add_argument('--input', required=True, help='Project-local JSONL batch file')
    merge.add_argument('--expected-sha256', help='Require this exact raw current overlay SHA-256 inside the cooperative merge lock')
    lookup = commands.add_parser('find', help='Find records by name substring or exact record ID')
    lookup.add_argument('query')
    lookup.add_argument('--limit', type=int, default=5)
    lookup.add_argument('--summary', action='store_true', help='Return concise source and relationship details')
    args = parser.parse_args()
    try:
        if args.command == 'build':
            if args.check and args.force:
                parser.error('--check and --force cannot be combined')
            return build(args.check, args.force)
        if args.command == 'offsets-build':
            return build_offsets()
        if args.command == 'research-merge':
            return merge_research(args.input, args.expected_sha256)
        if not 1 <= args.limit <= 100 or not args.query.strip():
            parser.error('Query must not be blank and limit must be between 1 and 100')
        return find(args.query, args.limit, args.summary)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
