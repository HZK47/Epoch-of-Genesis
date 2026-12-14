"""Inventory one level of embedded JARs from catalogued research candidates.

No archive member is extracted or executed. Findings are static, bounded clues;
NeoForge jar-in-jar selection, nested dependencies and compatibility are not resolved.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
import sys
import tomllib
import zipfile

import jar_audit
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
OUTPUT = ROOT / 'docs/research/artifact-nested-inventory.jsonl'
OVERLAPS = ROOT / 'docs/research/artifact-nested-overlaps.jsonl'
MAX_NESTED = 64 * 1024 * 1024
MAX_PARENT_NESTED = 256 * 1024 * 1024
MAX_MEMBERS = 256
MAX_INNER_ENTRIES = 25000
MAX_INNER_EXPANDED = 512 * 1024 * 1024
MAX_CLASSES = 1200
MAX_CLASS_BYTES = 64 * 1024 * 1024
MAX_DECLARATIONS = 5000


def inspect_parent(row, policy=None):
    policy = policy if policy is not None else artifact_rights.load_policy_with_backlog()
    artifact_rights.assert_allowed(row, policy)
    path = jar_audit.local_path(row['path'])
    before = path.stat()
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != row['sha256']:
        raise ValueError('Catalog hash mismatch: ' + row['record_id'])
    result = {'record_id': row['record_id'], 'name': row.get('name', row.get('artifact', row['record_id'])), 'parent_sha256': actual,
              'parent_source_url': row['source_url'], 'nested': [], 'errors': [],
              'declaration_errors': [], 'scan_incomplete': False,
              'limits': 'One embedded level only; metadata and bounded outer bytecode signals, no nested dependency resolution or runtime test.'}
    with zipfile.ZipFile(path) as outer:
        infos = outer.infolist()
        jar_audit.validate_entries(infos)
        result['duplicate_documentation_entries'] = jar_audit.duplicate_documentation(infos)
        native = sorted(i.filename for i in infos if not i.is_dir() and jar_audit.is_native_bundle(i.filename))
        if native:
            result['outer_uninspected_native_bundles'] = native
            result['scan_incomplete'] = True
        bulk = sorted(i.filename for i in infos if not i.is_dir() and jar_audit.is_uninspected_bulk_data(i.filename))
        if bulk:
            result['outer_uninspected_bulk_data'] = bulk
            result['scan_incomplete'] = True
        files = {x.filename: x for x in infos}
        declarations = {}
        declaration_path = 'META-INF/jarjar/metadata.json'
        if declaration_path in files:
            try:
                obj = json.loads(jar_audit.read_limited(outer, files[declaration_path], jar_audit.MAX_METADATA).decode('utf-8-sig'))
                if not isinstance(obj, dict):
                    raise ValueError('Invalid jar-in-jar metadata object')
                items = obj.get('jars', [])
                if not isinstance(items, list) or len(items) > MAX_DECLARATIONS:
                    raise ValueError('Invalid or excessive jar-in-jar declarations')
                for item in items:
                    if not isinstance(item, dict) or not isinstance(item.get('path'), str):
                        raise ValueError('Invalid jar-in-jar declaration')
                    if item['path'] in declarations:
                        raise ValueError('Duplicate jar-in-jar declaration path')
                    declarations[item['path']] = item
            except (ValueError, UnicodeError, zipfile.BadZipFile, RecursionError) as exc:
                result['declaration_errors'].append(str(exc)); result['scan_incomplete'] = True
        members = sorted((i for i in infos if not i.is_dir() and i.filename.lower().endswith('.jar')), key=lambda x:x.filename)
        for declared in sorted(set(declarations) - {x.filename for x in members}):
            result['declaration_errors'].append('Declared nested JAR absent: ' + declared)
            result['scan_incomplete'] = True
        total = 0
        for number, member in enumerate(members):
            entry = {'path':member.filename, 'size_bytes':member.file_size,
                     'declaration':declarations.get(member.filename), 'sha256':None,
                     'metadata':{}, 'class_scan':None, 'nested_archives':[], 'uninspected_native_bundles':[], 'uninspected_bulk_data':[], 'errors':[]}
            result['nested'].append(entry)
            if number >= MAX_MEMBERS or member.file_size > MAX_NESTED or total + member.file_size > MAX_PARENT_NESTED:
                entry['errors'].append('Nested archive skipped due to resource limits')
                result['scan_incomplete'] = True
                continue
            total += member.file_size
            try:
                raw = jar_audit.read_limited(outer, member, MAX_NESTED)
                entry['sha256'] = hashlib.sha256(raw).hexdigest()
                # A permitted parent can embed bytes matching a held artifact.
                artifact_rights.assert_allowed({'record_id': row['record_id'], 'sha256': entry['sha256']}, policy)
                with zipfile.ZipFile(io.BytesIO(raw)) as inner:
                    inner_infos = inner.infolist()
                    expanded = jar_audit.validate_entries(inner_infos)
                    entry['duplicate_documentation_entries'] = jar_audit.duplicate_documentation(inner_infos)
                    if len(inner_infos) > MAX_INNER_ENTRIES or expanded > MAX_INNER_EXPANDED:
                        raise ValueError('Nested archive exceeds inner limits')
                    counts = Counter(); scanned = attempted = skipped = used = 0
                    for info in sorted(inner_infos, key=lambda x:x.filename):
                        if info.is_dir(): continue
                        name = info.filename
                        if name in jar_audit.METADATA:
                            try:
                                data = jar_audit.read_limited(inner, info, jar_audit.MAX_METADATA)
                                if name.endswith('.toml'): content = tomllib.loads(data.decode('utf-8-sig'))
                                elif name.endswith('.json'): content = json.loads(data.decode('utf-8-sig'))
                                else: content = data.decode('utf-8', errors='replace')
                                entry['metadata'][name] = content
                            except (ValueError, UnicodeError, zipfile.BadZipFile, RecursionError) as exc:
                                entry['errors'].append(name + ': ' + str(exc)); result['scan_incomplete'] = True
                        if name.lower().endswith('.jar'): entry['nested_archives'].append(name)
                        if jar_audit.is_native_bundle(name): entry['uninspected_native_bundles'].append(name)
                        if jar_audit.is_uninspected_bulk_data(name): entry['uninspected_bulk_data'].append(name)
                        if not name.endswith('.class'): continue
                        if attempted >= MAX_CLASSES or info.file_size > jar_audit.MAX_CLASS or used + info.file_size > MAX_CLASS_BYTES:
                            skipped += 1; continue
                        attempted += 1; used += info.file_size
                        try:
                            strings = jar_audit.class_utf8(jar_audit.read_limited(inner, info, jar_audit.MAX_CLASS)); scanned += 1
                            for category, prefixes in jar_audit.SIGNALS.items():
                                if any(any(prefix in s for prefix in prefixes) for s in strings): counts[category] += 1
                        except (ValueError, zipfile.BadZipFile) as exc:
                            entry['errors'].append(name + ': ' + str(exc)); result['scan_incomplete'] = True
                    entry['class_scan'] = {'attempted':attempted,'scanned':scanned,'skipped_due_to_limits':skipped,
                                           'class_bytes_attempted':used,'max_classes':MAX_CLASSES,
                                           'max_class_bytes':MAX_CLASS_BYTES,'signal_counts':dict(sorted(counts.items()))}
                    if skipped or entry['nested_archives'] or entry['uninspected_native_bundles'] or entry['uninspected_bulk_data']: result['scan_incomplete'] = True
            except (ValueError, OSError, zipfile.BadZipFile, NotImplementedError) as exc:
                entry['errors'].append(str(exc)); result['scan_incomplete'] = True
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('Parent JAR changed during inspection')
    return result


def find_shared(rows, policy=None):
    """Report declared shared Maven coordinates; this does not resolve loader selection."""
    policy = policy if policy is not None else artifact_rights.load_policy_with_backlog()
    groups = {}
    for parent in rows:
        for nested in parent['nested']:
            sha = nested.get('sha256')
            if sha and artifact_rights.is_held({'record_id':parent['record_id'],'sha256':sha}, policy): continue
            declaration = nested.get('declaration')
            if not isinstance(declaration, dict): continue
            identifier, version = declaration.get('identifier'), declaration.get('version')
            if not isinstance(identifier, dict) or not isinstance(version, dict): continue
            group, artifact = identifier.get('group'), identifier.get('artifact')
            if not isinstance(group, str) or not isinstance(artifact, str): continue
            key = (group, artifact)
            groups.setdefault(key, []).append({'record_id':parent['record_id'], 'parent_sha256':parent['parent_sha256'],
                'nested_path':nested['path'], 'nested_sha256':nested['sha256'],
                'declared_version':version.get('artifactVersion'), 'declared_range':version.get('range')})
    output = []
    for (group, artifact), instances in sorted(groups.items()):
        if len({x['parent_sha256'] for x in instances}) < 2: continue
        instances.sort(key=lambda x:(x['record_id'],x['parent_sha256'],x['nested_path']))
        output.append({'group':group,'artifact':artifact,'instances':instances,
          'interpretation':'Shared declared coordinates are a review lead, not evidence of a conflict or successful loader negotiation; candidates are unselected.'})
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write', action='store_true'); parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if args.write == args.check: parser.error('Specify exactly one of --write or --check')
    try:
        rows = [json.loads(line) for line in CATALOG.read_text(encoding='utf-8').splitlines() if line]
        policy = artifact_rights.load_policy_with_backlog(rows)
        data = []
        for row in rows:
            if artifact_rights.is_held(row, policy):
                data.append({'record_id':row['record_id'], 'name':row.get('name', row['record_id']),
                             'parent_sha256':row['sha256'], 'parent_source_url':row['source_url'],
                             'nested':[], 'errors':['rights review hold; artifact content not inspected'],
                             'declaration_errors':[], 'scan_incomplete':True,
                             'inspection_status':'rights_review_hold',
                             'limits':'Embedded JARs and dependencies are unknown because the parent was not inspected.'})
            else:
                data.append(inspect_parent(row, policy))
        def encode_extra(value):
            if hasattr(value, 'isoformat'): return value.isoformat()
            raise TypeError('Unsupported metadata value')
        output = ''.join(json.dumps(x, ensure_ascii=False, sort_keys=True, default=encode_extra) + '\n' for x in data)
        held_parents = artifact_rights.held_refs(rows,policy)
        held_children = sorted([{'record_id':r['record_id'],'parent_sha256':r['parent_sha256'],'nested_path':n['path'],'nested_sha256':n['sha256']}
                                for r in data for n in r['nested'] if n.get('sha256') and
                                artifact_rights.is_held({'record_id':r['record_id'],'sha256':n['sha256']},policy)],
                               key=lambda x:(x['record_id'],x['parent_sha256'],x['nested_path']))
        coverage = {'type':'rights_hold_coverage', 'scan_incomplete':bool(held_parents or held_children),
                    'rights_hold_skipped':held_parents,
                    'scope':'Shared coordinate report omits held parent content; no missing overlap is ruled out.'}
        if held_children:
            coverage['rights_hold_nested_skipped'] = held_children
            coverage['scope'] = 'Shared coordinate report omits held parent and embedded content; no missing overlap is ruled out.'
        overlap_rows = [coverage] + find_shared(data, policy)
        overlap_output = ''.join(json.dumps(x, ensure_ascii=False, sort_keys=True) + '\n' for x in overlap_rows)
        if args.write:
            OUTPUT.write_text(output, encoding='utf-8', newline='\n')
            OVERLAPS.write_text(overlap_output, encoding='utf-8', newline='\n')
            print('Wrote',len(data),'parents,',sum(len(x['nested']) for x in data),'embedded JARs and',len(find_shared(data, policy)),'shared coordinates')
        elif (not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8') != output or
              not OVERLAPS.exists() or OVERLAPS.read_text(encoding='utf-8') != overlap_output):
            print('Nested inventory or overlap report differs from catalog/cache',file=sys.stderr); return 1
        else: print('Nested inventory and overlaps match catalog and locally cached JARs')
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print('ERROR: '+str(exc),file=sys.stderr); return 1


if __name__ == '__main__':
    raise SystemExit(main())
