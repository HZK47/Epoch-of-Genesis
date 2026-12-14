"""Promote audited, source-linked backlog candidates without reading rights-held artifacts.

A write updates the catalog first and then the backlog. If interrupted between
those atomic replacements, rerunning reconciles already-catalogued identities.
The command never downloads, selects, installs or executes candidate code.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import artifact_catalog_ingest as ingest
import artifact_rights

ROOT=Path(__file__).resolve().parents[2]
BACKLOG=Path('docs/research/artifact-acquisition-backlog.jsonl')


def read_rows(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x]


def plan(root, index, catalog, backlog, policy):
    """Return validated additions and unresolved backlog entries without writing."""
    old={(r['record_id'],r['sha256']):r for r in catalog}
    if len(old)!=len(catalog):raise ValueError('Duplicate catalog identity')
    seen=set(); additions=[]; remaining=[]; diagnostics=[]
    for item in backlog:
        key=(item['record_id'],item['sha256'])
        if key in seen:raise ValueError('Duplicate backlog identity')
        seen.add(key)
        if artifact_rights.is_held(item,policy):
            remaining.append(item);diagnostics.append({'record_id':item['record_id'],'reason':'rights_hold'})
            continue
        if item.get('status')=='verified_candidate_packaging_review':
            remaining.append(item);diagnostics.append({'record_id':item['record_id'],'reason':'packaging_review_required'})
            continue
        if item.get('outer_audit_errors') or item.get('status')!='verified_candidate_pending_catalog':
            remaining.append(item);diagnostics.append({'record_id':item['record_id'],'reason':'audit_review_required'})
            continue
        if key in old:
            fields=('source_url','checksum_source','size_bytes','path','upstream_checksum','upstream_checksum_algorithm')
            if any(old[key].get(f)!=item.get(f) for f in fields):
                remaining.append(item);diagnostics.append({'record_id':item['record_id'],'reason':'existing_catalog_provenance_mismatch'})
            elif old[key].get('static_inspection_errors'):
                remaining.append(item);diagnostics.append({'record_id':item['record_id'],'reason':'existing_catalog_audit_review_required'})
            continue  # Reconcile only matching, clean identities after an interrupted catalog-first write.
        try:
            if item.get('upstream_checksum_algorithm')!='sha512':
                raise ValueError('Provider SHA-512 unavailable')
            candidate=ingest.candidate(root,Path(item['receipt_path']),index,policy)
            if (candidate['record_id'],candidate['sha256'])!=key:
                raise ValueError('Receipt and backlog identity mismatch')
            for field in ('source_url','checksum_source','size_bytes','path','upstream_checksum','upstream_checksum_algorithm'):
                if candidate.get(field)!=item.get(field):
                    raise ValueError('Receipt/backlog provenance mismatch: '+field)
            if candidate.get('static_inspection_errors'):
                raise ValueError('Outer audit contains errors')
            jar=ingest.under(root,Path(candidate['path']),ingest.CACHE)
            with jar.open('rb') as stream:actual=hashlib.file_digest(stream,'sha512').hexdigest()
            if actual!=item['upstream_checksum']:raise ValueError('Provider SHA-512 mismatch')
            additions.append(candidate)
        except (OSError,ValueError,KeyError,TypeError) as exc:
            remaining.append(item);diagnostics.append({'record_id':item['record_id'],'reason':'validation_error','detail':str(exc)})
    combined,added=ingest.merge(catalog,additions)
    return combined,remaining,{'added':added,'remaining':len(remaining),'diagnostics':diagnostics}


def replace_jsonl(path, rows):
    text=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rows)
    temp=None
    try:
        with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='\n',dir=path.parent,delete=False) as f:
            temp=Path(f.name);f.write(text)
        os.replace(temp,path)
    finally:
        if temp and temp.exists():temp.unlink()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check',action='store_true',help='Show promotion plan without changing files')
    mode.add_argument('--write',action='store_true',help='Promote validated non-held, error-free candidates')
    args=parser.parse_args()
    try:
        index_rows=read_rows(ROOT/ingest.INDEX)
        index={r['record_id']:r for r in index_rows}
        if len(index)!=len(index_rows):raise ValueError('Duplicate index identity')
        catalog=read_rows(ROOT/ingest.CATALOG);backlog=read_rows(ROOT/BACKLOG)
        policy=artifact_rights.load_policy(catalog+backlog)
        combined,remaining,result=plan(ROOT,index,catalog,backlog,policy)
        if args.write:
            replace_jsonl(ROOT/ingest.CATALOG,combined)
            replace_jsonl(ROOT/BACKLOG,remaining)
        print(json.dumps({'status':'PASS','mode':'write' if args.write else 'check',**result}))
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print('ERROR: '+str(exc),file=__import__('sys').stderr);return 1


if __name__=='__main__':raise SystemExit(main())
