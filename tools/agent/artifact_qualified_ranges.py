"""Screen unknown qualified dependency ranges using pinned Maven implementation.

Comparison of exact unselected candidate metadata only. No mod code executes;
loader overrides, version fallback, dependency closure and runtime are unknown.
"""
from __future__ import annotations
import argparse, base64, hashlib, json, os, re, subprocess, sys, tempfile, zipfile
from pathlib import Path
import artifact_compat
import artifact_rights
import jar_audit
import minecolonies_range_probe as base

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
INPUT=ROOT/'docs/research/artifact-compatibility.jsonl'
OUTPUT=ROOT/'docs/research/artifact-qualified-ranges.jsonl'
SOURCE=ROOT/'tools/agent/QualifiedRangeProbe.java'
MAX_CASES=10000
MAX_VERSION=256
MAX_RANGE=512
MAX_INPUT=2*1024*1024
MAX_OUTPUT=512*1024


def valid_version(value):
    return (isinstance(value,str) and 0<len(value)<=MAX_VERSION and value==value.strip()
            and '${' not in value and all(ord(c)>=32 and ord(c)!=127 for c in value))


def valid_range(value):
    return (isinstance(value,str) and 2<=len(value)<=MAX_RANGE and value==value.strip()
            and value[0] in '[(' and value[-1] in '])' and '${' not in value
            and all(ord(c)>=32 and ord(c)!=127 for c in value))


def manifest_version(root,row,policy):
    artifact_rights.assert_allowed(row,policy)
    jar=base.checked(root,row['path'],row['sha256']);before=jar.stat()
    if before.st_size>jar_audit.MAX_ARCHIVE:raise ValueError('Oversized artifact')
    with zipfile.ZipFile(jar) as archive:
        jar_audit.validate_entries(archive.infolist())
        entry=archive.getinfo('META-INF/MANIFEST.MF')
        data=jar_audit.read_limited(archive,entry,jar_audit.MAX_METADATA)
        version=base.main_manifest_version(data)
    after=jar.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Candidate changed during inspection')
    if not valid_version(version):raise ValueError('Manifest version missing or invalid')
    return version


def prepare(rows,comparisons,root,policy):
    index={(r['record_id'],r['sha256']):r for r in rows}
    if len(index)!=len(rows):raise ValueError('Duplicate catalog identity')
    relevant=[r for r in comparisons if r.get('status')=='range_unknown']
    if len(relevant)>MAX_CASES:raise ValueError('Case limit exceeded')
    cached={};result=[];pending=[]
    for item in relevant:
        target=item.get('target')
        if not isinstance(target,dict):raise ValueError('Range-unknown target missing')
        source=index[(item['source_record_id'],item['source_sha256'])]
        dest=index[(target['record_id'],target['sha256'])]
        artifact_rights.assert_allowed(source,policy);artifact_rights.assert_allowed(dest,policy)
        if source['source_url']!=item['source_url'] or dest['source_url']!=target['source_url']:
            raise ValueError('Candidate source URL mismatch')
        if dest.get('declared_mod_versions',{}).get(item['dependency_mod_id'])!=target.get('declared_version'):
            raise ValueError('Target declared version mismatch')
        version=target['declared_version'];expression=item['declared_range'];origin='declared_mod_version';reason=None
        if not valid_range(expression):reason='unsupported_range_syntax'
        elif version=='${file.jarVersion}':
            key=(dest['record_id'],dest['sha256'])
            if key not in cached:
                try:cached[key]=(manifest_version(root,dest,policy),None)
                except (ValueError,OSError,KeyError,UnicodeError,zipfile.BadZipFile) as exc:cached[key]=(None,str(exc)[:180])
            version,why=cached[key];origin='jar_manifest_implementation_version'
            if why:reason='manifest_unavailable_or_invalid: '+why
        elif not valid_version(version):reason='unsupported_or_unresolved_target_version'
        entry={'source_record_id':item['source_record_id'],'source_sha256':item['source_sha256'],
               'source_url':item['source_url'],'declaring_mod_id':item['declaring_mod_id'],
               'dependency_mod_id':item['dependency_mod_id'],'dependency_type':item['dependency_type'],
               'declared_range':expression,'declared_side':item['declared_side'],
               'target':target,'comparison_version':version if reason is None else None,
               'version_origin':origin,'maven_range_contains':None,'status':'unresolved' if reason else 'pending'}
        if reason:entry['reason']=reason
        else:pending.append((len(result),version,expression))
        result.append(entry)
    return result,pending


def run_maven(root,pending):
    if not pending:return {}
    tools={p:base.checked(root,p,h) for p,h in base.TOOL_HASHES.items()}
    if not base.pom_has(tools[base.NEO_POM],'net.neoforged.fancymodloader','loader','4.0.45'):
        raise ValueError('NeoForge loader binding differs')
    if not base.pom_has(tools[base.LOADER_POM],'org.apache.maven','maven-artifact','3.8.5') or not base.pom_has(tools[base.LOADER_POM],'org.apache.commons','commons-lang3','3.12.0'):
        raise ValueError('FML tool dependency binding differs')
    encode=lambda x:base64.b64encode(x.encode('utf-8')).decode('ascii')
    payload=''.join(str(i)+'\t'+encode(v)+'\t'+encode(r)+'\n' for i,v,r in pending)
    if len(payload.encode('ascii'))>MAX_INPUT:raise ValueError('Probe input limit exceeded')
    temp_root=ROOT/'.tmp';temp_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='qualified-range-probe-',dir=temp_root) as tmp:
        env=os.environ.copy();env['TEMP']=env['TMP']=tmp
        cp=os.pathsep.join((str(tools[base.MAVEN]),str(tools[base.COMMONS])))
        compile=subprocess.run(['javac','-proc:none','-encoding','UTF-8','-cp',cp,'-d',tmp,str(SOURCE)],capture_output=True,text=True,timeout=30,env=env)
        if compile.returncode:raise ValueError('Probe compilation failed')
        proc=subprocess.run(['java','-Xmx128m','-cp',tmp+os.pathsep+cp,'QualifiedRangeProbe'],input=payload,capture_output=True,text=True,timeout=30,env=env)
        if proc.returncode or len(proc.stdout.encode('utf-8'))>MAX_OUTPUT:raise ValueError('Maven probe failed or exceeded output limit')
    return parse_output(proc.stdout,pending)


def parse_output(output,pending):
    expected={i for i,_,_ in pending};results={}
    for line in output.splitlines():
        parts=line.split('\t')
        if len(parts)!=2 or not parts[0].isdigit() or parts[1] not in ('true','false','parse_error'):
            raise ValueError('Unexpected Maven probe output')
        key=int(parts[0])
        if key not in expected or key in results:raise ValueError('Unexpected or duplicate result')
        results[key]=None if parts[1]=='parse_error' else parts[1]=='true'
    if set(results)!=expected:raise ValueError('Missing Maven probe result')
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
    policy=artifact_rights.load_policy_with_backlog(rows)
    coverage={'type':'rights_hold_coverage','rights_hold_skipped':artifact_rights.held_refs(rows,policy),'scan_incomplete':bool(artifact_rights.held_refs(rows,policy)),
              'scope':'Held candidate declarations are excluded from new comparisons.'}
    if comparisons!=[coverage]+artifact_compat.build(rows):raise ValueError('Pairwise compatibility input is stale or modified')
    results,pending=prepare(rows,comparisons,root,policy);answers=run_maven(root,pending)
    for idx,answer in answers.items():
        if answer is None:results[idx]['status']='maven_parse_error'
        else:results[idx]['status']='maven_direct_comparison';results[idx]['maven_range_contains']=answer
    canonical=lambda path:hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    summary={'type':'coverage','schema':'eog-qualified-range-screen/v1','catalog_sha256_lf':canonical(CATALOG),'compatibility_sha256_lf':canonical(INPUT),
       'probe_java_sha256_lf':canonical(SOURCE),'probe_python_sha256_lf':canonical(Path(__file__)),'unknown_pairs':len(results),'maven_compared':sum(r['status']=='maven_direct_comparison' for r in results),
       'directly_in_range':sum(r['maven_range_contains'] is True for r in results),'directly_outside_range':sum(r['maven_range_contains'] is False for r in results),
       'unresolved':sum(r['status']=='unresolved' for r in results),'parse_errors':sum(r['status']=='maven_parse_error' for r in results),
       'rights_hold_skipped':coverage['rights_hold_skipped'],'scan_incomplete':bool(coverage['rights_hold_skipped'] or any(r['status']!='maven_direct_comparison' for r in results)),'tool_inputs':base.TOOL_HASHES,
       'limits':{'cases':MAX_CASES,'version_chars':MAX_VERSION,'range_chars':MAX_RANGE,'input_bytes':MAX_INPUT,'output_bytes':MAX_OUTPUT,'java_timeout_seconds':30,'java_heap_mib':128},
       'scope':'Literal Maven 3.8.5 comparison of existing range_unknown candidate pairs only. Both artifacts are unselected; expressions are not interpreted as wildcards. '
               'Maven qualifier ordering may not match creator intent or release chronology. Manifest substitution is based on NeoForge docs, not runtime observation. '
               'Non-bracket syntax, unresolved placeholders, missing manifests and parse errors stay unknown. '
               'Loader overrides or fallback, effective sides, nested JARs, actual selection, dependency closure and runtime are not established.',
       'references':['https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/','https://maven.neoforged.net/releases/net/neoforged/neoforge/21.1.268/neoforge-21.1.268.pom','https://repo.maven.apache.org/maven2/org/apache/maven/maven-artifact/3.8.5/']}
    return [summary]+[dict(type='pair',**r) for r in results]


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');p.add_argument('--input-root',type=Path,default=ROOT);args=p.parse_args()
    try:
        rows=build(args.input_root);text=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for r in rows)
        if args.write:OUTPUT.write_text(text,encoding='utf-8',newline='\n');print('Wrote',len(rows)-1,'qualified range comparisons.')
        elif OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:raise ValueError('Qualified range report missing or stale')
        else:print('Qualified range report matches catalog and cache.')
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:print('ERROR:',str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
