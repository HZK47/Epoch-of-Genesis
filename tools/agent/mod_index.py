"""Build a deterministic, source-cited JSONL index of the supplied mod research.

This is a research index, not a lockfile, current compatibility audit, install
manifest, or exhaustive description of functionality. No network is accessed.
"""
from __future__ import annotations

import argparse
import csv
from collections import Counter, defaultdict
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys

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
        'verification': 'Source data is historical research and has not been independently verified by this generator. No installed mods, exact artifact pins, permissions or runtime success are inferred.',
    }
    rendered = {
        OUTPUTS[0]: ''.join(dump_json(row) + '\n' for row in entries).encode('utf-8'),
        OUTPUTS[1]: (json.dumps(stats, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode('utf-8'),
        OUTPUTS[2]: ''.join(dump_json(row) + '\n' for row in unresolved).encode('utf-8'),
    }
    return rendered, stats


def build(check=False, force=False):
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
        temporary = path.with_name(path.name + '.tmp')
        with temporary.open('xb') as handle:
            handle.write(output[name])
        os.replace(temporary, path)
    print(dump_json({'status': 'PASS', 'written': mismatches,
                     'records': stats['output_records'], 'unresolved': stats['unresolved_references'],
                     'joins': stats['joins']}))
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
    } for row in found] if summary else found)
    print(json.dumps(output, ensure_ascii=True, indent=2))  # Safe on Windows legacy console encodings.
    return 0 if found else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    make = commands.add_parser('build', help='Build index deterministically from local source CSVs')
    make.add_argument('--check', action='store_true', help='Compare output without modifying files')
    make.add_argument('--force', action='store_true', help='Replace differing generated files after review')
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
        if not 1 <= args.limit <= 100 or not args.query.strip():
            parser.error('Query must not be blank and limit must be between 1 and 100')
        return find(args.query, args.limit, args.summary)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f'ERROR: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
