"""Compare bounded recipe JSON for overlapping unselected candidate resources.

No JAR code is loaded and no data pack is applied. Identical or different
canonical JSON does not establish the selected recipe or runtime behavior.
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
OUTPUT=ROOT/'docs/research/artifact-recipe-overlap-analysis.jsonl'
MAX_RECIPE_BYTES=256*1024
MAX_PATHS=5000
MAX_PARTICIPANTS=100
MAX_RESULT_BYTES=4096


def reject_constant(value):
    raise ValueError('Nonstandard JSON constant: '+value)


def checked_path(row, cache, policy=None):
    policy=policy if policy is not None else artifact_rights.load_current_policy()
    artifact_rights.assert_allowed(row,policy)
    key=(row['record_id'],row['sha256']);path=jar_audit.local_path(row['path']);stat=path.stat()
    stamp=(stat.st_size,stat.st_mtime_ns)
    if key not in cache:
        with path.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual!=row['sha256']:raise ValueError('Catalog hash mismatch')
        with zipfile.ZipFile(path) as z:jar_audit.validate_entries(z.infolist())
        cache[key]=(path,stamp)
    elif cache[key]!=(path,stamp):raise ValueError('JAR changed during inspection')
    return path,stamp


def read_recipe(row,name,cache,policy=None):
    path,stamp=checked_path(row,cache,policy)
    with zipfile.ZipFile(path) as z:
        matches=[i for i in z.infolist() if i.filename==name]
        if len(matches)!=1:raise ValueError('Recipe path is missing or ambiguous')
        data=jar_audit.read_limited(z,matches[0],MAX_RECIPE_BYTES)
        obj=json.loads(data.decode('utf-8-sig'),parse_constant=reject_constant)
    after=path.stat()
    if (after.st_size,after.st_mtime_ns)!=stamp:raise ValueError('JAR changed during inspection')
    if not isinstance(obj,dict):raise ValueError('Recipe JSON root is not an object')
    canonical=json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
    result=obj.get('result');encoded=json.dumps(result,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
    conditions=obj.get('neoforge:conditions',[])
    condition_types=sorted({x['type'] for x in conditions if isinstance(x,dict) and isinstance(x.get('type'),str) and len(x['type'])<=256}) if isinstance(conditions,list) else []
    return {'raw_sha256':hashlib.sha256(data).hexdigest(),'canonical_sha256':hashlib.sha256(canonical).hexdigest(),
            'recipe_type':obj.get('type') if isinstance(obj.get('type'),str) and len(obj['type'])<=256 else None,
            'result':result if len(encoded.encode('utf-8'))<=MAX_RESULT_BYTES else None,
            'result_truncated':len(encoded.encode('utf-8'))>MAX_RESULT_BYTES,
            'conditions_present':any(k in obj for k in ('neoforge:conditions','forge:conditions','fabric:load_conditions')),
            'neoforge_condition_types':condition_types[:50], 'condition_types_truncated':len(condition_types)>50,
            'explicit_neoforge_false': 'neoforge:false' in condition_types}


def build(overlaps,catalog):
    policy=artifact_rights.load_policy_with_backlog(catalog)
    lookup={(r['record_id'],r['sha256']):r for r in catalog}
    if len(lookup)!=len(catalog):raise ValueError('Duplicate catalog identity')
    selected=[]
    for row in overlaps:
        path=row.get('path','');parts=path.split('/');participants=row.get('participants',[])
        if (len(parts)>=4 and parts[0]=='data' and parts[2] in ('recipe','recipes') and path.endswith('.json')
            and row.get('byte_relation')=='different_bytes' and len({p['record_id'] for p in participants})>1):selected.append(row)
    selected.sort(key=lambda x:x['path']);out=[{'type':'coverage','eligible_paths':len(selected),'processed_paths':min(len(selected),MAX_PATHS),'skipped_due_to_path_limit':max(0,len(selected)-MAX_PATHS),'max_paths':MAX_PATHS,'max_participants':MAX_PARTICIPANTS,'max_recipe_bytes':MAX_RECIPE_BYTES,'scope':'Different raw recipe paths across unselected candidates only; structural equality and parse errors do not resolve pack precedence, conditions, selected recipes or runtime.'}];cache={}
    for row in selected[:MAX_PATHS]:
        participants=[]
        for item in row['participants'][:MAX_PARTICIPANTS]:
            r={k:item[k] for k in ('record_id','sha256','source_url')}
            try:r['recipe']=read_recipe(lookup[(r['record_id'],r['sha256'])],row['path'],cache,policy)
            except (KeyError,ValueError,OSError,UnicodeError,zipfile.BadZipFile,RecursionError) as exc:r['error']=str(exc)
            participants.append(r)
        hashes={x['recipe']['canonical_sha256'] for x in participants if 'recipe' in x}
        relation=('unknown' if len(participants)!=len(row['participants']) or any('error' in p for p in participants)
                  else 'same_structural_json' if len(hashes)==1 else 'different_structural_json')
        out.append({'type':'recipe_overlap','path':row['path'],'raw_relation':row['byte_relation'],'structural_relation':relation,
                    'participants':participants,'participants_skipped':max(0,len(row['participants'])-MAX_PARTICIPANTS),
                    'scope':'Static strict-JSON comparison of exact candidates; different content is not proof of conflict. Conditions, data-pack precedence, dynamic recipes and runtime are unverified.'})
    out[0]['rights_hold_skipped']=artifact_rights.held_refs(catalog,policy)
    out[0]['scan_incomplete']=bool(out[0]['rights_hold_skipped'] or out[0]['skipped_due_to_path_limit'])
    return out


def main():
    parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group();g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');args=parser.parse_args()
    try:
        catalog=[json.loads(x) for x in CATALOG.read_text(encoding='utf-8').splitlines() if x];overlaps=[json.loads(x) for x in OVERLAPS.read_text(encoding='utf-8').splitlines() if x];rows=build(overlaps,catalog);text=''.join(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for x in rows)
        if args.write:OUTPUT.write_text(text,encoding='utf-8',newline='\n');print('Wrote',len(rows)-1,'recipe overlap analyses.');return 0
        if args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:print('Recipe overlap analysis missing or stale.',file=sys.stderr);return 1
            print('Recipe overlap analysis matches local candidates and overlap report.');return 0
        print(text,end='');return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:print('ERROR: '+str(exc),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
