"""Inventory literal cross-namespace recipe ingredients in exact candidate JARs.

A namespace without an observed mod ID is a research lead, not a missing-mod
assertion. No archive is extracted, no candidate is installed or executed.
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys, zipfile
from collections import Counter, defaultdict
from pathlib import Path
import artifact_rights
import jar_audit

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
OUTPUT=ROOT/'docs/research/artifact-recipe-namespace-leads.jsonl'
MAX_FILES=12000
MAX_FILE_BYTES=512*1024
MAX_CANDIDATE_BYTES=32*1024*1024
MAX_TOTAL_FILES=200000
MAX_TOTAL_BYTES=768*1024*1024
MAX_NAMESPACES=100
MAX_EXAMPLES=8
MAX_ERROR_EXAMPLES=20
RESOURCE=re.compile(r'^[a-z0-9_.-]+:[a-z0-9/._-]+$')
INPUT_FIELDS=('key','ingredient','ingredients','input','inputs','base','addition','template','material','tool','catalyst','catalysts')
CONDITION_KEYS=('neoforge:conditions','forge:conditions','fabric:load_conditions')


def unique_pairs(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate JSON key')
        result[key]=value
    return result


def invalid_constant(_):
    raise ValueError('Invalid JSON constant')


def literal_references(recipe):
    """Find explicit item/tag object keys within selected ingredient-shaped fields."""
    found=set()
    def visit(value):
        if isinstance(value,dict):
            for key,child in value.items():
                if key in ('item','tag') and isinstance(child,str) and RESOURCE.fullmatch(child):
                    found.add((key,child))
                elif isinstance(child,(dict,list)):
                    visit(child)
        elif isinstance(value,list):
            for child in value:visit(child)
    for key in INPUT_FIELDS:
        if key in recipe:visit(recipe[key])
    return found


def unobserved(references, known_ids):
    return sorted((kind,value) for kind,value in references
        if value.split(':',1)[0] not in known_ids
        and not (kind=='tag' and value.split(':',1)[0] in ('c','forge')))


def scan(row, policy, known_ids, totals):
    artifact_rights.assert_allowed(row,policy)
    path=jar_audit.local_path(row['path']);before=path.stat()
    with path.open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
        if digest!=row['sha256']:raise ValueError('Candidate SHA-256 mismatch')
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            infos=archive.infolist();jar_audit.validate_entries(infos)
            entries=[i for i in infos if not i.is_dir() and i.filename.endswith('.json')
                     and len(i.filename.split('/'))>=4 and i.filename.split('/')[0]=='data'
                     and i.filename.split('/')[2] in ('recipe','recipes')]
            entries.sort(key=lambda i:i.filename)
            counts=Counter();conditioned=Counter();examples=defaultdict(list);errors=[]
            attempted=parsed=skipped=used=error_count=0
            for info in entries:
                if (attempted>=MAX_FILES or info.file_size>MAX_FILE_BYTES or used+info.file_size>MAX_CANDIDATE_BYTES
                    or totals['files']>=MAX_TOTAL_FILES or totals['bytes']+info.file_size>MAX_TOTAL_BYTES):
                    skipped+=1;continue
                attempted+=1;used+=info.file_size;totals['files']+=1;totals['bytes']+=info.file_size
                try:
                    obj=json.loads(jar_audit.read_limited(archive,info,MAX_FILE_BYTES).decode('utf-8-sig'),
                                   object_pairs_hook=unique_pairs,parse_constant=invalid_constant)
                    if not isinstance(obj,dict):raise ValueError('Recipe root is not an object')
                    refs=unobserved(literal_references(obj),known_ids);parsed+=1
                    grouped=defaultdict(list)
                    for kind,value in refs:grouped[value.split(':',1)[0]].append({'kind':kind,'value':value})
                    for namespace,values in grouped.items():
                        counts[namespace]+=1
                        condition=any(k in obj for k in CONDITION_KEYS)
                        if condition:conditioned[namespace]+=1
                        if len(examples[namespace])<MAX_EXAMPLES:
                            examples[namespace].append({'recipe_path':info.filename,'references':values[:MAX_EXAMPLES],
                                'references_truncated':len(values)>MAX_EXAMPLES,'recognized_root_condition_present':condition})
                except (ValueError,UnicodeError,zipfile.BadZipFile,RecursionError) as exc:
                    error_count+=1
                    if len(errors)<MAX_ERROR_EXAMPLES:errors.append({'recipe_path':info.filename,'error':str(exc)[:250]})
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Candidate changed during scan')
    namespaces=sorted(counts)
    leads=[{'namespace':n,'recipe_files':counts[n],'files_with_recognized_root_condition':conditioned[n],
            'files_without_recognized_root_condition':counts[n]-conditioned[n],'examples':examples[n],
            'examples_truncated':counts[n]>len(examples[n])} for n in namespaces[:MAX_NAMESPACES]]
    return {'record_id':row['record_id'],'sha256':digest,'source_url':row['source_url'],
            'status':'scanned','recipe_files_seen':len(entries),'attempted':attempted,'parsed':parsed,
            'skipped_due_to_limits':skipped,'bytes_attempted':used,'parse_errors':error_count,
            'error_examples':errors,'error_examples_truncated':error_count>len(errors),
            'namespace_leads':leads,'namespaces_truncated':max(0,len(namespaces)-MAX_NAMESPACES),
            'scan_incomplete':bool(skipped or error_count or len(namespaces)>MAX_NAMESPACES)}


def build(rows):
    policy=artifact_rights.load_policy_with_backlog(rows)
    if len({(r['record_id'],r['sha256']) for r in rows})!=len(rows):raise ValueError('Duplicate catalog identity')
    eligible=[r for r in rows if not artifact_rights.is_held(r,policy)]
    known_ids={'minecraft','neoforge'}
    for row in eligible:
        for name in row.get('mod_ids',[]):
            if isinstance(name,str) and re.fullmatch(r'[a-z0-9_.-]+',name):known_ids.add(name)
    totals={'files':0,'bytes':0};results=[]
    for row in sorted(rows,key=lambda x:(x['record_id'],x['sha256'])):
        if artifact_rights.is_held(row,policy):
            results.append({'record_id':row['record_id'],'sha256':row['sha256'],'source_url':row['source_url'],
                            'status':'rights_review_hold','scan_incomplete':True})
            continue
        try:results.append(scan(row,policy,known_ids,totals))
        except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:
            results.append({'record_id':row['record_id'],'sha256':row['sha256'],'source_url':row['source_url'],
                            'status':'unavailable_or_invalid','error':str(exc)[:250],'scan_incomplete':True})
    canonical=''.join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows).encode('utf-8')
    coverage={'type':'coverage','schema':'eog-recipe-namespace-leads/v1','catalog_sha256_canonical':hashlib.sha256(canonical).hexdigest(),
       'catalog_candidates':len(rows),'observed_mod_ids':len(known_ids),'files_attempted':totals['files'],'bytes_attempted':totals['bytes'],
       'rights_hold_count':sum(r['status']=='rights_review_hold' for r in results),
       'unavailable_count':sum(r['status']=='unavailable_or_invalid' for r in results),
       'candidates_with_leads':sum(bool(r.get('namespace_leads')) for r in results),
       'candidates_incomplete':sum(bool(r['scan_incomplete']) for r in results),
       'limits':{'max_files_per_candidate':MAX_FILES,'max_file_bytes':MAX_FILE_BYTES,'max_candidate_bytes':MAX_CANDIDATE_BYTES,
                 'max_total_files':MAX_TOTAL_FILES,'max_total_bytes':MAX_TOTAL_BYTES,'max_namespaces':MAX_NAMESPACES,
                 'max_examples':MAX_EXAMPLES,'max_error_examples':MAX_ERROR_EXAMPLES},
       'scope':'Exact unselected outer JARs; literal item/tag keys in selected ingredient-shaped recipe fields only. '
               'Namespace absent from observed candidate mod IDs is not proof of missing registration or mod. '
               'Tag namespaces c and forge are omitted; minecraft and neoforge are treated as baseline namespaces. '
               'Nested JARs, custom codecs, bare string ingredients, aliases, tags, conditions, datapack priority, '
               'registries, actual selection and runtime remain unresolved.'}
    return [coverage]+[dict(type='candidate',**r) for r in results]


def main():
    parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group(required=True)
    g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');args=parser.parse_args()
    try:
        rows=[json.loads(x) for x in CATALOG.read_text(encoding='utf-8').splitlines() if x]
        out=build(rows);text=''.join(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n' for x in out)
        if args.write:OUTPUT.write_text(text,encoding='utf-8',newline='\n');print('Wrote',len(out)-1,'candidate scans; incomplete:',out[0]['candidates_incomplete'])
        elif not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:raise ValueError('Recipe namespace report missing or stale')
        else:print('Recipe namespace report matches the catalog and cache.')
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:print('ERROR:',str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
