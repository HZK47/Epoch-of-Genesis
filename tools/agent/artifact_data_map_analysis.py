"""Compare literal values in overlapping NeoForge data maps without executing mods."""
from __future__ import annotations
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import jar_audit
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
OVERLAPS = ROOT / 'docs/research/artifact-resource-overlaps.jsonl'
OUTPUT = ROOT / 'docs/research/artifact-data-map-analysis.jsonl'
MAX_FILE_BYTES = 2 * 1024 * 1024
MAX_VALUE_COUNT = 100_000
MAX_OBSERVATIONS = 500_000
MAX_EXAMPLES = 100
MAX_SAMPLE_BYTES = 4096


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)


def unique_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON object key')
        result[key] = value
    return result


def read_map(row, name, policy=None):
    policy = policy if policy is not None else artifact_rights.load_current_policy()
    artifact_rights.assert_allowed(row, policy)
    path = jar_audit.local_path(row['path'])
    with path.open('rb') as handle:
        actual = hashlib.file_digest(handle, 'sha256').hexdigest()
        if actual != row['sha256']:
            raise ValueError('Catalog hash mismatch')
        handle.seek(0)
        with zipfile.ZipFile(handle) as archive:
            infos = archive.infolist()
            jar_audit.validate_entries(infos)
            matches = [info for info in infos if info.filename == name]
            if len(matches) != 1:
                raise ValueError('Data map path is missing or ambiguous')
            raw = jar_audit.read_limited(archive, matches[0], MAX_FILE_BYTES)
    obj = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_pairs, parse_constant=lambda _: (_ for _ in ()).throw(ValueError('non-finite number')))
    if not isinstance(obj, dict) or not isinstance(obj.get('values', {}), dict):
        raise ValueError('Data map object or values shape is unsupported')
    values = obj.get('values', {})
    if len(values) > MAX_VALUE_COUNT:
        raise ValueError('Data map value count exceeds limit')
    if 'replace' in obj and not isinstance(obj['replace'], bool):
        raise ValueError('Data map replace value is not boolean')
    return {
        'values': values,
        'replace': obj.get('replace', False),
        'removals_present': 'remove' in obj or 'removals' in obj,
        'conditions_present': any(k in obj for k in ('neoforge:conditions', 'forge:conditions', 'fabric:load_conditions')),
        'content_sha256': hashlib.sha256(raw).hexdigest(),
    }


def build(overlaps, catalog):
    policy = artifact_rights.load_policy_with_backlog(catalog)
    lookup = {(r['record_id'], r['sha256']): r for r in catalog}
    if len(lookup) != len(catalog):
        raise ValueError('Duplicate catalog identity')
    result = []
    observations = 0
    for entry in sorted(overlaps, key=lambda x: x.get('path', '')):
        name = entry.get('path', '')
        parts = entry.get('participants', [])
        if '/data_maps/' not in name or not name.endswith('.json') or len({p['record_id'] for p in parts}) < 2:
            continue
        grouped = defaultdict(list)
        participants = []
        for part in sorted(parts, key=lambda p: (p['record_id'], p['sha256'])):
            item = {k: part[k] for k in ('record_id', 'sha256', 'source_url')}
            try:
                parsed = read_map(lookup[(item['record_id'], item['sha256'])], name, policy)
                values = parsed.pop('values')
                if observations + len(values) > MAX_OBSERVATIONS:
                    raise ValueError('Aggregate data map value observation limit exceeded')
                canonical_values = [(key, canonical(value)) for key, value in values.items()]
                observations += len(values)
                item.update(parsed, value_count=len(values))
                for key, value in canonical_values:
                    grouped[key].append((item, value))
            except (KeyError, ValueError, TypeError, OSError, UnicodeError, zipfile.BadZipFile, RecursionError) as exc:
                item['error'] = str(exc)
            participants.append(item)
        shared = 0
        distinct = 0
        examples = []
        for key, values in sorted(grouped.items()):
            if len({item['record_id'] for item, _ in values}) < 2:
                continue
            shared += 1
            variants = defaultdict(list)
            for item, value in values:
                variants[value].append({'record_id': item['record_id'], 'sha256': item['sha256']})
            if len(variants) < 2:
                continue
            distinct += 1
            if len(examples) < MAX_EXAMPLES:
                rendered = []
                for raw, sources in sorted(variants.items()):
                    encoded = raw.encode('utf-8')
                    rendered.append({'literal': json.loads(raw) if len(encoded) <= MAX_SAMPLE_BYTES else None,
                                     'literal_sha256': hashlib.sha256(encoded).hexdigest(),
                                     'literal_omitted_due_to_size': len(encoded) > MAX_SAMPLE_BYTES,
                                     'sources': sources})
                examples.append({'key': key, 'variants': rendered})
        result.append({
            'path': name, 'participants': participants,
            'shared_literal_key_count': shared,
            'shared_keys_with_distinct_literal_values': distinct,
            'different_value_examples': examples,
            'examples_truncated': distinct > len(examples),
            'scan_incomplete': any('error' in p for p in participants),
            'scope': ('Static literal comparisons of unselected candidate files only; candidate alternatives, '
                      'data-pack selection and order, conditions, tag expansion, removals, per-entry replacement, '
                      'custom mergers and runtime behavior are not resolved. Same keys or different values are not proof of a conflict.'),
        })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--write', action='store_true')
    mode.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        catalog = [json.loads(x) for x in CATALOG.read_text(encoding='utf-8').splitlines() if x]
        overlaps = [json.loads(x) for x in OVERLAPS.read_text(encoding='utf-8').splitlines() if x]
        rows = build(overlaps, catalog)
        held = artifact_rights.held_refs(catalog, artifact_rights.load_policy_with_backlog(catalog))
        rows.insert(0, {'type':'rights_hold_coverage', 'scan_incomplete':bool(held), 'rights_hold_skipped':held})
        content = ''.join(canonical(row) + '\n' for row in rows)
        if args.write:
            OUTPUT.write_text(content, encoding='utf-8', newline='\n')
            print('Wrote', len(rows), 'conditional data map analyses.')
        elif args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n', '\n') != content:
                print('Data map analysis is missing or stale.', file=sys.stderr)
                return 1
            print('Data map analysis matches the overlap report and local candidates.')
        else:
            print(content, end='')
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        print('ERROR:', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
