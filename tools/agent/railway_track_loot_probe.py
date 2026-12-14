"""Inspect pinned railway track loot JSON without extraction or game execution."""
from __future__ import annotations
import argparse, hashlib, json, re, sys, zipfile
from collections import Counter, defaultdict
from pathlib import Path
import artifact_rights, jar_audit

ROOT=Path(__file__).resolve().parents[2]
RECORD='manifest:001091'
SHA='64b74ddad661deae1cfe7e8334cfa3d39bb8ef7b761f83595ba0476c4a9bb1d5'
ARCHIVE='.cache/mod-research/artifacts/manifest-001091--'+SHA+'.jar'
SOURCE='https://cdn.modrinth.com/data/L3Jv0QZI/versions/czVeSmZo/railways-0.3.0-beta.2%2Bneoforge-mc1.21.1.jar'
OUT=ROOT/'docs/research/railway-track-loot-evidence.json'
PREFIX='data/railways/loot_table/blocks/track_'
MAX_ENTRY=128*1024
MAX_TRACKS=1000
MAX_TOTAL=32*1024*1024
COLLISION={
 'assets/railways/models/block/bogey/wide/scotch_yoke/Broad_Gauge_L_0-2-0.bbmodel',
 'assets/railways/models/block/bogey/wide/scotch_yoke/broad_gauge_l_0-2-0.bbmodel'}
COLLISION_SHA='fdaaf43a7c74da3b87e9a8478493af5b69f2a05a864a52fd7d20c8dccfebd0f3'
GROUPS=('blue_skies','natures_spirit','create_dd')

def strict_json(raw):
    def pairs(items):
        out={}
        for key,value in items:
            if key in out:raise ValueError('Duplicate JSON key')
            out[key]=value
        return out
    def no_constant(value):raise ValueError('Non-finite JSON number')
    result=json.loads(raw.decode('utf-8'),object_pairs_hook=pairs,parse_constant=no_constant)
    if not isinstance(result,dict):raise ValueError('Loot-table JSON must be an object')
    return result

def classify(path, obj):
    name=path.removeprefix(PREFIX)
    matched=[group for group in GROUPS if name.startswith(group+'_')]
    if len(matched)>1:raise ValueError('Ambiguous prefix')
    cond=obj.get('conditions')
    modids=[]
    if cond is not None:
        if not isinstance(cond,list):raise ValueError('Unexpected root conditions')
        for item in cond:
            if not isinstance(item,dict) or item.get('condition')!='neoforge:mod_loaded' or not isinstance(item.get('modid'),str):
                raise ValueError('Unexpected condition object')
            modids.append(item['modid'])
    return {'group':matched[0] if matched else None,'root_conditions':cond is not None,
            'root_neoforge_conditions':'neoforge:conditions' in obj,'modids':modids}

def inspect(root):
    root=root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root/'.git').exists():
        raise ValueError('Input root must contain this worktree and its Git repository')
    artifact_rights.POLICY_PATH=root/'docs/research/artifact-rights-hold.json'
    artifact_rights.CATALOG_PATH=root/'docs/research/artifact-catalog.jsonl'
    artifact_rights.BACKLOG_PATH=root/'docs/research/artifact-acquisition-backlog.jsonl'
    policy=artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({'record_id':RECORD,'sha256':SHA},policy)
    path=(root/ARCHIVE).resolve(strict=True)
    if not path.is_relative_to((root/'.cache/mod-research/artifacts').resolve()):
        raise ValueError('Artifact path outside cache')
    before=path.stat()
    if before.st_size>jar_audit.MAX_ARCHIVE:raise ValueError('Archive too large')
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=SHA:raise ValueError('Artifact SHA-256 mismatch')
        f.seek(0)
        with zipfile.ZipFile(f) as archive:
            infos=archive.infolist()
            if len(infos)>jar_audit.MAX_ENTRIES:raise ValueError('Archive entry limit exceeded')
            names=set();groups=defaultdict(list);expanded=0
            for info in infos:
                jar_audit.validate_entries([info])
                if info.filename in names:raise ValueError('Exact duplicate path')
                names.add(info.filename);groups[info.filename.casefold()].append(info)
                expanded+=info.file_size
                if expanded>jar_audit.MAX_TOTAL_UNPACKED:raise ValueError('Expanded byte limit exceeded')
            collisions=[v for v in groups.values() if len(v)>1]
            if len(collisions)!=1 or {x.filename for x in collisions[0]}!=COLLISION:
                raise ValueError('Unexpected case-collision')
            for info in collisions[0]:
                if hashlib.sha256(jar_audit.read_limited(archive,info,jar_audit.MAX_METADATA)).hexdigest()!=COLLISION_SHA:
                    raise ValueError('Known collision content changed')
            tracks=sorted((i for i in infos if not i.is_dir() and i.filename.startswith(PREFIX) and i.filename.endswith('.json')),key=lambda i:i.filename)
            if len(tracks)>MAX_TRACKS:raise ValueError('Track limit exceeded')
            counts=Counter();modids=Counter();affected=Counter();entry_hashes=[];total=0
            for info in tracks:
                total+=info.file_size
                if total>MAX_TOTAL:raise ValueError('Track data byte limit exceeded')
                raw=jar_audit.read_limited(archive,info,MAX_ENTRY)
                item=classify(info.filename,strict_json(raw))
                entry_hashes.append([info.filename,hashlib.sha256(raw).hexdigest()])
                counts['root_conditions' if item['root_conditions'] else 'without_root_conditions']+=1
                counts['root_neoforge_conditions' if item['root_neoforge_conditions'] else 'without_root_neoforge_conditions']+=1
                modids.update(item['modids'])
                if item['group']:
                    affected[item['group']]+=1
                    if item['root_conditions'] or item['root_neoforge_conditions']:
                        raise ValueError('Affected prefix condition changed')
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Artifact changed')
    return {'schema':'eog-railway-track-loot/v1','record_id':RECORD,'sha256':SHA,'source_url':SOURCE,
            'archive_entries':len(infos),'track_files':len(tracks),'track_bytes':total,
            'root_key_counts':dict(sorted(counts.items())),'root_mod_loaded_modids':dict(sorted(modids.items())),
            'unconditional_selected_prefix_counts':dict(sorted(affected.items())),
            'track_paths_and_hashes_sha256':hashlib.sha256(json.dumps(entry_hashes,separators=(',',':')).encode()).hexdigest(),
            'scope':'Exact unselected candidate only; archive members read by ZIP identity without extraction or mod execution.',
            'limits':['Root key shape is not proof of codec behavior, registry membership, effective pack order or runtime results.',
                      'The general archive guard still rejects the known case collision; this probe permits only the pinned two equal-hash model assets.',
                      'Unconditional files include ordinary tracks; prefix labels do not establish absent mods or unregistered items.'],
            'caps':{'track_files':MAX_TRACKS,'single_json_bytes':MAX_ENTRY,'track_total_bytes':MAX_TOTAL}}

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true')
    p.add_argument('--input-root',type=Path,default=ROOT);a=p.parse_args()
    try:
        result=inspect(a.input_root)
        if a.write:
            OUT.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
            print('Wrote',result['track_files'],'track observations.')
        elif json.loads(OUT.read_text(encoding='utf-8'))==result:print('All pinned railway loot observations match.')
        else:raise ValueError('Recorded evidence differs')
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,UnicodeError) as exc:
        print('ERROR:',exc,file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
