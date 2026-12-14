"""Inspect the pinned excluded MTR JAR by ZIP member identity; never extract or execute."""
from __future__ import annotations
import argparse,hashlib,json,sys,tomllib,zipfile,zlib,lzma
from collections import Counter,defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import jar_audit
RID='excluded:000116'
SHA256='ff2b753d03f2bcc000d053a9014e4250c8ba720daa9b69b6899fe7dc26be1efa'
SHA512='95a8bfd933a058b4f290bd51567f8fee3d3b797aadfe2132d1276cecdf5d1987c72d79dba6663e9f3481008ca0e8463777b9e4387f72e36ffee411982a6142ec'
SOURCE='https://api.modrinth.com/maven/maven/modrinth/XKPAmI6u/9SDO8rYc/XKPAmI6u-9SDO8rYc.jar'
JAR=ROOT/'.cache/mod-research/artifacts'/('excluded-000116--'+SHA256+'.jar')
OUTPUT=ROOT/'docs/research/mtr-duplicate-probe-evidence.json'
DUPLICATES=frozenset({'META-INF/kotlin-stdlib-jdk7.shadow.kotlin_module','META-INF/kotlin-stdlib-jdk8.shadow.kotlin_module','META-INF/kotlin-stdlib.shadow.kotlin_module','META-INF/maven/org.jetbrains/annotations/pom.properties','META-INF/maven/org.jetbrains/annotations/pom.xml','org/mtr/libraries/org/jetbrains/annotations/NotNull.class','org/mtr/libraries/org/jetbrains/annotations/Nullable.class'})
MAX_CLASSES=20000
MAX_CLASS_BYTES=256*1024*1024
MAX_EXAMPLES=20
ERRORS=(ValueError,OSError,zipfile.BadZipFile,EOFError,RuntimeError,NotImplementedError,zlib.error,lzma.LZMAError,KeyError,UnicodeError,RecursionError)

def inspect(jar=JAR,expected_sha256=SHA256,expected_sha512=SHA512):
 path=jar_audit.local_path(jar);before=path.stat();h256=hashlib.sha256();h512=hashlib.sha512()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h256.update(block);h512.update(block)
  if h256.hexdigest()!=expected_sha256 or h512.hexdigest()!=expected_sha512:raise ValueError('JAR digest mismatch')
  f.seek(0)
  with zipfile.ZipFile(f) as archive:
   infos=archive.infolist()
   if len(infos)>jar_audit.MAX_ENTRIES:raise ValueError('archive entry limit exceeded')
   grouped=defaultdict(list);expanded=0
   for idx,info in enumerate(infos):
    jar_audit.validate_entries([info]);expanded+=info.file_size
    if expanded>jar_audit.MAX_TOTAL_UNPACKED:raise ValueError('archive expanded-size limit exceeded')
    grouped[info.filename.casefold()].append((idx,info))
   duplicates=[v for v in grouped.values() if len(v)>1]
   if len(duplicates)!=len(DUPLICATES):raise ValueError('unexpected duplicate group count')
   for group in duplicates:
    names=[info.filename for _,info in group]
    if len(names)!=2 or names[0]!=names[1] or names[0] not in DUPLICATES or any(info.is_dir() for _,info in group):
     raise ValueError('unexpected duplicate member')
   names_present={group[0][1].filename for group in duplicates}
   if names_present!=DUPLICATES:raise ValueError('expected duplicate members differ')
   hashes={}
   for group in duplicates:
    for idx,info in group:
     limit=jar_audit.MAX_CLASS if info.filename.endswith('.class') else jar_audit.MAX_METADATA
     hashes[idx]=hashlib.sha256(jar_audit.read_limited(archive,info,limit)).hexdigest()
   metadata_group=grouped.get('meta-inf/neoforge.mods.toml',[])
   if len(metadata_group)!=1 or metadata_group[0][1].filename!='META-INF/neoforge.mods.toml':raise ValueError('unique NeoForge metadata missing')
   metadata=tomllib.loads(jar_audit.read_limited(archive,metadata_group[0][1],jar_audit.MAX_METADATA).decode('utf-8-sig'))
   classes=[(i,x) for i,x in enumerate(infos) if not x.is_dir() and x.filename.endswith('.class')]
   counts,examples,errors=Counter(),defaultdict(list),[];attempted=scanned=skipped=used=0
   for idx,info in classes:
    if attempted>=MAX_CLASSES or info.file_size>jar_audit.MAX_CLASS or used+info.file_size>MAX_CLASS_BYTES:
     skipped+=1;continue
    attempted+=1;used+=info.file_size
    try:
     data=jar_audit.read_limited(archive,info,jar_audit.MAX_CLASS);values=jar_audit.class_utf8(data);scanned+=1
     for cat,prefixes in jar_audit.SIGNALS.items():
      refs=sorted({v[:240] for v in values if any(pre in v for pre in prefixes)})
      if refs:
       counts[cat]+=1
       if len(examples[cat])<MAX_EXAMPLES:examples[cat].append({'member_index':idx,'path':info.filename,'references':refs[:5]})
    except ERRORS as exc:errors.append({'member_index':idx,'path':info.filename,'error':str(exc)})
   groups=[]
   for group in sorted(duplicates,key=lambda g:g[0][1].filename):
    entries=[{'member_index':i,'path':x.filename,'size':x.file_size,'header_offset':x.header_offset,'sha256':hashes[i]} for i,x in group]
    groups.append({'path':entries[0]['path'],'relation':'identical_bytes' if len({x['sha256'] for x in entries})==1 else 'different_bytes','shared_local_header_offset':len({x['header_offset'] for x in entries})==1,'members':entries})
   nested=sorted(x.filename for x in infos if not x.is_dir() and x.filename.lower().endswith('.jar'))
   native=sorted(x.filename for x in infos if not x.is_dir() and jar_audit.is_native_bundle(x.filename))
   bulk=sorted(x.filename for x in infos if not x.is_dir() and jar_audit.is_uninspected_bulk_data(x.filename))
 after=path.stat()
 if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('JAR changed during scan')
 return {'schema':'eog-mtr-exact-duplicate-probe/v1','record_id':RID,'source_url':SOURCE,'sha256':h256.hexdigest(),'sha512':h512.hexdigest(),'entries':len(infos),'expanded_bytes':expanded,'duplicates':groups,'shared_local_header_groups':sum(g['shared_local_header_offset'] for g in groups),'neoforge_metadata':metadata,'class_count':len(classes),'attempted':attempted,'scanned':scanned,'skipped':skipped,'class_bytes':used,'errors':errors,'class_reference_counts':dict(sorted(counts.items())),'class_reference_examples':dict(sorted(examples.items())),'nested_jars_uninspected':nested,'native_bundles_uninspected':native,'bulk_data_uninspected':bulk,'scan_incomplete':bool(duplicates or errors or skipped or nested or native or bulk),'limits':{'classes':MAX_CLASSES,'class_bytes':MAX_CLASS_BYTES,'per_class_bytes':jar_audit.MAX_CLASS,'examples_per_category':MAX_EXAMPLES},'scope':'Excluded and unselected candidate; exclusion unchanged.','limitations':['Only the exact hash-pinned candidate and the seven specifically named duplicate groups are accepted.','Entries are read by ZipInfo identity; general archive rejection of ambiguous paths remains unchanged.',
                 'Some duplicate directory entries share a local header offset; Python reports an overlapping-entry warning. This observation does not establish exploit behavior.','Only bounded outer class constant pools and unique NeoForge metadata are inspected; no code is loaded, decompiled or executed.','Other resources, Mixin configurations and full class behavior are not inspected; duplicate-member selection, classloader behavior, actual mod choice and runtime remain unverified.']}

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');args=p.parse_args(argv)
 try:
  result=inspect()
  if args.check:
   if not OUTPUT.is_file() or json.loads(OUTPUT.read_text(encoding='utf-8'))!=result:raise ValueError('evidence missing or stale')
   print('Minecraft Transit Railway duplicate-member evidence matches the pinned candidate.')
  else:print(json.dumps(result,sort_keys=True,ensure_ascii=True,indent=2,default=str))
  return 0
 except ERRORS+(TypeError,) as exc:print('ERROR: '+str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
