"""Compare four exact version-labelled pairs without loading any mod code."""
from __future__ import annotations
import argparse, collections, hashlib, json, sys, tomllib, zipfile
from pathlib import Path
import artifact_rights
import jar_audit

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/research/inspections/provider-variant-pairs-evidence.json'
CASES={
 'manifest:000513':(('JAkdcjxJ','7b020d8cc1de2c4f49bec71d16df8838fb55e580ea8b37b146eac60b10a371fa'),('t7NVzCoW','ba2b091127dc5bbff4f9ea2b6e04593544b4f64cc602c9eef6154808963bbc16')),
 'manifest:000577':(('bDhRLJVp','3ddf2c8212f20ad978ba296297a22da9a41f32a090714e54d7e2f431176b74c4'),('oBllvIgO','b8e73636dca82c849591a6d7769e7b39a1b20f75f82637656604027f5f947bcf')),
 'manifest:000414':(('bPhEKzZO','e333e4b62d204c7aafe365331a940ed5af349ba24e529368e15970785ff65b75'),('ykrnQZia','c70a4c5540b41a4fb4561a4d8255d2814e17f0609e7ee032fbc00216c35c5bec')),
 'manifest:000697':(('FRuLJsBp','5ad29f3287e9c6f5b20638f051597918657886a0cdbc5123cf20505210584ac4'),('kXoWG6li','a29a48365871fe95cabf0a1127136bba8584da6802386bf1bb81d893fd01b614')),
}
MAX_FILES=2000
MAX_EXPANDED=32*1024*1024
MAX_MEMBER=8*1024*1024


def scan(jar,identity,digest,policy):
    artifact_rights.assert_allowed({'record_id':identity,'sha256':digest},policy)
    path=jar_audit.local_path(jar);before=path.stat()
    with path.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=digest:raise ValueError('Candidate hash mismatch')
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            infos=z.infolist();jar_audit.validate_entries(infos)
            files=[i for i in infos if not i.is_dir()]
            if len(files)>MAX_FILES or sum(i.file_size for i in files)>MAX_EXPANDED:raise ValueError('Pair scan limit exceeded')
            if len({i.filename for i in files})!=len(files):raise ValueError('Ambiguous duplicate entry')
            entries={};classes=collections.Counter();meta=None
            for info in sorted(files,key=lambda x:x.filename):
                content=jar_audit.read_limited(z,info,MAX_MEMBER)
                entries[info.filename]=hashlib.sha256(content).hexdigest()
                if info.filename.endswith('.class'):
                    if len(content)<8 or content[:4]!=b'\xca\xfe\xba\xbe':raise ValueError('Invalid class header')
                    classes[str(int.from_bytes(content[6:8],'big'))+'.'+str(int.from_bytes(content[4:6],'big'))]+=1
                if info.filename=='META-INF/neoforge.mods.toml':meta=tomllib.loads(content.decode('utf-8-sig'))
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Candidate changed during scan')
    if not isinstance(meta,dict):raise ValueError('Missing NeoForge metadata')
    versions={m['modId']:m['version'] for m in meta.get('mods',[])}
    return entries,{'declared_mod_versions':versions,'dependencies':meta.get('dependencies',{}),'classfile_major_minor_counts':dict(sorted(classes.items()))}


def kind(path):
    if path.endswith('.class'):return 'class'
    if path.startswith('data/') and ('/recipe/' in path or '/recipes/' in path):return 'recipe'
    if path.startswith('data/'):return 'other_data'
    if path.startswith('assets/'):return 'assets'
    return 'metadata_or_other'


def compare(left,right):
    a,b=set(left),set(right)
    changed=sorted(p for p in a&b if left[p]!=right[p])
    return {'first_only_paths':sorted(a-b),'second_only_paths':sorted(b-a),'changed_shared_paths':changed,
            'unchanged_shared_count':len(a&b)-len(changed),'changed_by_category':dict(sorted(collections.Counter(kind(p) for p in changed).items()))}


def run():
    known=[]
    for name in ('artifact-catalog.jsonl','artifact-acquisition-backlog.jsonl'):
        with (ROOT/'docs/research'/name).open(encoding='utf-8') as f:known.extend(json.loads(x) for x in f if x.strip())
    policy=artifact_rights.load_policy(known);results=[]
    for rid,variants in sorted(CASES.items()):
        scanned=[];details=[]
        for vid,sha in variants:
            jar=ROOT/'.cache/mod-research/artifacts'/(rid.replace(':','-')+'--'+sha+'.jar')
            entries,metadata=scan(jar,rid,sha,policy);scanned.append(entries)
            receipt=json.loads(jar.with_suffix('.json').read_text(encoding='utf-8'))
            if receipt.get('record_id')!=rid or receipt.get('sha256')!=sha or '/versions/'+vid+'/' not in receipt.get('source_url',''):raise ValueError('Receipt identity mismatch')
            details.append({'provider_version_id':vid,'sha256':sha,'source_url':receipt['source_url'],'metadata':metadata})
        results.append({'record_id':rid,'variants':details,'comparison':compare(*scanned)})
    return {'schema':'eog-provider-variant-pairs/v1','pairs':results,'scope':'Exact unselected candidate bytes and archive-member hashes only; no mod code executed and no runtime or compatibility inference.',
      'limitations':['Same paths with different bytes do not establish semantic differences, reachability or runtime behavior.', 'NeoForge declarations, provider release IDs and names do not establish actual selection or distribution rights.', 'Header screening does not establish API availability, bytecode verification or successful class loading.'],
      'limits':{'max_files':MAX_FILES,'max_expanded_bytes':MAX_EXPANDED,'max_member_bytes':MAX_MEMBER}}


def main():
    p=argparse.ArgumentParser(description=__doc__);m=p.add_mutually_exclusive_group(required=True);m.add_argument('--check',action='store_true');m.add_argument('--write',action='store_true');args=p.parse_args()
    try:
        result=run()
        if args.write:OUT.write_text(json.dumps(result,sort_keys=True,indent=2,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n');print('Wrote exact candidate comparison')
        elif json.loads(OUT.read_text(encoding='utf-8'))==result:print('Exact candidate comparison matches')
        else:raise ValueError('Evidence differs')
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:print('ERROR:',str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
