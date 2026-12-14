"""Compare observed JAR dependency declarations; never infer a selected pack."""
from __future__ import annotations
import argparse
import json
from itertools import combinations
from pathlib import Path
import re
import sys
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
OUTPUT = ROOT / 'docs/research/artifact-compatibility.jsonl'
NUMERIC = re.compile(r'^[0-9]+(?:\.[0-9]+)*$')
NEOFORGE_METADATA = 'META-INF/neoforge.mods.toml'


def numeric(value):
    if not isinstance(value, str) or len(value) > 128 or not NUMERIC.fullmatch(value):
        return None
    parts = value.split('.')
    if any(len(part) > 18 for part in parts):
        return None
    return tuple(int(part) for part in parts)


def compare(a, b):
    width = max(len(a), len(b))
    a, b = a + (0,) * (width - len(a)), b + (0,) * (width - len(b))
    return (a > b) - (a < b)


def in_range(version, expression):
    """Return True/False only for simple numeric interval syntax; else None."""
    if expression is None or expression == '*':
        return True  # NeoForge defaults an omitted range to any version.
    v = numeric(version)
    if v is None or not isinstance(expression, str) or len(expression) < 3:
        return None
    expression = expression.strip()
    if expression[0] not in '[(' or expression[-1] not in '])':
        return None
    body = expression[1:-1]
    if ',' not in body:
        exact = numeric(body)
        return compare(v, exact) == 0 if exact is not None and expression[0] == '[' and expression[-1] == ']' else None
    if body.count(',') != 1:
        return None
    lo, hi = (part.strip() for part in body.split(','))
    low, high = numeric(lo) if lo else None, numeric(hi) if hi else None
    if (lo and low is None) or (hi and high is None):
        return None
    if low is not None and high is not None:
        relation = compare(low, high)
        if relation > 0 or (relation == 0 and (expression[0] == '(' or expression[-1] == ')')):
            return None
    if low is not None and (compare(v, low) < 0 or (compare(v, low) == 0 and expression[0] == '(')):
        return False
    if high is not None and (compare(v, high) > 0 or (compare(v, high) == 0 and expression[-1] == ')')):
        return False
    return True



def known_declared_owners(row):
    """Return IDs actually declared in this candidate; missing metadata proves nothing."""
    ids = row.get('mod_ids')
    versions = row.get('declared_mod_versions')
    listed = {x for x in ids if isinstance(x, str) and x} if isinstance(ids, list) else set()
    versioned = {x for x in versions if isinstance(x, str) and x} if isinstance(versions, dict) else set()
    # When two nonempty metadata views disagree, only corroborated IDs are safe.
    return listed & versioned if listed and versioned else listed or versioned


def unowned_tables(rows, policy):
    """List unbound tables explicitly, after omitting held candidate identities."""
    result = []
    for row in rows:
        if artifact_rights.is_held(row, policy):
            continue
        owners = known_declared_owners(row)
        for key, deps in row.get('declared_dependencies', {}).items():
            if key not in owners:
                result.append({'record_id': row['record_id'], 'sha256': row['sha256'],
                    'source_url': row['source_url'], 'declaring_mod_id': key,
                    'dependency_count': len(deps),
                    'reason': 'owner_not_declared' if owners else 'owner_not_established'})
    return sorted(result, key=lambda x:(x['record_id'], x['sha256'], x['declaring_mod_id']))


def coverage(rows):
    policy = artifact_rights.load_policy_with_backlog(rows)
    held = artifact_rights.held_refs(rows, policy)
    unowned = unowned_tables(rows, policy)
    return {'type':'rights_hold_coverage', 'rights_hold_skipped':held,
            'unowned_dependency_tables':unowned, 'scan_incomplete':bool(held or unowned),
            'scope':'Held candidate declarations and tables whose owners are not established are excluded from comparisons.'}


def build(rows):
    policy = artifact_rights.load_policy_with_backlog(rows)
    rows = [row for row in rows if not artifact_rights.is_held(row, policy)]
    targets = {}
    for row in rows:
        for mod_id, version in row.get('declared_mod_versions', {}).items():
            targets.setdefault(mod_id, []).append((row, version))
    results = []
    for source in rows:
        for declaring_id, deps in source.get('declared_dependencies', {}).items():
            if declaring_id not in known_declared_owners(source):
                continue
            for dep in deps:
                kind = str(dep.get('type', 'required')).lower()
                dep_id = dep.get('modId')
                if not isinstance(dep_id, str) or not dep_id:
                    continue
                candidates = [(row, version) for row, version in targets.get(dep_id, [])
                              if dep_id != declaring_id or (row['record_id'], row['sha256']) != (source['record_id'], source['sha256'])]
                common = {'source_record_id': source['record_id'], 'source_sha256': source['sha256'],
                          'source_url': source['source_url'], 'source_metadata': source.get('dependency_metadata_source'), 'declaring_mod_id': declaring_id,
                          'dependency_mod_id': dep_id, 'dependency_type': kind,
                          'declared_range': dep.get('versionRange'), 'declared_side': dep.get('side', 'BOTH'),
                          'declared_ordering': dep.get('ordering', 'NONE'), 'declared_reason': dep.get('reason'),
                          'scope': 'Pairwise declaration comparison only; candidates are unselected, nested mods and runtime are not resolved.'}
                if not candidates:
                    results.append(dict(common, status='candidate_unobserved', target=None))
                    continue
                for target, version in candidates:
                    tested = in_range(version, dep.get('versionRange'))
                    if (source.get('dependency_metadata_source') != NEOFORGE_METADATA or
                            target.get('dependency_metadata_source') != NEOFORGE_METADATA):
                        status = 'loader_scope_unknown'
                    elif kind not in ('required', 'optional', 'incompatible', 'discouraged'):
                        status = 'dependency_type_unknown'
                    elif kind == 'discouraged':
                        status = ('range_unknown' if tested is None else
                                  'discouraged_if_present' if tested else 'range_does_not_apply')
                    elif tested is None:
                        status = 'range_unknown'
                    elif kind in ('required', 'optional'):
                        status = 'within_declared_range' if tested else 'outside_declared_range_if_present'
                    elif kind == 'incompatible':
                        status = 'declared_incompatible_if_present' if tested else 'range_does_not_apply'
                    else:
                        status = 'dependency_type_unknown'
                    results.append(dict(common, status=status, target={'record_id': target['record_id'],
                        'sha256': target['sha256'], 'source_url': target['source_url'], 'declared_version': version,
                        'metadata_source': target.get('dependency_metadata_source')}))
    for mod_id, providers in targets.items():
        providers = sorted(providers, key=lambda item: (item[0]['record_id'], item[0]['sha256']))
        for (source, source_version), (target, version) in combinations(providers, 2):
            if source['sha256'] == target['sha256']:
                continue
            results.append({'source_record_id': source['record_id'], 'source_sha256': source['sha256'],
                'source_url': source['source_url'], 'source_metadata': source.get('dependency_metadata_source'), 'declaring_mod_id': mod_id,
                'dependency_mod_id': mod_id, 'dependency_type': 'duplicate_mod_id',
                'declared_range': None, 'declared_side': None, 'declared_ordering': None,
                'declared_reason': None, 'status': ('duplicate_mod_id_if_both_selected'
                    if source.get('dependency_metadata_source') == target.get('dependency_metadata_source') == NEOFORGE_METADATA
                    else 'duplicate_mod_id_loader_unknown'),
                'scope': 'Both candidate JARs declare this mod ID; neither is selected. Verify loader behavior and actual selection.',
                'target': {'record_id': target['record_id'], 'sha256': target['sha256'],
                           'source_url': target['source_url'], 'declared_version': version,
                           'metadata_source': target.get('dependency_metadata_source')}})
    return sorted(results, key=lambda x:(x['source_record_id'], x['source_sha256'], x['declaring_mod_id'],
        x['dependency_mod_id'], (x['target'] or {}).get('sha256', ''), (x['target'] or {}).get('record_id', '')))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--write', action='store_true')
    group.add_argument('--check', action='store_true')
    args = parser.parse_args()
    with CATALOG.open(encoding='utf-8') as f:
        rows = [json.loads(line) for line in f if line.strip()]
    coverage_row = coverage(rows)
    contents = ''.join(json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(',', ':')) + '\n' for row in [coverage_row]+build(rows))
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n') != contents:
            print('Artifact comparison is missing or stale.', file=sys.stderr); return 1
        print('Artifact comparison matches catalog.'); return 0
    if args.write:
        OUTPUT.write_text(contents, encoding='utf-8', newline='\n'); print('Wrote', OUTPUT.relative_to(ROOT)); return 0
    print(contents, end=''); return 0


if __name__ == '__main__':
    raise SystemExit(main())
