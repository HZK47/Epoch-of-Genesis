"""Compare observed NeoForge dependency declarations with embedded JAR metadata.

Pairwise static leads only: candidates and embedded versions are not selected,
and loader negotiation, sides, config, transitive closure and runtime are unverified.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import artifact_rights
import sys
import artifact_compat

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
INVENTORY=ROOT/'docs/research/artifact-nested-inventory.jsonl'
OUTPUT=ROOT/'docs/research/artifact-nested-compatibility.jsonl'
META='META-INF/neoforge.mods.toml'


def dependency_kind(dep):
    # NeoForge 1.21.1 documents type=required by default. A legacy Forge
    # mandatory field does not by itself establish an optional NeoForge edge.
    value=dep.get('type','required')
    return value.lower() if isinstance(value,str) else 'unknown'


def classify(kind, version, expression):
    tested=artifact_compat.in_range(version,expression)
    if kind not in ('required','optional','incompatible','discouraged'): return 'dependency_type_unknown'
    if tested is None: return 'range_unknown'
    if kind in ('required','optional'): return 'within_declared_range' if tested else 'outside_declared_range_if_present'
    if kind=='incompatible': return 'declared_incompatible_if_present' if tested else 'range_does_not_apply'
    return 'discouraged_if_present' if tested else 'range_does_not_apply'


def collect_nodes(catalog, inventory, policy):
    parent={(r['record_id'],r['sha256']):r for r in catalog}
    if len(parent)!=len(catalog): raise ValueError('Duplicate parent catalog identity')
    nodes=[]
    for r in catalog:
        if artifact_rights.is_held(r,policy): continue
        if r.get('dependency_metadata_source')!=META: continue
        nodes.append({'record_id':r['record_id'],'parent_sha256':r['sha256'],'parent_source_url':r['source_url'],
                      'nested_path':None,'nested_sha256':None,'mods':{k:v for k,v in r.get('declared_mod_versions',{}).items() if k in artifact_compat.known_declared_owners(r)},'owners':artifact_compat.known_declared_owners(r),'dependencies':r.get('declared_dependencies',{})})
    seen=set()
    for inv in inventory:
        key=(inv['record_id'],inv['parent_sha256'])
        if key not in parent or key in seen: raise ValueError('Nested inventory and catalog identities differ')
        seen.add(key);src=parent[key]
        if artifact_rights.is_held(src,policy): continue
        for nested in inv['nested']:
            sha=nested.get('sha256')
            if not sha: continue
            # Old inventory files may contain metadata collected before a hold.
            if artifact_rights.is_held({'record_id':src['record_id'],'sha256':sha},policy): continue
            meta=nested.get('metadata',{}).get(META)
            if not isinstance(meta,dict): continue
            mods={m['modId']:m.get('version') for m in meta.get('mods',[]) if isinstance(m,dict) and isinstance(m.get('modId'),str)}
            deps=meta.get('dependencies',{})
            if not isinstance(deps,dict): continue
            nodes.append({'record_id':src['record_id'],'parent_sha256':src['sha256'],'parent_source_url':src['source_url'],
                          'nested_path':nested['path'],'nested_sha256':nested['sha256'],'mods':mods,'owners':set(mods),'dependencies':deps})
    if seen != set(parent): raise ValueError('Nested inventory is missing catalog parents')
    return nodes


def build(catalog, inventory, policy=None):
    policy=policy if policy is not None else artifact_rights.load_policy_with_backlog(catalog)
    nodes=collect_nodes(catalog, inventory, policy)
    targets={}
    for n in nodes:
        for mod_id,version in n['mods'].items():targets.setdefault(mod_id,[]).append((n,version))
    results=[]
    def ref(n):return {k:n[k] for k in ('record_id','parent_sha256','parent_source_url','nested_path','nested_sha256')}
    for source in nodes:
        for mod_id,deps in source['dependencies'].items():
            if mod_id not in source['owners'] or not isinstance(deps,list):continue
            for dep in deps:
                if not isinstance(dep,dict) or not isinstance(dep.get('modId'),str):continue
                for target,version in targets.get(dep['modId'],[]):
                    if source is target or (source['nested_path'] is None and target['nested_path'] is None):continue
                    kind=dependency_kind(dep); expression=dep.get('versionRange')
                    results.append({'source':ref(source),'declaring_mod_id':mod_id,'dependency_mod_id':dep['modId'],
                        'dependency_type':kind,'legacy_mandatory':dep.get('mandatory'),'declared_range':expression,'declared_side':dep.get('side','BOTH'),
                        'declared_reason':dep.get('reason'),'target':ref(target),'target_declared_version':version,
                        'status':classify(kind,version,expression),
                        'scope':'Observed NeoForge metadata only. Parents and nested candidates are unselected; loader negotiation, sides and runtime remain unverified.'})
    return sorted(results,key=lambda x:(x['source']['record_id'],x['source']['parent_sha256'],x['source']['nested_path'] or '',x['declaring_mod_id'],x['dependency_mod_id'],x['target']['record_id'],x['target']['parent_sha256'],x['target']['nested_path'] or ''))


def rights_coverage(catalog, inventory, policy):
    """Describe parent and embedded holds using the same policy as comparison."""
    held=artifact_rights.held_refs(catalog,policy)
    held_nested=sorted([{'record_id':r['record_id'],'parent_sha256':r['parent_sha256'],'nested_path':n['path'],'nested_sha256':n['sha256']}
                        for r in inventory for n in r['nested'] if n.get('sha256') and
                        artifact_rights.is_held({'record_id':r['record_id'],'sha256':n['sha256']},policy)],
                       key=lambda x:(x['record_id'],x['parent_sha256'],x['nested_path']))
    unowned=[]
    for node in collect_nodes(catalog, inventory, policy):
        for owner,deps in node['dependencies'].items():
            if owner not in node['owners']:
                unowned.append({'record_id':node['record_id'],'parent_sha256':node['parent_sha256'],
                    'nested_path':node['nested_path'],'nested_sha256':node['nested_sha256'],
                    'declaring_mod_id':owner,'dependency_count':len(deps) if isinstance(deps,list) else None,
                    'reason':'owner_not_declared' if node['owners'] else 'owner_not_established'})
    unowned.sort(key=lambda x:(x['record_id'],x['parent_sha256'],x['nested_path'] or '',x['declaring_mod_id']))
    coverage={'type':'rights_hold_coverage','scan_incomplete':bool(held or held_nested or unowned),'rights_hold_skipped':held,
              'unowned_dependency_tables':unowned,
              'scope':'Held outer and nested candidate declarations and tables with unestablished owners are excluded from this comparison.'}
    if held_nested: coverage['rights_hold_nested_skipped']=held_nested
    return coverage


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');args=p.parse_args()
    try:
        catalog=[json.loads(x) for x in CATALOG.read_text(encoding='utf-8').splitlines() if x]
        inv=[json.loads(x) for x in INVENTORY.read_text(encoding='utf-8').splitlines() if x]
        policy=artifact_rights.load_policy_with_backlog(catalog)
        rows=[rights_coverage(catalog,inv,policy)]+build(catalog,inv,policy)
        output=''.join(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for x in rows)
        if args.write:OUTPUT.write_text(output,encoding='utf-8',newline='\n');print('Wrote nested compatibility comparisons')
        elif not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=output:print('Nested compatibility report is missing or stale.',file=sys.stderr);return 1
        else:print('Nested compatibility matches catalog and inventory.')
        return 0
    except (ValueError,KeyError,TypeError,OSError) as exc:print('ERROR: '+str(exc),file=sys.stderr);return 1

if __name__=='__main__':raise SystemExit(main())
