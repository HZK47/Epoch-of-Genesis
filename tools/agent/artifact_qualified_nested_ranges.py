"""Screen unknown comparisons involving embedded JARs with pinned Maven.

Inputs are the catalog and its previously generated, separately checkable nested
inventory. The scan does not select mods or simulate jar-in-jar negotiation.
"""
from __future__ import annotations
import argparse, hashlib, json, subprocess, sys, zipfile
from pathlib import Path
import artifact_nested_compat as nested
import artifact_qualified_ranges as qualified
import artifact_rights

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
INVENTORY=ROOT/'docs/research/artifact-nested-inventory.jsonl'
INPUT=ROOT/'docs/research/artifact-nested-compatibility.jsonl'
OUTPUT=ROOT/'docs/research/artifact-qualified-nested-ranges.jsonl'
MAX_CASES=qualified.MAX_CASES
META='META-INF/MANIFEST.MF'


def prepare(catalog, inventory, comparisons, root, policy):
    parents={(r['record_id'],r['sha256']):r for r in catalog}
    inv={(r['record_id'],r['parent_sha256']):r for r in inventory}
    if len(parents)!=len(catalog) or len(inv)!=len(inventory) or set(parents)!=set(inv):
        raise ValueError('Catalog and nested inventory identities differ')
    cases=[r for r in comparisons if r.get('status')=='range_unknown']
    if len(cases)>MAX_CASES:raise ValueError('Case limit exceeded')
    results=[];pending=[];parent_versions={}
    for item in cases:
        source=item['source'];target=item['target']
        src=parents[(source['record_id'],source['parent_sha256'])]
        dst=parents[(target['record_id'],target['parent_sha256'])]
        artifact_rights.assert_allowed(src,policy);artifact_rights.assert_allowed(dst,policy)
        for ref in (source,target):
            if ref['nested_path'] is not None:
                artifact_rights.assert_allowed({'record_id':ref['record_id'],'sha256':ref['nested_sha256']},policy)
        if src['source_url']!=source['parent_source_url'] or dst['source_url']!=target['parent_source_url']:
            raise ValueError('Candidate provenance differs')
        version=item['target_declared_version'];expression=item['declared_range']
        origin='declared_mod_version';reason=None
        if not qualified.valid_range(expression):reason='unsupported_range_syntax'
        elif version=='${file.jarVersion}':
            if target['nested_path'] is None:
                key=(dst['record_id'],dst['sha256'])
                if key not in parent_versions:
                    try:parent_versions[key]=(qualified.manifest_version(root,dst,policy),None)
                    except (ValueError,OSError,KeyError,UnicodeError,zipfile.BadZipFile) as exc:parent_versions[key]=(None,str(exc)[:180])
                version,why=parent_versions[key];origin='outer_jar_manifest_implementation_version'
                if why:reason='manifest_unavailable_or_invalid: '+why
            else:
                matches=[n for n in inv[(dst['record_id'],dst['sha256'])]['nested']
                         if n['path']==target['nested_path'] and n['sha256']==target['nested_sha256']]
                origin='nested_inventory_manifest_implementation_version'
                if len(matches)!=1:raise ValueError('Nested target identity missing or ambiguous')
                raw=matches[0].get('metadata',{}).get(META)
                try:
                    if not isinstance(raw,str) or '\ufffd' in raw:raise ValueError('Missing or undecodable stored manifest')
                    version=qualified.base.main_manifest_version(raw.encode('utf-8'))
                    if not qualified.valid_version(version):raise ValueError('Manifest version missing or invalid')
                except (ValueError,UnicodeError) as exc:
                    version=None;reason='manifest_unavailable_or_invalid: '+str(exc)[:180]
        elif not qualified.valid_version(version):reason='unsupported_or_unresolved_target_version'
        result={k:item[k] for k in ('source','declaring_mod_id','dependency_mod_id','dependency_type','declared_range','declared_side','target','target_declared_version')}
        result.update({'comparison_version':version if reason is None else None,'version_origin':origin,
                       'maven_range_contains':None,'status':'unresolved' if reason else 'pending'})
        if reason:result['reason']=reason
        else:pending.append((len(results),version,expression))
        results.append(result)
    return results,pending


def canonical(path):return hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def backlog_fingerprint(path):
    if path.stat().st_size > artifact_rights.MAX_BACKLOG_BYTES:
        raise ValueError('Rights backlog byte limit exceeded')
    raw=path.read_bytes()
    if len(raw) > artifact_rights.MAX_BACKLOG_BYTES:
        raise ValueError('Rights backlog byte limit exceeded')
    return hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest()


def build(root):
    root=root.resolve(strict=True)
    if not (root==ROOT or (ROOT.is_relative_to(root) and (root/'.git').is_dir())):
        raise ValueError('Input root must be the checkout or parent project')
    if root!=ROOT:
        a=json.loads((ROOT/'docs/research/artifact-rights-hold.json').read_text(encoding='utf-8'))
        b=json.loads((root/'docs/research/artifact-rights-hold.json').read_text(encoding='utf-8'))
        if a!=b:raise ValueError('Rights policies differ')
        if backlog_fingerprint(ROOT/'docs/research/artifact-acquisition-backlog.jsonl') != backlog_fingerprint(root/'docs/research/artifact-acquisition-backlog.jsonl'):
            raise ValueError('Rights backlog inputs differ')
    catalog=[json.loads(x) for x in CATALOG.read_text(encoding='utf-8').splitlines() if x]
    inventory=[json.loads(x) for x in INVENTORY.read_text(encoding='utf-8').splitlines() if x]
    comparisons=[json.loads(x) for x in INPUT.read_text(encoding='utf-8').splitlines() if x]
    policy=artifact_rights.load_policy_with_backlog(catalog)
    coverage=nested.rights_coverage(catalog,inventory,policy);held=coverage['rights_hold_skipped']
    if comparisons!=[coverage]+nested.build(catalog,inventory,policy):raise ValueError('Nested compatibility input is stale or modified')
    results,pending=prepare(catalog,inventory,comparisons,root,policy)
    answers=qualified.run_maven(root,pending)
    for idx,answer in answers.items():
        if answer is None:results[idx]['status']='maven_parse_error'
        else:results[idx]['status']='maven_direct_comparison';results[idx]['maven_range_contains']=answer
    summary={'type':'coverage','schema':'eog-qualified-nested-range-screen/v1',
       'catalog_sha256_lf':canonical(CATALOG),'nested_inventory_sha256_lf':canonical(INVENTORY),
       'nested_compatibility_sha256_lf':canonical(INPUT),'probe_python_sha256_lf':canonical(Path(__file__)),
       'maven_probe_python_sha256_lf':canonical(Path(qualified.__file__)),'maven_probe_java_sha256_lf':canonical(qualified.SOURCE),
       'unknown_pairs':len(results),'maven_compared':sum(r['status']=='maven_direct_comparison' for r in results),
       'directly_in_range':sum(r['maven_range_contains'] is True for r in results),
       'directly_outside_range':sum(r['maven_range_contains'] is False for r in results),
       'unresolved':sum(r['status']=='unresolved' for r in results),'parse_errors':sum(r['status']=='maven_parse_error' for r in results),
       'rights_hold_skipped':held,'unowned_dependency_tables':coverage['unowned_dependency_tables'],'inventory_incomplete_parents':sum(bool(r.get('scan_incomplete')) for r in inventory),
       'scan_incomplete':bool(coverage['scan_incomplete'] or any(r.get('scan_incomplete') for r in inventory) or any(r['status']!='maven_direct_comparison' for r in results)),
       'tool_inputs':qualified.base.TOOL_HASHES,
       'limits':{'cases':MAX_CASES,'version_chars':qualified.MAX_VERSION,'range_chars':qualified.MAX_RANGE,'input_bytes':qualified.MAX_INPUT,'output_bytes':qualified.MAX_OUTPUT,'java_timeout_seconds':30,'java_heap_mib':128},
       'scope':'Literal Maven 3.8.5 comparison of previously unknown outer/nested pairs only. Nested versions and manifests come from the separately hash-checkable nested inventory: reproduce nested_jar_audit.py --check against the matching catalog/cache to verify it. Candidates are unselected; a range result does not establish side applicability, jar-in-jar selection, dependency closure, loader overrides or fallback, creator intent, version chronology or runtime compatibility. Unsupported syntax, unresolved placeholders and parse errors stay unknown.',
       'references':['https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/','https://maven.neoforged.net/releases/net/neoforged/neoforge/21.1.268/neoforge-21.1.268.pom','https://repo.maven.apache.org/maven2/org/apache/maven/maven-artifact/3.8.5/']}
    if coverage.get('rights_hold_nested_skipped'):
        summary['rights_hold_nested_skipped']=coverage['rights_hold_nested_skipped']
    return [summary]+[dict(type='pair',**r) for r in results]


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');p.add_argument('--input-root',type=Path,default=ROOT);args=p.parse_args()
    try:
        rows=build(args.input_root);text=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for r in rows)
        if args.write:OUTPUT.write_text(text,encoding='utf-8',newline='\n');print('Wrote',len(rows)-1,'qualified nested range comparisons.')
        elif not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:raise ValueError('Qualified nested range report missing or stale')
        else:print('Qualified nested range report matches recorded inputs.')
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:print('ERROR:',str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
