"""Compare literal tag values where candidate data packs declare replacement.

Results are conditional on selection and data-pack order. Nested tag expansion,
conditions, loader negotiation and world generation are not evaluated.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import jar_audit
import artifact_rights

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
OVERLAPS=ROOT/'docs/research/artifact-resource-overlaps.jsonl'
OUTPUT=ROOT/'docs/research/artifact-tag-replacement-analysis.jsonl'
MAX_TAG_BYTES=2*1024*1024
MAX_VALUES=10_000
MAX_EXAMPLES=100


def read_tag(row, name, policy=None):
    policy=policy if policy is not None else artifact_rights.load_current_policy()
    artifact_rights.assert_allowed(row,policy)
    path=jar_audit.local_path(row['path']);before=path.stat()
    with path.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
    if actual != row['sha256']: raise ValueError('Catalog hash mismatch')
    with zipfile.ZipFile(path) as z:
        infos=z.infolist();jar_audit.validate_entries(infos)
        matches=[x for x in infos if x.filename==name]
        if len(matches)!=1: raise ValueError('Tag path is missing or ambiguous')
        obj=json.loads(jar_audit.read_limited(z,matches[0],MAX_TAG_BYTES).decode('utf-8-sig'))
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns): raise ValueError('JAR changed during inspection')
    if not isinstance(obj,dict) or not isinstance(obj.get('values',[]),list): raise ValueError('Invalid tag object or values')
    values=obj.get('values',[])
    if len(values)>MAX_VALUES: raise ValueError('Tag value count exceeds limit')
    normalized=[]
    for v in values:
        if not isinstance(v,(str,dict)): raise ValueError('Unsupported tag value type')
        normalized.append(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(',',':')))
    return {'replace':obj.get('replace') is True,'value_count':len(values),'values':sorted(set(normalized)),
            'conditions_present':any(k in obj for k in ('neoforge:conditions','forge:conditions','fabric:load_conditions'))}


def build(overlaps, catalog):
    policy=artifact_rights.load_policy_with_backlog(catalog)
    lookup={(r['record_id'],r['sha256']):r for r in catalog};results=[]
    if len(lookup)!=len(catalog):raise ValueError('Duplicate catalog identity')
    for entry in overlaps:
        path=entry.get('path','');parts=entry.get('participants',[])
        if '/tags/' not in path or not path.endswith('.json') or len({x['record_id'] for x in parts})<2 or not any(x.get('tag_replace') is True for x in parts):continue
        participants=[]
        for participant in parts:
            item={k:participant[k] for k in ('record_id','sha256','source_url')}
            try:
                item['tag']=read_tag(lookup[(item['record_id'],item['sha256'])],path,policy)
            except (KeyError,ValueError,OSError,UnicodeError,zipfile.BadZipFile,RecursionError) as exc:
                item['error']=str(exc)
            participants.append(item)
        comparisons=[]
        for replacement in participants:
            if not replacement.get('tag',{}).get('replace'):continue
            base=set(replacement['tag']['values'])
            for other in participants:
                if other is replacement or 'tag' not in other:continue
                differing=sorted(set(other['tag']['values'])-base)
                comparisons.append({'replacing_record_id':replacement['record_id'],'replacing_sha256':replacement['sha256'],
                                    'other_record_id':other['record_id'],'other_sha256':other['sha256'],
                                    'other_literal_values_absent_from_replacement_count':len(differing),
                                    'other_literal_values_absent_examples':[json.loads(x) for x in differing[:MAX_EXAMPLES]],
                                    'examples_truncated':len(differing)>MAX_EXAMPLES})
        for item in participants:
            if 'tag' in item:
                vals=item['tag'].pop('values');item['tag']['distinct_literal_values']=len(vals)
        results.append({'path':path,'participants':participants,'comparisons':comparisons,
                        'scope':'Literal candidate tag values only. A replacing tag can discard lower-priority contributions; actual order, conditions, nested tag expansion, selection, worldgen and runtime are not resolved.'})
    return sorted(results,key=lambda x:x['path'])


def main():
    parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group();g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');args=parser.parse_args()
    try:
        catalog=[json.loads(x) for x in CATALOG.read_text(encoding='utf-8').splitlines() if x];overlaps=[json.loads(x) for x in OVERLAPS.read_text(encoding='utf-8').splitlines() if x];rows=build(overlaps,catalog);rows.insert(0,{'type':'rights_hold_coverage','scan_incomplete':bool(artifact_rights.held_refs(catalog,artifact_rights.load_policy_with_backlog(catalog))),'rights_hold_skipped':artifact_rights.held_refs(catalog,artifact_rights.load_policy_with_backlog(catalog))});text=''.join(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for x in rows)
        if args.write:OUTPUT.write_text(text,encoding='utf-8',newline='\n');print('Wrote',len(rows),'conditional tag analyses.');return 0
        if args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:print('Tag analysis is missing or stale.',file=sys.stderr);return 1
            print('Tag analysis matches the overlap report and local candidates.');return 0
        print(text,end='');return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:print('ERROR: '+str(exc),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
