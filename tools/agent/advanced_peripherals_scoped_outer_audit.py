"""Pinned Advanced Peripherals collision-aware outer static audit; never extracts or executes."""
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import sys
import tomllib
import zipfile

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights, jar_audit
RID='manifest:000060'
SHA='1bf3e11a1aea4cb4ab024d2fd43261d02565c304a705c6a379e7ebfa4c2d277e'
SIZE=1681255
JAR=ROOT/('.cache/mod-research/artifacts/manifest-000060--'+SHA+'.jar')
LANG=('assets/advancedperipherals/lang/en_US.json','assets/advancedperipherals/lang/en_us.json')
URL='https://api.modrinth.com/maven/maven/modrinth/SOw6jD6x/fxjzpAbL/SOw6jD6x-fxjzpAbL.jar'
SCHEMA='eog-ap-case-collision-outer-audit/v1'

def validated_infos(infos):
    if len(infos)>jar_audit.MAX_ENTRIES: raise ValueError('Archive has too many entries')
    seen=set(); grouped=defaultdict(list); total=0
    for info in infos:
        jar_audit.validate_entries([info])
        if info.filename in seen: raise ValueError('Archive has an exact duplicate path')
        seen.add(info.filename); grouped[info.filename.casefold()].append(info)
        total+=info.file_size
        if total>jar_audit.MAX_TOTAL_UNPACKED: raise ValueError('Archive exceeds total expanded-size limit')
    collisions=[g for g in grouped.values() if len(g)>1]
    if len(collisions)!=1 or len(collisions[0])!=2 or {x.filename for x in collisions[0]}!=set(LANG):
        raise ValueError('Unexpected case collision or missing pinned collision pair')
    pair={x.filename:x for x in collisions[0]}
    if any(pair[n].is_dir() for n in LANG): raise ValueError('Pinned collision pair must be files')
    return total,pair

def inspect(path=None):
    policy=artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({'record_id':RID,'sha256':SHA},policy)
    path=jar_audit.local_path(JAR if path is None else path)
    if not path.is_relative_to((ROOT/'.cache/mod-research/artifacts').resolve()) or path!=JAR.resolve():
        raise ValueError('Candidate is not the exact pinned cache path')
    before=path.stat()
    if before.st_size!=SIZE: raise ValueError('Candidate size does not match pinned value')
    # Scan only these immutable, size-bounded bytes, never a second JAR open.
    with path.open('rb') as f: snapshot=f.read(SIZE+1)
    if len(snapshot)!=SIZE or hashlib.sha256(snapshot).hexdigest()!=SHA:
        raise ValueError('Candidate SHA-256 does not match pinned value')
    metadata={}; errors=[]; counts=Counter(); indicators=defaultdict(list)
    attempted=scanned=skipped=class_bytes=mixin_attempted=mixin_bytes=0
    with zipfile.ZipFile(io.BytesIO(snapshot)) as z:
        infos=z.infolist(); total,pair=validated_infos(infos)
        a=jar_audit.read_limited(z,pair[LANG[0]],jar_audit.MAX_METADATA)
        b=jar_audit.read_limited(z,pair[LANG[1]],jar_audit.MAX_METADATA)
        if a!=b: raise ValueError('Pinned collision pair has different content')
        lang_hash=hashlib.sha256(a).hexdigest()
        for info in sorted(infos,key=lambda x:x.filename):
            name=info.filename
            if info.is_dir(): continue
            if name in jar_audit.METADATA:
                try:
                    content=jar_audit.read_limited(z,info,jar_audit.MAX_METADATA)
                    if name.endswith('.toml'): metadata[name]=tomllib.loads(content.decode('utf-8-sig'))
                    elif name.endswith('.json'): metadata[name]=json.loads(content.decode('utf-8-sig'))
                    else: metadata[name]=content.decode('utf-8',errors='replace')
                except (ValueError,UnicodeError,zipfile.BadZipFile,RecursionError) as e:
                    errors.append({'entry':name,'error':str(e)})
            if name.endswith(('.mixins.json','.mixin.json')):
                counts['mixin_config_files']+=1
                if mixin_attempted>=jar_audit.MAX_MIXIN_CONFIGS or mixin_bytes+info.file_size>jar_audit.MAX_MIXIN_BYTES:
                    counts['mixin_configs_skipped_due_to_limits']+=1
                else:
                    mixin_attempted+=1; mixin_bytes+=info.file_size
                    try:
                        data=jar_audit.read_limited(z,info,jar_audit.MAX_METADATA)
                        indicators['mixin_configs'].append({'path':name,'config':json.loads(data.decode('utf-8-sig'))})
                    except (ValueError,UnicodeError,zipfile.BadZipFile,RecursionError) as e:
                        errors.append({'entry':name,'error':str(e)})
            if name.startswith('META-INF/services/'): indicators['services'].append(name)
            if 'accesstransformer' in name.casefold() or name.endswith('.accesswidener'):
                indicators['access_transformers_or_wideners'].append(name)
            if name.endswith('.jar'): indicators['nested_archives_uninspected'].append(name)
            if jar_audit.is_native_bundle(name): indicators['native_bundles_uninspected'].append(name)
            if jar_audit.is_uninspected_bulk_data(name): indicators['bulk_data_uninspected'].append(name)
            if name.startswith('assets/'): counts['asset_files']+=1
            if name.startswith('data/'):
                counts['data_files']+=1; parts=name.split('/')
                if len(parts)>3: counts['data_category:'+parts[2]]+=1
            if name.endswith('.class'):
                counts['class_files']+=1
                if attempted>=jar_audit.HARD_MAX_CLASSES or info.file_size>jar_audit.MAX_CLASS or class_bytes+info.file_size>jar_audit.MAX_CLASS_BYTES:
                    skipped+=1; continue
                attempted+=1; class_bytes+=info.file_size
                try:
                    values=jar_audit.class_utf8(jar_audit.read_limited(z,info,jar_audit.MAX_CLASS)); scanned+=1
                    for category,prefixes in jar_audit.SIGNALS.items():
                        matches=sorted({value[:240] for value in values if any(p in value for p in prefixes)})
                        if matches:
                            counts['bytecode_classes:'+category]+=1
                            if len(indicators['bytecode:'+category])<jar_audit.MAX_EVIDENCE_PER_CATEGORY:
                                indicators['bytecode:'+category].append({'class':name,'references':matches[:5]})
                except (ValueError,OSError,zipfile.BadZipFile) as e:
                    errors.append({'entry':name,'error':str(e)})
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns): raise ValueError('Candidate changed during inspection')
    # A same-size replacement can preserve timestamps; hash the full file again.
    with path.open('rb') as f: final_bytes=f.read(SIZE+1)
    final_stat=path.stat()
    if len(final_bytes)!=SIZE or hashlib.sha256(final_bytes).hexdigest()!=SHA: raise ValueError('Candidate SHA-256 changed after inspection')
    if (after.st_size,after.st_mtime_ns)!=(final_stat.st_size,final_stat.st_mtime_ns): raise ValueError('Candidate changed during final hash')
    # Do not return findings if the rights policy changed during inspection.
    artifact_rights.assert_allowed({'record_id':RID,'sha256':SHA},artifact_rights.load_current_policy())
    return {'schema':SCHEMA,'artifact':{'record_id':RID,'sha256':SHA,'size_bytes':before.st_size,'path':path.relative_to(ROOT).as_posix(),'source_url':URL,'source_url_verified_by_this_audit':False,'inspection_source':'bounded immutable SHA-256 verified in-memory snapshot'},
      'archive':{'entries':len(infos),'declared_uncompressed_bytes':total,'max_entries':jar_audit.MAX_ENTRIES,'max_uncompressed_bytes':jar_audit.MAX_TOTAL_UNPACKED,'max_expansion_ratio':jar_audit.MAX_RATIO,'max_metadata_bytes':jar_audit.MAX_METADATA,'collision_pair':list(LANG),'collision_content_equal':True,'collision_content_sha256':lang_hash},
      'loader_metadata':metadata,'counts':dict(sorted(counts.items())),'indicators':dict(sorted(indicators.items())),'errors':errors,
      'class_scan':{'total':counts['class_files'],'attempted':attempted,'scanned':scanned,'skipped_due_to_limits':skipped,'class_bytes_attempted':class_bytes,'max_classes':jar_audit.HARD_MAX_CLASSES,'max_single_class_bytes':jar_audit.MAX_CLASS,'max_class_bytes':jar_audit.MAX_CLASS_BYTES,'complete_outer_class_constants':attempted==scanned==counts['class_files'] and not skipped},
      'mixin_scan':{'attempted':mixin_attempted,'bytes_attempted':mixin_bytes,'max_configs':jar_audit.MAX_MIXIN_CONFIGS,'max_bytes':jar_audit.MAX_MIXIN_BYTES},
      'limitations':['Scoped static outer archive inspection only; code is not loaded or run.','Case-colliding paths remain ambiguous for extraction; no Windows or runtime safety is established.','Constant-pool signals do not establish reachability or compatibility.','Nested archives, listed native bundles and bulk data are not inspected.','This distinct research schema does not satisfy the strict catalog audit gate.','Hard-coded source URL is a provenance reference and is not independently verified by this audit.']}

def main():
    try:
        print(json.dumps(inspect(),ensure_ascii=True,sort_keys=True,default=str)); return 0
    except (ValueError,OSError,zipfile.BadZipFile,NotImplementedError) as exc:
        print('ERROR: '+str(exc),file=sys.stderr); return 1

if __name__=='__main__': raise SystemExit(main())
