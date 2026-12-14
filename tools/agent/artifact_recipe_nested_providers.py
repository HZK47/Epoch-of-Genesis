"""Annotate outer recipe-namespace leads with possible embedded mod-ID providers.

This joins existing bounded static reports only; it never opens a mod archive.
A matching nested mod ID is a lead, not proof of namespace ownership, loader
selection, registry contents, recipe activation, or runtime compatibility.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
NAMESPACES = ROOT / 'docs/research/artifact-recipe-namespace-leads.jsonl'
INVENTORY = ROOT / 'docs/research/artifact-nested-inventory.jsonl'
OUTPUT = ROOT / 'docs/research/artifact-recipe-nested-providers.jsonl'
MAX_BYTES = 64 * 1024 * 1024
MAX_CANDIDATES = 10000
MAX_NESTED_PER_PARENT = 256
MAX_LEADS_PER_CANDIDATE = 100
MAX_PROVIDERS_PER_LEAD = 32
META = 'META-INF/neoforge.mods.toml'


def read_jsonl(path):
    if path.stat().st_size > MAX_BYTES: raise ValueError('input exceeds byte limit: ' + str(path))
    raw = path.read_bytes()
    if len(raw) > MAX_BYTES: raise ValueError('input exceeds byte limit: ' + str(path))
    def reject_constant(_): raise ValueError('non-finite JSON number')
    rows = [json.loads(line, object_pairs_hook=artifact_rights.unique_pairs, parse_constant=reject_constant)
            for line in raw.decode('utf-8-sig').splitlines() if line.strip()]
    if len(rows) > MAX_CANDIDATES + 1: raise ValueError('input row limit exceeded')
    return rows, hashlib.sha256(raw.replace(b'\r\n', b'\n')).hexdigest()


def canonical_catalog(rows):
    return hashlib.sha256(''.join(json.dumps(r, sort_keys=True, ensure_ascii=False, separators=(',', ':')) + '\n' for r in rows).encode('utf-8')).hexdigest()


def build(catalog, namespaces, inventory, fingerprints, policy=None):
    if len(catalog) > MAX_CANDIDATES or not namespaces: raise ValueError('invalid catalog or namespace size')
    policy = policy if policy is not None else artifact_rights.load_policy_with_backlog(catalog)
    parents = {(r['record_id'], r['sha256']): r for r in catalog}
    if len(parents) != len(catalog): raise ValueError('duplicate catalog identity')
    head, entries = namespaces[0], namespaces[1:]
    if head.get('type') != 'coverage' or head.get('schema') != 'eog-recipe-namespace-leads/v1' or head.get('catalog_sha256_canonical') != canonical_catalog(catalog):
        raise ValueError('recipe namespace report differs from catalog')
    seen, providers, skipped_nested = set(), {}, []
    for parent in inventory:
        key = (parent['record_id'], parent['parent_sha256'])
        if key not in parents or key in seen: raise ValueError('nested inventory identities differ from catalog')
        seen.add(key); original = parents[key]
        if parent.get('parent_source_url') != original.get('source_url'): raise ValueError('nested inventory source differs from catalog')
        if artifact_rights.is_held(original, policy): continue
        children = parent.get('nested')
        if not isinstance(children, list) or len(children) > MAX_NESTED_PER_PARENT: raise ValueError('invalid nested list')
        for child in children:
            digest = child.get('sha256')
            if not digest: continue
            ref = {'record_id': original['record_id'], 'sha256': digest}
            if artifact_rights.is_held(ref, policy):
                skipped_nested.append({'record_id': original['record_id'], 'parent_sha256': original['sha256'], 'path': child['path'], 'sha256': digest})
                continue
            metadata = child.get('metadata', {}).get(META)
            if not isinstance(metadata, dict): continue
            mods = metadata.get('mods', [])
            if not isinstance(mods, list): raise ValueError('invalid embedded mods list')
            for mod in mods:
                if not isinstance(mod, dict) or not isinstance(mod.get('modId'), str): continue
                ident = mod['modId']
                item = {'record_id': original['record_id'], 'parent_sha256': original['sha256'],
                        'parent_source_url': original['source_url'], 'nested_path': child['path'],
                        'nested_sha256': digest, 'mod_id': ident, 'declared_version': mod.get('version'),
                        'parent_inventory_incomplete': bool(parent.get('scan_incomplete'))}
                providers.setdefault(ident, []).append(item)
    if seen != set(parents): raise ValueError('nested inventory is missing catalog identities')
    seen, findings = set(), []
    for entry in entries:
        key = (entry['record_id'], entry['sha256'])
        if key not in parents or key in seen: raise ValueError('recipe candidate identities differ from catalog')
        seen.add(key); original = parents[key]
        if entry.get('source_url') != original.get('source_url'): raise ValueError('recipe candidate source differs from catalog')
        if artifact_rights.is_held(original, policy) or entry.get('status') != 'scanned': continue
        leads = entry.get('namespace_leads', [])
        if not isinstance(leads, list) or len(leads) > MAX_LEADS_PER_CANDIDATE: raise ValueError('invalid namespace leads')
        for lead in leads:
            namespace = lead['namespace']
            matches = providers.get(namespace, [])
            if not matches: continue
            matches = sorted(matches, key=lambda x: (x['record_id'] != original['record_id'] or x['parent_sha256'] != original['sha256'], x['record_id'], x['parent_sha256'], x['nested_path'], x['nested_sha256']))
            same = sum(x['record_id'] == original['record_id'] and x['parent_sha256'] == original['sha256'] for x in matches)
            findings.append({'type': 'nested_provider_lead', 'record_id': original['record_id'],
                'sha256': original['sha256'], 'source_url': original['source_url'], 'namespace': namespace,
                'recipe_files': lead['recipe_files'], 'files_without_recognized_root_condition': lead['files_without_recognized_root_condition'],
                'potential_provider_count': len(matches), 'same_parent_provider_count': same,
                'providers_truncated': max(0, len(matches) - MAX_PROVIDERS_PER_LEAD),
                'potential_providers': matches[:MAX_PROVIDERS_PER_LEAD],
                'scope': 'Observed mod ID in an embedded candidate matches a lexical namespace. Candidates are unselected; namespace ownership, registration, loader selection, conditions and runtime remain unverified.'})
    if seen != set(parents): raise ValueError('recipe namespace report is missing catalog identities')
    findings.sort(key=lambda x: (x['record_id'], x['sha256'], x['namespace']))
    held = artifact_rights.held_refs(catalog, policy)
    incomplete_parents = sum(bool(r.get('scan_incomplete')) for r in inventory)
    namespace_incomplete = sum(bool(r.get('scan_incomplete')) for r in entries)
    summary = {'type': 'coverage', 'schema': 'eog-recipe-nested-provider-leads/v1',
       'catalog_sha256_lf': fingerprints['catalog'], 'namespace_report_sha256_lf': fingerprints['namespaces'],
       'nested_inventory_sha256_lf': fingerprints['inventory'], 'catalog_candidates': len(catalog),
       'matched_candidate_namespace_groups': len(findings), 'same_parent_groups': sum(x['same_parent_provider_count'] > 0 for x in findings),
       'inventory_incomplete_parents': incomplete_parents, 'namespace_incomplete_candidates': namespace_incomplete,
       'rights_hold_skipped': held, 'rights_hold_nested_skipped': sorted(skipped_nested, key=lambda x:(x['record_id'],x['parent_sha256'],x['path'])),
       'scan_incomplete': bool(held or skipped_nested or incomplete_parents or namespace_incomplete or any(x['providers_truncated'] for x in findings)),
       'limits': {'input_bytes': MAX_BYTES, 'catalog_candidates': MAX_CANDIDATES, 'nested_per_parent': MAX_NESTED_PER_PARENT, 'leads_per_candidate': MAX_LEADS_PER_CANDIDATE, 'providers_per_lead': MAX_PROVIDERS_PER_LEAD},
       'scope': 'Join existing outer recipe namespace leads and one-level embedded metadata. No archive is opened. Reproduce both inputs from their matching cache before relying on this join; no missing namespace, selected library, or runtime compatibility is established.'}
    return [summary] + findings


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__); g = p.add_mutually_exclusive_group(required=True); g.add_argument('--write', action='store_true'); g.add_argument('--check', action='store_true'); args = p.parse_args(argv)
    try:
        catalog, c = read_jsonl(CATALOG); namespaces, n = read_jsonl(NAMESPACES); inventory, i = read_jsonl(INVENTORY)
        result = build(catalog, namespaces, inventory, {'catalog': c, 'namespaces': n, 'inventory': i})
        text = ''.join(json.dumps(r, sort_keys=True, ensure_ascii=False, separators=(',', ':')) + '\n' for r in result)
        if args.write:
            OUTPUT.write_text(text, encoding='utf-8', newline='\n'); print('Wrote', len(result)-1, 'conditional nested-provider leads.')
        elif not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n', '\n') != text:
            raise ValueError('Nested-provider report missing or stale')
        else: print('Nested-provider report matches its static inputs.')
        return 0
    except (OSError, ValueError, KeyError, TypeError, UnicodeError) as exc:
        print('ERROR:', str(exc), file=sys.stderr); return 1

if __name__ == '__main__': raise SystemExit(main())
