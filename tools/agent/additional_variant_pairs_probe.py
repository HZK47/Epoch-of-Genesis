"""Compare five exact provider-labelled candidate pairs without executing mod code."""
from __future__ import annotations
import argparse,collections,hashlib,io,json,sys,tomllib,zipfile
from pathlib import Path
import artifact_rights
import jar_audit
import research_variant_pairs_probe as pair

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'docs/research/inspections/additional-variant-pairs-evidence.json'
CASES={
 'manifest:000800':(('5FCWwel7','068e3e011a0e94697aabf12c643450235101628cc49ece816e7c6c154c5439f0'),('PwZNo317','7f45b2849d1c7c1bde48d74c3c4f960431f6a50d1e58397d0cdb1e41d61efba7')),
 'manifest:000939':(('A9TVfJO0','d027006a18a6686752805cdc17d09763d7d30fdabda963ce36b8f0a8f55a6e3d'),('VkpANa50','3c403356b1efa7640426039c6fb03e0468c78191accccd62d7d9d778eab45083')),
 'manifest:001130':(('Oha8grb6','29d53f61309f3a74aa93fb5a17550e8906292b38e57ae10f57349760e406912c'),('m8qvxZIS','9856f3ec50a9182cdd768f12f1a0477f4cebe78bb1adb5422588f1f742f94b10')),
 'manifest:001133':(('CGYUAAJK','3ddbd948e5f32bcae9b1e1f035a267a4f342fb935fbe9e643c9b200339c46282'),('gfWwPb0S','70fb8a3a21cf7d51d82aa0b2fc516de4524acf8403e85bf5102b9c55cc728da3')),
 'manifest:001219':(('5YvyCzkd','42c7c659a631eb1b23332aa6e7c0c84dc678ea0d24c8ab5c545d128edc37052d'),('Njf4iKsi','e3eb2f97e6c8b4f075b57034ddf5fb3651dce710836e95159faf25941d97148d')),
}


def scan_bootstrap(jar,rid,sha,policy):
    """Inspect this exact LightLoad bootstrap and its single named payload, without extraction."""
    artifact_rights.assert_allowed({'record_id':rid,'sha256':sha},policy)
    path=jar_audit.local_path(jar);before=path.stat()
    with path.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=sha:raise ValueError('Candidate hash mismatch')
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            infos=z.infolist();jar_audit.validate_entries(infos);files=[i for i in infos if not i.is_dir()]
            if len(files)>pair.MAX_FILES or sum(i.file_size for i in files)>pair.MAX_EXPANDED:raise ValueError('Pair scan limit exceeded')
            if len({i.filename for i in files})!=len(files):raise ValueError('Ambiguous entry')
            entries={};classes=collections.Counter()
            for info in sorted(files,key=lambda x:x.filename):
                data=jar_audit.read_limited(z,info,pair.MAX_MEMBER);entries[info.filename]=hashlib.sha256(data).hexdigest()
                if info.filename.endswith('.class'):
                    if len(data)<8 or data[:4]!=b'\xca\xfe\xba\xbe':raise ValueError('Invalid class header')
                    classes[str(int.from_bytes(data[6:8],'big'))+'.'+str(int.from_bytes(data[4:6],'big'))]+=1
            if 'META-INF/neoforge.mods.toml' in entries:raise ValueError('Expected bootstrap-only outer archive')
            manifest=jar_audit.read_limited(z,z.getinfo('META-INF/MANIFEST.MF'),256*1024).decode('utf-8-sig')
            service=jar_audit.read_limited(z,z.getinfo('META-INF/services/net.neoforged.neoforgespi.locating.IModFileCandidateLocator'),256*1024).decode('utf-8-sig')
            nested=jar_audit.read_limited(z,z.getinfo('META-INF/lightload/lightload-game.jar'),8*1024*1024)
            artifact_rights.assert_allowed({'record_id':rid,'sha256':hashlib.sha256(nested).hexdigest()},policy)
            with zipfile.ZipFile(io.BytesIO(nested)) as inner:
                inner_infos=inner.infolist();jar_audit.validate_entries(inner_infos)
                meta=tomllib.loads(jar_audit.read_limited(inner,inner.getinfo('META-INF/neoforge.mods.toml'),256*1024).decode('utf-8-sig'))
                details={'outer_metadata_present':False,'outer_manifest':manifest,'locator_service':service.strip(),
                         'nested_path':'META-INF/lightload/lightload-game.jar','nested_sha256':hashlib.sha256(nested).hexdigest(),
                         'nested_entry_count':len(inner_infos),'nested_license':meta.get('license'),
                         'nested_mods':meta.get('mods',[]),'nested_dependencies':meta.get('dependencies',{}),
                         'outer_classfile_major_minor_counts':dict(sorted(classes.items()))}
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Candidate changed during scan')
    return entries,details


def inspect():
    known=[]
    for name in ('artifact-catalog.jsonl','artifact-acquisition-backlog.jsonl'):
        with (ROOT/'docs/research'/name).open(encoding='utf-8') as f:known.extend(json.loads(x) for x in f if x.strip())
    policy=artifact_rights.load_policy(known);pairs=[]
    for rid,variants in sorted(CASES.items()):
        scanned=[];details=[]
        for version,sha in variants:
            path=ROOT/'.cache/mod-research/artifacts'/(rid.replace(':','-')+'--'+sha+'.jar')
            entries,metadata=(scan_bootstrap(path,rid,sha,policy) if rid=='manifest:001219' else pair.scan(path,rid,sha,policy));scanned.append(entries)
            receipt=json.loads(path.with_suffix('.json').read_text(encoding='utf-8'))
            if receipt.get('record_id')!=rid or receipt.get('sha256')!=sha or '/versions/'+version+'/' not in receipt.get('source_url',''):
                raise ValueError('Receipt identity mismatch')
            details.append({'provider_version_id':version,'sha256':sha,'source_url':receipt['source_url'],'metadata':metadata})
        pairs.append({'record_id':rid,'variants':details,'comparison':pair.compare(*scanned)})
    return {'schema':'eog-additional-provider-variant-pairs/v1','pairs':pairs,
            'scope':'Exact unselected candidate JAR member hashes, declared metadata and classfile headers; LightLoad additionally inspects only its named direct nested payload metadata. No mod code executed.',
            'limitations':['Different bytes do not establish semantic changes, reachability, or runtime behavior.',
                           'Provider labels and metadata do not establish actual selection, compatibility, or distribution rights.',
                           'Class headers do not establish API availability, verification or successful loading.',
                           'LightLoad locator behavior, inner-JAR selection and execution are not established by static contents.'],
            'limits':{'max_files':pair.MAX_FILES,'max_expanded_bytes':pair.MAX_EXPANDED,'max_member_bytes':pair.MAX_MEMBER}}


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');args=p.parse_args()
    try:
        result=inspect()
        if args.write:OUT.write_text(json.dumps(result,sort_keys=True,indent=2,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n');print('Wrote five exact candidate comparisons.')
        elif json.loads(OUT.read_text(encoding='utf-8'))==result:print('Five exact candidate comparisons match.')
        else:raise ValueError('Evidence differs')
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:print('ERROR:',str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
