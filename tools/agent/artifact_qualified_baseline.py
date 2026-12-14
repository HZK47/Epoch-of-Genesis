"""Screen unknown baseline ranges with pinned Maven and scoped loader fallback.

Exact unselected candidate declarations only; no game or mod classes are run.
"""
from __future__ import annotations
import argparse,hashlib,json,re,subprocess,sys
from pathlib import Path
import artifact_baseline
import artifact_compat
import artifact_qualified_ranges as qualified
import artifact_rights
import minecolonies_range_probe as base

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
INPUT=ROOT/'docs/research/artifact-baseline-compatibility.jsonl'
LOCK=ROOT/'tools/toolchain/lock.json'
OUTPUT=ROOT/'docs/research/artifact-qualified-baseline-ranges.jsonl'
LOADER='.tools/gradle/caches/modules-2/files-2.1/net.neoforged.fancymodloader/loader/4.0.45/4a0968c2ec6234d58e0a9ed97acafc08cc8f33b5/loader-4.0.45.jar'
LOADER_SHA='8390398e67df23e72d85ed809685be2752c8ec545b7cbb6ad4b70fdc81e4dcd4'
MAX_CASES=10000


def pinned_matrix_anchors(disassembly):
    marker='  static {};'
    if marker not in disassembly or 'testVersionSupportMatrix' not in disassembly:raise ValueError('Loader matrix methods missing')
    static=disassembly.split(marker,1)[1]
    patterns=(r'// String \[1\.21\.1\]',r'VersionRange\.containsVersion',r'// String mod\.minecraft',
              r'// String 1\.21\s*$',r'// Method add:',r'// String mod\.neoforge',r'// String 21\.0\.166\s*$',r'// Method add:')
    position=0
    for pattern in patterns:
        match=re.search(pattern,static[position:],re.MULTILINE)
        if not match:raise ValueError('Pinned matrix fallback anchors differ')
        position+=match.end()
    method=disassembly.split('testVersionSupportMatrix',1)[1].split('private static',1)[0]
    first=method.find('BiPredicate.test');second=method.find('Stream.anyMatch')
    if first<0 or second<=first:raise ValueError('Pinned matrix direct/fallback order differs')


def verify_matrix(root):
    loader=base.checked(root,LOADER,LOADER_SHA)
    pom=base.checked(root,base.NEO_POM,base.TOOL_HASHES[base.NEO_POM])
    if not base.pom_has(pom,'net.neoforged.fancymodloader','loader','4.0.45'):
        raise ValueError('Pinned NeoForge loader binding differs')
    proc=subprocess.run(['javap','-c','-p','-classpath',str(loader),'net.neoforged.fml.loading.VersionSupportMatrix'],
                        capture_output=True,text=True,timeout=30)
    if proc.returncode or len(proc.stdout)>256*1024:raise ValueError('Pinned loader disassembly failed')
    pinned_matrix_anchors(proc.stdout)


def prepare(rows,comparisons,baseline,policy):
    index={(r['record_id'],r['sha256']):r for r in rows}
    if len(index)!=len(rows):raise ValueError('Duplicate catalog identity')
    selected=[r for r in comparisons if r.get('status')=='range_unknown']
    if len(selected)>MAX_CASES:raise ValueError('Case limit exceeded')
    exact=baseline.get('minecraft')=='1.21.1' and baseline.get('neoforge')=='21.1.268'
    result=[];jobs=[]
    for item in selected:
        source=index[(item['source_record_id'],item['source_sha256'])]
        artifact_rights.assert_allowed(source,policy)
        if item['source_url']!=source['source_url']:raise ValueError('Source URL mismatch')
        dep=item['dependency_mod_id']
        if dep not in ('minecraft','neoforge') or item['baseline_version']!=baseline[dep]:raise ValueError('Baseline version mismatch')
        version=baseline[dep];expression=item['declared_range']
        matrix=exact and source.get('dependency_metadata_source')==artifact_compat.NEOFORGE_METADATA
        fallback=artifact_baseline.PINNED_MATRIX[dep] if matrix else None
        row={'source_record_id':item['source_record_id'],'source_sha256':item['source_sha256'],'source_url':item['source_url'],
             'declaring_mod_id':item['declaring_mod_id'],'dependency_mod_id':dep,'dependency_type':item['dependency_type'],
             'declared_range':expression,'declared_side':item['declared_side'],'baseline_version':version,
             'direct_maven_range_contains':None,'modeled_fallback_version':fallback,'fallback_maven_range_contains':None,
             'modeled_range_result':'unknown','status':'unresolved'}
        if not qualified.valid_version(version) or not qualified.valid_range(expression):row['reason']='unsupported_version_or_range_syntax'
        else:
            pos=len(result);jobs.append((pos*2,version,expression))
            if fallback is not None:jobs.append((pos*2+1,fallback,expression))
            row['status']='pending'
        result.append(row)
    return result,jobs,exact


def apply_answers(results,answers):
    for pos,row in enumerate(results):
        if row['status']!='pending':continue
        direct=answers[pos*2]
        if direct is None:row['status']='maven_parse_error';continue
        row['status']='maven_direct_comparison';row['direct_maven_range_contains']=direct
        if direct:
            row['modeled_range_result']='direct_range_contains'
            continue
        if row['modeled_fallback_version'] is None:
            row['modeled_range_result']='direct_mismatch_fallback_not_modeled'
            continue
        fallback=answers[pos*2+1];row['fallback_maven_range_contains']=fallback
        if fallback is None:row['modeled_range_result']='direct_mismatch_fallback_parse_error'
        elif fallback:row['modeled_range_result']='direct_mismatch_fallback_range_contains'
        else:row['modeled_range_result']='direct_and_fallback_ranges_exclude'
    return results


def build(root):
    root=root.resolve(strict=True)
    if not (root==ROOT or (ROOT.is_relative_to(root) and (root/'.git').is_dir())):raise ValueError('Input root must be the checkout or parent project')
    if root!=ROOT:
        local=json.loads((ROOT/'docs/research/artifact-rights-hold.json').read_text(encoding='utf-8'))
        external=json.loads((root/'docs/research/artifact-rights-hold.json').read_text(encoding='utf-8'))
        if local!=external:raise ValueError('Rights policies differ')
        if artifact_rights.backlog_fingerprint(ROOT/'docs/research/artifact-acquisition-backlog.jsonl') != artifact_rights.backlog_fingerprint(root/'docs/research/artifact-acquisition-backlog.jsonl'):
            raise ValueError('Rights backlog inputs differ')
    rows=[json.loads(x) for x in CATALOG.read_text(encoding='utf-8').splitlines() if x]
    comparisons=[json.loads(x) for x in INPUT.read_text(encoding='utf-8').splitlines() if x]
    canonical=lambda path:hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    lock_sha=canonical(LOCK);baseline=json.loads(LOCK.read_text(encoding='utf-8'))['neoforge_mdk']
    policy=artifact_rights.load_policy_with_backlog(rows);held=artifact_rights.held_refs(rows,policy)
    coverage={'type':'rights_hold_coverage','rights_hold_skipped':held,'scan_incomplete':bool(held),
              'scope':'Held candidate declarations are excluded from new baseline comparisons.'}
    if comparisons!=[coverage]+artifact_baseline.build(rows,baseline,lock_sha):raise ValueError('Baseline comparison input is stale or modified')
    results,jobs,exact=prepare(rows,comparisons,baseline,policy)
    if exact and jobs:verify_matrix(root)
    answers=qualified.run_maven(root,jobs);apply_answers(results,answers)
    counts={key:sum(row['modeled_range_result']==key for row in results) for key in
       ('unknown','direct_range_contains','direct_mismatch_fallback_range_contains','direct_and_fallback_ranges_exclude',
        'direct_mismatch_fallback_not_modeled','direct_mismatch_fallback_parse_error')}
    summary={'type':'coverage','schema':'eog-qualified-baseline-range-screen/v1','catalog_sha256_lf':canonical(CATALOG),
       'baseline_report_sha256_lf':canonical(INPUT),'lock_sha256_lf':lock_sha,'baseline_versions':{'minecraft':baseline['minecraft'],'neoforge':baseline['neoforge']},
       'probe_python_sha256_lf':canonical(Path(__file__)),'helper_python_sha256_lf':canonical(Path(qualified.__file__)),'helper_java_sha256_lf':canonical(qualified.SOURCE),
       'pinned_matrix_modeled':bool(exact and jobs),'matrix_loader_sha256':LOADER_SHA if exact and jobs else None,
       'unknown_pairs':len(results),'maven_compared':sum(r['status']=='maven_direct_comparison' for r in results),
       'unsupported_or_unresolved':sum(r['status']=='unresolved' for r in results),'maven_parse_errors':sum(r['status']=='maven_parse_error' for r in results),
       'modeled_range_results':counts,'rights_hold_skipped':held,'scan_incomplete':bool(held or any(r['modeled_range_result'] in ('unknown','direct_mismatch_fallback_not_modeled','direct_mismatch_fallback_parse_error') for r in results)),
       'tool_inputs':{**base.TOOL_HASHES,LOADER:LOADER_SHA},'limits':{'cases':MAX_CASES,'java_timeout_seconds':30,'java_heap_mib':128},
       'scope':'Literal Maven comparison for previously unknown baseline declarations only. Direct match and scoped fallback are distinguished; a range match is not proof of loader execution, actual mod selection, correct dependency semantics, binary compatibility or runtime. '
               'Fallback is modeled only for exact Minecraft 1.21.1 / NeoForge 21.1.268 after pinned loader hash and bytecode checks. Bare or unsupported syntax remains unresolved. '
               'Qualifier ordering follows Maven and may differ from publisher intent. Side applicability, loader overrides and actual runtime remain unverified.',
       'references':['https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/',artifact_baseline.MATRIX_SOURCE,
                     'https://maven.neoforged.net/releases/net/neoforged/neoforge/21.1.268/neoforge-21.1.268.pom']}
    return [summary]+[dict(type='baseline_pair',**r) for r in results]


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');p.add_argument('--input-root',type=Path,default=ROOT);args=p.parse_args()
    try:
        rows=build(args.input_root);text=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for r in rows)
        if args.write:OUTPUT.write_text(text,encoding='utf-8',newline='\n');print('Wrote',len(rows)-1,'qualified baseline range comparisons.')
        elif OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:raise ValueError('Qualified baseline report missing or stale')
        else:print('Qualified baseline report matches catalog, lock and pinned tools.')
        return 0
    except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired) as exc:print('ERROR:',str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
