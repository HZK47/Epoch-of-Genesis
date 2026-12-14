"""Bounded, conditional NeoForge ordering-cycle analysis. Never runs mod code."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import artifact_rights
import artifact_compat
import sys

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
OUTPUT = ROOT / 'docs/research/artifact-order-cycles.jsonl'
LIMITS = {'catalog_bytes': 32*1024*1024, 'candidates': 10000, 'nodes': 25000,
          'declarations': 100000, 'edge_evidence': 100000, 'component_nodes': 250,
          'cycle_length': 12, 'expansions': 1000000, 'cycle_witnesses': 10000}

def strict_pairs(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj: raise ValueError('duplicate JSON key: ' + k)
        obj[k] = v
    return obj

def invalid_number(s):
    raise ValueError('non-finite number: ' + s)

def load_catalog(path):
    if path.stat().st_size > LIMITS['catalog_bytes']: raise ValueError('catalog size limit exceeded')
    raw = path.read_bytes()
    if len(raw) > LIMITS['catalog_bytes']: raise ValueError('catalog size limit exceeded')
    canonical = raw.replace(b'\r\n', b'\n')
    rows = []
    for line in canonical.decode('utf-8-sig').splitlines():
        if not line.strip(): continue
        row = json.loads(line, object_pairs_hook=strict_pairs, parse_constant=invalid_number)
        if not isinstance(row, dict): raise ValueError('catalog row must be an object')
        rows.append(row)
        if len(rows) > LIMITS['candidates']: raise ValueError('candidate limit exceeded')
    return rows, hashlib.sha256(canonical).hexdigest()

def components(nodes, adj):
    reverse = defaultdict(set)
    for u in nodes:
        for v in adj.get(u, ()): reverse[v].add(u)
    seen, order = set(), []
    for root in sorted(nodes):
        if root in seen: continue
        seen.add(root)
        stack = [(root, iter(sorted(adj.get(root, ()))))]
        while stack:
            u, it = stack[-1]
            v = next(it, None)
            if v is None:
                stack.pop()
                order.append(u)
            elif v not in seen:
                seen.add(v)
                stack.append((v, iter(sorted(adj.get(v, ())))))
    seen.clear()
    out = []
    for root in reversed(order):
        if root in seen: continue
        todo, group = [root], []
        seen.add(root)
        while todo:
            u = todo.pop()
            group.append(u)
            for v in sorted(reverse.get(u, ()), reverse=True):
                if v not in seen:
                    seen.add(v)
                    todo.append(v)
        if len(group) > 1 or root in adj.get(root, ()): out.append(sorted(group))
    return sorted(out)

def analyze(rows, digest):
    policy=artifact_rights.load_policy_with_backlog(rows)
    held=artifact_rights.held_refs(rows,policy)
    total_candidates=len(rows)
    rows=[row for row in rows if not artifact_rights.is_held(row,policy)]
    counts, vertices, providers, identities = Counter(), {}, defaultdict(list), set()
    for row in rows:
        record, sha, url, mods = (row.get('record_id'), row.get('sha256'),
                                  row.get('source_url'), row.get('mod_ids'))
        if not all(isinstance(x, str) and x for x in (record, sha, url)) or not isinstance(mods, list):
            raise ValueError('invalid candidate identity')
        if (record, sha) in identities: raise ValueError('duplicate candidate identity')
        identities.add((record, sha))
        if row.get('dependency_metadata_source') != 'META-INF/neoforge.mods.toml':
            counts['unsupported_metadata_candidates'] += 1
            continue
        for mod in mods:
            if not isinstance(mod, str) or not mod: raise ValueError('invalid mod ID')
            if mod not in artifact_compat.known_declared_owners(row):
                counts['inconsistent_owner_metadata_ids'] += 1
                continue
            v = (record, sha, mod)
            if v in vertices: raise ValueError('duplicate candidate mod ID')
            vertices[v] = {'record_id': record, 'sha256': sha, 'mod_id': mod,
                           'name': row.get('name'), 'source_url': url}
            providers[mod].append(v)
            if len(vertices) > LIMITS['nodes']: raise ValueError('node limit exceeded')
    graphs = {s: defaultdict(lambda: defaultdict(list)) for s in ('CLIENT', 'SERVER')}
    for row in sorted(rows, key=lambda r: (r['record_id'], r['sha256'])):
        if row.get('dependency_metadata_source') != 'META-INF/neoforge.mods.toml': continue
        declarations = row.get('declared_dependencies', {})
        if not isinstance(declarations, dict): raise ValueError('invalid dependency map')
        for owner, deps in sorted(declarations.items()):
            if not isinstance(owner, str) or not isinstance(deps, list): raise ValueError('invalid owner/dependencies')
            source = (row['record_id'], row['sha256'], owner)
            if source not in vertices:
                counts['unmatched_owner_groups'] += 1
                continue
            for index, dep in enumerate(deps):
                counts['declarations_seen'] += 1
                if counts['declarations_seen'] > LIMITS['declarations']: raise ValueError('declaration limit exceeded')
                if not isinstance(dep, dict):
                    counts['unsupported_declarations'] += 1
                    continue
                ordering, side, kind, target_id = (dep.get('ordering', 'NONE'), dep.get('side', 'BOTH'),
                                                   dep.get('type', 'required'), dep.get('modId'))
                if ordering == 'NONE':
                    counts['unordered_declarations'] += 1
                    continue
                if ordering not in ('BEFORE', 'AFTER') or side not in ('BOTH', 'CLIENT', 'SERVER') or kind not in ('required', 'optional') or not isinstance(target_id, str) or not target_id:
                    counts['unsupported_ordered_declarations'] += 1
                    continue
                counts['supported_ordered_declarations'] += 1
                targets = sorted(providers.get(target_id, ()))
                if not targets:
                    counts['ordered_declarations_without_observed_provider'] += 1
                    continue
                for target in targets:
                    if source[0] == target[0] and source[1] != target[1]:
                        counts['incompatible_alternative_edges_suppressed'] += 1
                        continue
                    before, after = (source, target) if ordering == 'BEFORE' else (target, source)
                    evidence = {'owner': vertices[source], 'dependency_mod_id': target_id,
                                'dependency_index': index, 'ordering': ordering, 'side': side,
                                'type': kind, 'version_range': dep.get('versionRange')}
                    for physical in ('CLIENT', 'SERVER') if side == 'BOTH' else (side,):
                        graphs[physical][before][after].append(evidence)
                        counts['side_specific_edge_evidence'] += 1
                        if counts['side_specific_edge_evidence'] > LIMITS['edge_evidence']: raise ValueError('edge evidence limit exceeded')
    edges, cycles, side_scc = [], [], {}
    budget = {'expansions': 0, 'length_limited_paths': 0, 'oversized_components': 0,
              'cycle_limit_reached': False, 'expansion_limit_reached': False}
    for side in ('CLIENT', 'SERVER'):
        graph = graphs[side]
        adj = {u: set(vs) for u, vs in graph.items()}
        side_nodes = set(adj)
        for vs in adj.values(): side_nodes.update(vs)
        groups = components(side_nodes, adj)
        side_scc[side] = len(groups)
        for u in sorted(graph):
            for v in sorted(graph[u]):
                edges.append({'type': 'order_edge', 'side': side, 'before': vertices[u],
                              'after': vertices[v], 'declarations': graph[u][v]})
        for group in groups:
            if len(group) > LIMITS['component_nodes']:
                budget['oversized_components'] += 1
                continue
            members = set(group)
            for start in group:
                path, visited = [start], {start}
                by_record, by_mod = {start[0]: start[1]}, {start[2]: (start[0], start[1])}
                def walk(u):
                    if budget['expansions'] >= LIMITS['expansions']:
                        budget['expansion_limit_reached'] = True
                        return
                    budget['expansions'] += 1
                    for v in sorted(adj.get(u, ()) & members):
                        if budget['cycle_limit_reached'] or budget['expansion_limit_reached']: return
                        if v == start:
                            refs = path + [start]
                            cycles.append({'type': 'possible_ordering_cycle', 'side': side,
                              'vertices': [vertices[x] for x in path],
                              'edges': [{'before_mod_id': a[2], 'after_mod_id': b[2],
                                         'declarations': graph[a][b]} for a,b in zip(refs, refs[1:])],
                              'interpretation': 'Conditional candidate ordering cycle only; selection, physical sides, dependency versions, loader details and runtime are unresolved.'})
                            if len(cycles) >= LIMITS['cycle_witnesses']: budget['cycle_limit_reached'] = True
                            continue
                        if v <= start or v in visited: continue
                        if (v[0] in by_record and by_record[v[0]] != v[1]) or (v[2] in by_mod and by_mod[v[2]] != (v[0], v[1])):
                            counts['incompatible_alternative_paths_suppressed'] += 1
                            continue
                        if len(path) >= LIMITS['cycle_length']:
                            budget['length_limited_paths'] += 1
                            continue
                        old_r, old_m = by_record.get(v[0]), by_mod.get(v[2])
                        by_record[v[0]], by_mod[v[2]] = v[1], (v[0], v[1])
                        path.append(v)
                        visited.add(v)
                        walk(v)
                        visited.remove(v)
                        path.pop()
                        if old_r is None: del by_record[v[0]]
                        else: by_record[v[0]] = old_r
                        if old_m is None: del by_mod[v[2]]
                        else: by_mod[v[2]] = old_m
                walk(start)
                if budget['cycle_limit_reached'] or budget['expansion_limit_reached']: break
            if budget['cycle_limit_reached'] or budget['expansion_limit_reached']: break
        if budget['cycle_limit_reached'] or budget['expansion_limit_reached']: break
    incomplete = bool(budget['length_limited_paths'] or budget['oversized_components'] or
                      budget['cycle_limit_reached'] or budget['expansion_limit_reached'] or
                      counts['unsupported_metadata_candidates'] or counts['unsupported_ordered_declarations'] or
                      counts['unsupported_declarations'] or counts['unmatched_owner_groups'] or counts['inconsistent_owner_metadata_ids'] or
                      counts['ordered_declarations_without_observed_provider'])
    summary = {'type': 'coverage', 'schema': 'eog-conditional-ordering-cycles/v1',
               'catalog_sha256_lf_canonical': digest, 'catalog_candidates': total_candidates,
               'rights_hold_skipped': held,
               'unowned_dependency_tables': artifact_compat.unowned_tables([r for r in rows if r.get('dependency_metadata_source') == artifact_compat.NEOFORGE_METADATA], policy),
               'candidate_mod_nodes': len(vertices), 'counts': dict(sorted(counts.items())),
               'side_specific_unique_edges': len(edges), 'cyclic_components': side_scc,
               'cycle_witnesses': len(cycles), 'budget_used': budget, 'scan_incomplete': bool(incomplete or held),
               'limits': LIMITS, 'semantics_source': 'https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/',
               'limitations': ['Only explicit outer NeoForge metadata is considered; nested JARs and other loaders are omitted.',
                   'Candidates are unselected and include excluded and alternative entries; a cycle is not an established pack conflict.',
                   'Optional and required declarations depend on target presence; dependency ranges are recorded but not resolved.',
                   'Physical mod sides, conditional loading, overrides, loader-specific ordering details and runtime are not evaluated.',
                   'Unsupported declarations, missing providers, limited cycles and omitted nested JARs can hide ordering problems.']}
    return [summary] + edges + cycles

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--write', action='store_true')
    group.add_argument('--check', action='store_true')
    args = parser.parse_args(argv)
    try:
        rows, digest = load_catalog(CATALOG)
        records = analyze(rows, digest)
        text = ''.join(json.dumps(r, ensure_ascii=True, sort_keys=True, separators=(',', ':')) + '\n' for r in records)
        if args.write:
            tmp = OUTPUT.with_name(OUTPUT.name + '.tmp')
            with tmp.open('x', encoding='utf-8', newline='\n') as f: f.write(text)
            tmp.replace(OUTPUT)
            print('Wrote', len(records)-1, 'ordering edges/cycles.')
        elif args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n', '\n') != text:
                print('ERROR: order-cycle report missing or stale', file=sys.stderr)
                return 1
            print('Order-cycle report matches catalog.')
        else:
            print(text, end='')
        return 0
    except (ValueError, OSError, UnicodeError, TypeError) as exc:
        print('ERROR:', exc, file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
