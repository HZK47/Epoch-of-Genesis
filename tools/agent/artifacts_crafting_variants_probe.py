"""Compare two hash-pinned Artifacts Crafting alternatives without executing them."""
from __future__ import annotations
import argparse, hashlib, json, sys, tomllib, zipfile
from pathlib import Path
import artifact_rights
import jar_audit

ROOT=Path(__file__).resolve().parents[2]
RID='manifest:000354'
OUTPUT=ROOT/'docs/research/artifacts-crafting-variants-evidence.json'
VARIANTS={
 'standard':{'sha256':'ef2cbfd1585f3db5d8956a56713ac604b80c2c0808da275f028a0e689090a222','provider_version_id':'7uDzmQVC'},
 'rpg':{'sha256':'f466815342c4a59b4d7df04d437cd432cfa092ee4a74481041c0ac626b083f50','provider_version_id':'Q1Uu7dRa'},
}
MAX_RECIPES=1000
MAX_RECIPE_BYTES=256*1024
MAX_RECIPE_TOTAL=16*1024*1024


def pairs_no_duplicates(pairs):
    obj={}
    for key,value in pairs:
        if key in obj:raise ValueError('Duplicate JSON key')
        obj[key]=value
    return obj


def reject_constant(value):
    raise ValueError('Invalid JSON constant')


def references(value):
    found=set()
    def visit(node):
        if isinstance(node,dict):
            for key,val in node.items():
                if key in ('item','tag') and isinstance(val,str):found.add(key+':'+val)
                else:visit(val)
        elif isinstance(node,list):
            for val in node:visit(val)
    visit(value)
    return sorted(found)


def read_archive(path,expected):
    known=[]
    for filename in ('artifact-catalog.jsonl','artifact-acquisition-backlog.jsonl'):
        with (ROOT/'docs/research'/filename).open(encoding='utf-8') as handle:
            known.extend(json.loads(line) for line in handle if line.strip())
    policy=artifact_rights.load_policy(known)
    artifact_rights.assert_allowed({'record_id':RID,'sha256':expected},policy)
    path=jar_audit.local_path(path);before=path.stat()
    with path.open('rb') as stream:
        digest=hashlib.file_digest(stream,'sha256').hexdigest()
        if digest!=expected:raise ValueError('Candidate hash mismatch')
        stream.seek(0)
        with zipfile.ZipFile(stream) as jar:
            infos=jar.infolist();jar_audit.validate_entries(infos)
            selected=[i for i in infos if i.filename.startswith('data/') and '/recipe/' in i.filename and i.filename.endswith('.json')]
            if len(selected)>MAX_RECIPES or sum(i.file_size for i in selected)>MAX_RECIPE_TOTAL:raise ValueError('Recipe scan limit exceeded')
            recipes={}
            for info in selected:
                raw=jar_audit.read_limited(jar,info,MAX_RECIPE_BYTES)
                obj=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=pairs_no_duplicates,parse_constant=reject_constant)
                if not isinstance(obj,dict):raise ValueError('Recipe must be an object')
                recipes[info.filename]=obj
            meta=tomllib.loads(jar_audit.read_limited(jar,jar.getinfo('META-INF/neoforge.mods.toml'),256*1024).decode('utf-8-sig'))
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Candidate changed during inspection')
    return recipes,meta


def describe(obj):
    result=obj.get('result')
    canonical=json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
    return {'structural_sha256':hashlib.sha256(canonical).hexdigest(),
            'recipe_type':obj.get('type'),
            'result_id':result.get('id') if isinstance(result,dict) else None,
            'ingredient_references':references({'key':obj.get('key'), 'ingredients':obj.get('ingredients'), 'ingredient':obj.get('ingredient')}),
            'conditions_present':any(k in obj for k in ('neoforge:conditions','forge:conditions','fabric:load_conditions'))}


def compare(standard,rpg):
    a,b=set(standard),set(rpg)
    return {'standard_recipe_count':len(a),'rpg_recipe_count':len(b),
            'standard_only':[{'path':p,**describe(standard[p])} for p in sorted(a-b)],
            'rpg_only':[{'path':p,**describe(rpg[p])} for p in sorted(b-a)],
            'changed_shared':[{'path':p,'standard':describe(standard[p]),'rpg':describe(rpg[p])} for p in sorted(a&b) if standard[p]!=rpg[p]],
            'structurally_equal_shared_count':sum(standard[p]==rpg[p] for p in a&b)}


def inspect():
    scanned={};versions={}
    for label,row in VARIANTS.items():
        path=ROOT/'.cache/mod-research/artifacts'/('manifest-000354--'+row['sha256']+'.jar')
        recipes,meta=read_archive(path,row['sha256']);scanned[label]=recipes
        versions[label]={'sha256':row['sha256'],'provider_version_url':'https://api.modrinth.com/v2/version/'+row['provider_version_id'],
            'mod_ids':[x.get('modId') for x in meta.get('mods',[])], 'declared_dependencies':meta.get('dependencies',{})}
    return {'schema':'eog-artifacts-crafting-variant-comparison/v1','record_id':RID,'variants':versions,
      'comparison':compare(scanned['standard'],scanned['rpg']),
      'scope':'Exact unselected alternatives for Minecraft 1.21.1; no pack edition is selected. Strict JSON comparison of data/*/recipe/*.json only.',
      'limitations':['Different structural JSON does not establish which recipes load, their actual progression cost, or runtime behavior.',
       'No other datapack, config, tags, generated recipes, resource overrides, or missing registry entries are resolved.',
       'The two archives declare the same mod ID and version; the owner-intended edition and legal redistribution are unresolved.'],
      'limits':{'max_recipes_per_archive':MAX_RECIPES,'max_recipe_bytes':MAX_RECIPE_BYTES,'max_total_recipe_bytes':MAX_RECIPE_TOTAL}}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');p.add_argument('--write',action='store_true');args=p.parse_args()
    if args.check and args.write:p.error('Choose only one mode')
    try:
        data=inspect()
        if args.check:
            if json.loads(OUTPUT.read_text(encoding='utf-8'))!=data:raise ValueError('Evidence is missing or stale')
            print('Exact candidate recipe comparison matches recorded evidence.')
        elif args.write:
            OUTPUT.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n');print('Wrote',OUTPUT.relative_to(ROOT))
        else:print(json.dumps(data,sort_keys=True,indent=2))
        return 0
    except (OSError,ValueError,KeyError,UnicodeError,zipfile.BadZipFile) as exc:
        print('ERROR:',str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
