"""Inventory documented pre-1.21 datapack paths in hash-verified candidate JARs.

This is a bounded outer-archive static lead, not proof of what the game loads.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import zlib
import lzma
import jar_audit
import artifact_rights

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
OUTPUT=ROOT/'docs/research/artifact-legacy-datapack-paths.jsonl'
SOURCE='https://www.minecraft.net/en-us/article/minecraft-java-edition-1-21'
TOP={'structures':('structure','.nbt'),'advancements':('advancement','.json'),
     'recipes':('recipe','.json'),'loot_tables':('loot_table','.json'),
     'predicates':('predicate','.json'),'item_modifiers':('item_modifier','.json'),
     'functions':('function','.mcfunction')}
TAGS={'functions':'function','items':'item','blocks':'block',
      'entity_types':'entity_type','fluids':'fluid','game_events':'game_event'}
LIMITS={'catalog_bytes':32*1024*1024,'catalog_candidates':10000,
        'archive_bytes_total':8*1024*1024*1024,'zip_entries_total':2000000,
        'pair_file_bytes':2*1024*1024,'pair_bytes_total':64*1024*1024,
        'pair_attempts':10000,'examples_per_mapping':20}
ERRORS=(ValueError,OSError,zipfile.BadZipFile,EOFError,RuntimeError,NotImplementedError,
        zlib.error,lzma.LZMAError,KeyError,UnicodeError)


def mapped(path):
    """Return the documented mapping label and same-JAR counterpart path."""
    parts=path.split('/')
    if len(parts)<4 or parts[0]!='data' or not parts[1]: return None
    if parts[2] in TOP:
        new,extension=TOP[parts[2]]
        if not path.endswith(extension): return None
        label=parts[2]+' -> '+new
        parts[2]=new
    elif len(parts)>=5 and parts[2]=='tags' and parts[3] in TAGS and path.endswith('.json'):
        label='tags/'+parts[3]+' -> tags/'+TAGS[parts[3]]
        parts[3]=TAGS[parts[3]]
    else:return None
    return label,'/'.join(parts)


def build(rows,digest):
    policy=artifact_rights.load_policy_with_backlog(rows)
    if len(rows)>LIMITS['catalog_candidates']:raise ValueError('catalog candidate limit exceeded')
    records=[];totals=Counter();budget=Counter()
    for row in sorted(rows,key=lambda r:(r['record_id'],r['sha256'],r['path'])):
        ref={k:row.get(k) for k in ('record_id','name','sha256','source_url')}
        item={'type':'candidate','artifact':ref,'legacy_entries':0,'same_jar_counterparts':0,
              'without_same_jar_counterpart':0,'paired_identical_bytes':0,'paired_different_bytes':0,
              'paired_uncompared':0,'mappings':[],'nested_jars_uninspected':0,
              'scan_incomplete':False,'archive_error':None}
        summaries=defaultdict(lambda:{'legacy_entries':0,'same_jar_counterparts':0,
            'without_same_jar_counterpart':0,'paired_identical_bytes':0,'paired_different_bytes':0,
            'paired_uncompared':0,'examples':[],'examples_truncated':False})
        try:
            artifact_rights.assert_allowed(row,policy)
            path=jar_audit.local_path(row['path']);jar_audit.validate_url(row.get('source_url'))
            before=path.stat()
            if budget['archive_bytes']+before.st_size>LIMITS['archive_bytes_total']:
                raise ValueError('aggregate archive byte limit exceeded')
            budget['archive_bytes']+=before.st_size
            with path.open('rb') as handle:
                if hashlib.file_digest(handle,'sha256').hexdigest()!=row['sha256']:
                    raise ValueError('cached JAR digest differs from catalog')
                handle.seek(0)
                with zipfile.ZipFile(handle) as archive:
                    infos=archive.infolist();jar_audit.validate_entries(infos)
                    if budget['zip_entries']+len(infos)>LIMITS['zip_entries_total']:
                        raise ValueError('aggregate ZIP entry limit exceeded')
                    budget['zip_entries']+=len(infos)
                    names={i.filename:i for i in infos if not i.is_dir()}
                    item['nested_jars_uninspected']=sum(n.endswith('.jar') for n in names)
                    if item['nested_jars_uninspected']:item['scan_incomplete']=True
                    for name in sorted(names):
                        match=mapped(name)
                        if match is None:continue
                        label,current=match;entry=summaries[label]
                        entry['legacy_entries']+=1;item['legacy_entries']+=1
                        example={'legacy_path':name,'current_path':current,'comparison':'no_same_jar_counterpart'}
                        if current in names:
                            entry['same_jar_counterparts']+=1;item['same_jar_counterparts']+=1
                            a,b=names[name],names[current]
                            if (a.file_size>LIMITS['pair_file_bytes'] or b.file_size>LIMITS['pair_file_bytes'] or
                                budget['pair_bytes']+a.file_size+b.file_size>LIMITS['pair_bytes_total'] or
                                budget['pair_attempts']>=LIMITS['pair_attempts']):
                                key='paired_uncompared';example['comparison']='pair_read_limit';item['scan_incomplete']=True
                            else:
                                budget['pair_bytes']+=a.file_size+b.file_size;budget['pair_attempts']+=1
                                try:
                                    old=jar_audit.read_limited(archive,a,LIMITS['pair_file_bytes'])
                                    new=jar_audit.read_limited(archive,b,LIMITS['pair_file_bytes'])
                                    key='paired_identical_bytes' if old==new else 'paired_different_bytes'
                                    example['comparison']='identical_bytes' if old==new else 'different_bytes'
                                    example['legacy_sha256']=hashlib.sha256(old).hexdigest()
                                    example['current_sha256']=hashlib.sha256(new).hexdigest()
                                except ERRORS as exc:
                                    key='paired_uncompared';example['comparison']='pair_read_error';example['error']=str(exc)
                                    item['scan_incomplete']=True
                            entry[key]+=1;item[key]+=1
                        else:
                            entry['without_same_jar_counterpart']+=1;item['without_same_jar_counterpart']+=1
                        if len(entry['examples'])<LIMITS['examples_per_mapping']:entry['examples'].append(example)
                        else:
                            entry['examples_truncated']=True
                            item['scan_incomplete']=True
            after=path.stat()
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
                raise ValueError('cached JAR changed during inspection')
            item['mappings']=[dict(mapping=k,**v) for k,v in sorted(summaries.items())]
        except ERRORS as exc:
            item.update(legacy_entries=0,same_jar_counterparts=0,without_same_jar_counterpart=0,
                        paired_identical_bytes=0,paired_different_bytes=0,paired_uncompared=0,
                        mappings=[],nested_jars_uninspected=0,scan_incomplete=True,archive_error=str(exc))
        totals['candidates']+=1
        for k in ('legacy_entries','same_jar_counterparts','without_same_jar_counterpart',
                  'paired_identical_bytes','paired_different_bytes','paired_uncompared','nested_jars_uninspected'):
            totals[k]+=item[k]
        totals['candidates_with_legacy_paths']+=int(item['legacy_entries']>0)
        totals['incomplete_candidates']+=int(item['scan_incomplete'])
        totals['archive_errors']+=int(item['archive_error'] is not None)
        records.append(item)
    coverage={'type':'coverage','schema':'eog-legacy-datapack-paths/v1',
        'catalog_sha256_lf_canonical':digest,'minecraft_baseline':'1.21.1',
        'spec_source':SOURCE,'totals':dict(sorted(totals.items())),
        'budget_used':dict(sorted(budget.items())),'limits':LIMITS,
        'scan_incomplete':bool(totals['incomplete_candidates']),
        'limitations':['Only documented renamed paths and expected file extensions in outer candidate JARs are counted.',
          'A missing counterpart means only absent in the same outer JAR, not absent from other mods, data packs, generated content or nested archives.',
          'Legacy files may be intentionally included for other loader or game versions; candidate selection, loader transformations, conditions, precedence and runtime are not established.',
          'An identical or different same-JAR counterpart is a raw-byte observation, not a claim about semantic equivalence or loading.',
          'Nested JARs, unrecognized paths, skipped comparisons, failed archives and example truncation limit coverage.']}
    coverage['rights_hold_skipped']=artifact_rights.held_refs(rows,policy)
    return [coverage]+records


def pairs(items):
    d={}
    for k,v in items:
        if k in d:raise ValueError('duplicate catalog JSON key')
        d[k]=v
    return d


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    g=parser.add_mutually_exclusive_group();g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true')
    args=parser.parse_args(argv)
    try:
        if CATALOG.stat().st_size>LIMITS['catalog_bytes']:raise ValueError('catalog byte limit exceeded')
        raw=CATALOG.read_bytes()
        if len(raw)>LIMITS['catalog_bytes']:raise ValueError('catalog byte limit exceeded')
        canonical=raw.replace(b'\r\n',b'\n');rows=[]
        for line in canonical.decode('utf-8-sig').splitlines():
            if not line.strip():continue
            row=json.loads(line,object_pairs_hook=pairs)
            if not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k] for k in ('record_id','path','sha256')):
                raise ValueError('invalid catalog identity')
            rows.append(row)
            if len(rows)>LIMITS['catalog_candidates']:raise ValueError('catalog candidate limit exceeded')
        report=build(rows,hashlib.sha256(canonical).hexdigest())
        text=''.join(json.dumps(r,ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n' for r in report)
        if args.write:
            tmp=OUTPUT.with_name(OUTPUT.name+'.tmp')
            with tmp.open('x',encoding='utf-8',newline='\n') as handle:handle.write(text)
            tmp.replace(OUTPUT);print('Wrote legacy datapack path inventory for',len(rows),'candidates.')
        elif args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:
                print('ERROR: legacy datapack path report missing or stale',file=sys.stderr);return 1
            print('Legacy datapack path inventory matches catalog and local JARs.')
        else:print(text,end='')
        return 0
    except ERRORS+(TypeError,) as exc:
        print('ERROR: '+str(exc),file=sys.stderr);return 1

if __name__=='__main__':raise SystemExit(main())
