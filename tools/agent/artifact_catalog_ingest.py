"""Catalog already researched and hash-verified local candidate JARs.

This command does not download, install or execute code, authenticate the
upstream checksum, select a pack version or establish distribution equivalence.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import artifact_rights

ROOT=Path(__file__).resolve().parents[2]
CACHE=Path('.cache/mod-research/artifacts')
INDEX=Path('docs/research/mod-index.jsonl')
CATALOG=Path('docs/research/artifact-catalog.jsonl')
META='META-INF/neoforge.mods.toml'
MAX_JAR=512*1024*1024
MAX_JSON=64*1024*1024


def under(root, path, directory):
    base=(root/directory).resolve(); target=(root/path).resolve()
    if not target.is_relative_to(base) or not target.is_file():
        raise ValueError('Expected an existing file under '+directory.as_posix())
    return target


def read_json(path):
    if path.stat().st_size>MAX_JSON: raise ValueError('JSON exceeds size limit')
    return json.loads(path.read_text(encoding='utf-8-sig'))


def candidate(root, receipt_file, index, policy=None):
    root=root.resolve();receipt_file=under(root,receipt_file,CACHE)
    if receipt_file.suffix!='.json' or receipt_file.name.endswith('.audit.json'):
        raise ValueError('Expected a receipt JSON, not an audit')
    receipt=read_json(receipt_file)
    if not isinstance(receipt,dict): raise ValueError('Receipt must be an object')
    record_id=receipt['record_id']; digest=receipt['sha256']; source=receipt['source_url']
    # Direct callers must derive held hashes from the authoritative catalog as well as the backlog.
    # The supplied root still controls receipt, audit and JAR lookup in under().
    if policy is None: policy=artifact_rights.load_current_policy()
    artifact_rights.assert_allowed(receipt,policy)
    audit_file=under(root,receipt_file.with_name(receipt_file.stem+'.audit.json'),CACHE)
    audit=read_json(audit_file)
    record=index.get(record_id)
    if not record or receipt.get('name',record['name'])!=record['name']:
        raise ValueError('Receipt identity does not match index')
    findings=record.get('fresh_research',{}).get('findings',[])
    matches=[f for f in findings if f.get('field') in ('artifact_candidate','alternative_candidate') and f.get('source_url')==source and digest in f.get('summary','')]
    if not matches: raise ValueError('Missing matching source-linked artifact candidate finding')
    if all(f.get('field')=='alternative_candidate' for f in matches):
        if 'alternative' not in str(receipt.get('scope','')).lower() or not any('alternative' in str(f.get('scope','')).lower() for f in matches):
            raise ValueError('Alternative candidate must be clearly labeled in both receipt and research scope')
    jar=under(root,receipt['path'],CACHE)
    if jar.suffix.lower()!='.jar' or jar.stat().st_size>MAX_JAR:raise ValueError('Invalid or oversized candidate JAR')
    with jar.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
    if actual!=digest or receipt.get('size_bytes')!=jar.stat().st_size:raise ValueError('JAR hash or size does not match receipt')
    artifact=audit['artifact']
    if (audit.get('schema')!='eog-static-jar-audit/v1' or artifact.get('sha256')!=digest or
        artifact.get('record_id_supplied')!=record_id or artifact.get('size_bytes')!=jar.stat().st_size or
        under(root,artifact['path'],CACHE)!=jar):raise ValueError('Audit does not match candidate identity, hash, path and size')
    meta=audit['loader_metadata'].get(META)
    if not isinstance(meta,dict) or not isinstance(meta.get('mods'),list):raise ValueError('NeoForge metadata not available; manual review needed')
    mods=meta['mods']; mod_versions={}
    for mod in mods:
        if not isinstance(mod,dict) or not isinstance(mod.get('modId'),str) or not isinstance(mod.get('version'),str):
            raise ValueError('Malformed mod identity or version')
        if mod['modId'] in mod_versions:raise ValueError('Duplicate mod identity')
        mod_versions[mod['modId']]=mod['version']
    if not mod_versions:raise ValueError('No declared mod IDs; manual packaging review needed')
    deps=meta.get('dependencies',{})
    if not isinstance(deps,dict):raise ValueError('Malformed dependency declarations')
    if any(not isinstance(owner,str) or not isinstance(group,list) or any(not isinstance(dep,dict) for dep in group)
           for owner,group in deps.items()):
        raise ValueError('Malformed dependency declaration groups; manual review needed')
    result=dict(receipt)
    result.update({'dependency_metadata_source':META,'inspection_report':audit_file.relative_to(root).as_posix(),
        'inspection_schema':audit['schema'],'class_scan':audit['class_scan'],'mod_ids':list(mod_versions),
        'declared_mod_versions':mod_versions,'declared_dependencies':deps,'static_inspection_errors':audit['errors'],
        'limits':'Research candidate only; local cache may be cleared. Check audit errors and scan limits. Upstream checksum authentication, player distribution equivalence, embedded dependencies and runtime behavior are not established by this command.'})
    return result


def merge(existing,new):
    identities={(r['record_id'],r['sha256']):r for r in existing}
    if len(identities)!=len(existing):raise ValueError('Existing catalog contains duplicate identities')
    out=list(existing);added=0
    for row in new:
        key=(row['record_id'],row['sha256'])
        if key in identities:
            if any(identities[key].get(k)!=row.get(k) for k in ('source_url','path','size_bytes')):
                raise ValueError('Conflicting provenance for existing catalog identity')
            continue
        identities[key]=row;out.append(row);added+=1
    return out,added


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--receipt',action='append',required=True);args=parser.parse_args()
    try:
        rows=[json.loads(x) for x in (ROOT/INDEX).read_text(encoding='utf-8').splitlines() if x]
        index={r['record_id']:r for r in rows}
        if len(index)!=len(rows):raise ValueError('Duplicate index identity')
        existing=[json.loads(x) for x in (ROOT/CATALOG).read_text(encoding='utf-8').splitlines() if x]
        receipts=[read_json(under(ROOT,Path(x),CACHE)) for x in args.receipt]
        policy=artifact_rights.load_policy_with_backlog(existing+receipts)
        fresh=[candidate(ROOT,Path(x),index,policy) for x in args.receipt];combined,added=merge(existing,fresh)
        if added:
            output=''.join(json.dumps(x,ensure_ascii=False,sort_keys=True)+'\n' for x in combined)
            tmp=None
            try:
                with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='\n',dir=(ROOT/CATALOG).parent,delete=False) as f:
                    tmp=Path(f.name);f.write(output)
                os.replace(tmp,ROOT/CATALOG)
            finally:
                if tmp and tmp.exists():tmp.unlink()
        print(json.dumps({'status':'PASS','added':added,'catalog_rows':len(combined),'next':'Regenerate artifact compatibility, baseline, resource and nested reports.'}))
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print('ERROR: '+str(exc),file=__import__('sys').stderr);return 1

if __name__=='__main__':raise SystemExit(main())
