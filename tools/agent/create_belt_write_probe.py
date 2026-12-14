"""Statically inspect a pinned Create development build; never execute mod code."""
from __future__ import annotations
import argparse,hashlib,json,re,shutil,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import jar_audit
SHA='192c7b0be13f523dcec9a7a2393bbc2614c3c9bd3edb1f7720a97bcd4f0b87a7'
JAR=ROOT/'.cache/mod-research/artifacts'/('manifest-000148--'+SHA+'.jar')
OUTPUT=ROOT/'docs/research/create-belt-write-evidence.json'
CLASS='com/simibubi/create/content/kinetics/belt/transport/BeltInventory.class'
ARTIFACT='https://maven.createmod.net/com/simibubi/create/create-1.21.1/6.0.10-280/create-1.21.1-6.0.10-280.jar'
SOURCE='https://github.com/Creators-of-Create/Create/pull/9954/files'

def method_flags(disassembly):
 pattern=r'(?ms)^  public net\.minecraft\.nbt\.CompoundTag write\(net\.minecraft\.core\.HolderLookup\$Provider\);\s*\n(.*?)(?=^  (?:public|private|protected|static)\b|\Z)'
 match=re.search(pattern,disassembly)
 if not match:raise ValueError('Expected BeltInventory.write method not found')
 body=match.group(1)
 tokens=('Field toInsert:Ljava/util/List;','java/util/List.forEach:(Ljava/util/function/Consumer;)V',
         'Field toInsert:Ljava/util/List;','java/util/List.clear:()V',
         'Field items:Ljava/util/List;','Field toRemove:Ljava/util/List;',
         'java/util/List.removeAll:(Ljava/util/Collection;)Z',
         'Field toRemove:Ljava/util/List;','java/util/List.clear:()V',
         'Field items:Ljava/util/List;','String Items','CompoundTag.put:')
 pos=0
 for token in tokens:
  found=body.find(token,pos)
  if found<0:raise ValueError('Expected pending-list and Items serialization sequence not found')
  pos=found+len(token)
 if not re.search(r'\bif(?:eq|ne)\b',body[:body.find('java/util/List.forEach')]):raise ValueError('Expected conditional checks not found')
 return {'checks_pending_lists':True,'iterates_and_clears_pending_inserts':True,
         'removes_and_clears_pending_removals':True,'serializes_items_after_pending_handling':True}

def inspect(jar=JAR,expected=SHA,javap=None):
 jar=jar_audit.local_path(jar);before=jar.stat()
 with jar.open('rb') as stream:
  digest=hashlib.file_digest(stream,'sha256').hexdigest()
  if digest!=expected:raise ValueError('JAR SHA-256 mismatch')
  stream.seek(0)
  with zipfile.ZipFile(stream) as z:
   jar_audit.validate_entries(z.infolist());data=jar_audit.read_limited(z,z.getinfo(CLASS),jar_audit.MAX_CLASS)
 exe=javap or shutil.which('javap')
 if not exe:raise ValueError('javap not found; activate Java 21 toolchain')
 try:r=subprocess.run([str(exe),'-c','-p','-classpath',str(jar),'com.simibubi.create.content.kinetics.belt.transport.BeltInventory'],capture_output=True,text=True,timeout=30,check=False)
 except subprocess.TimeoutExpired as e:raise ValueError('javap exceeded 30 second limit') from e
 if r.returncode:raise ValueError('javap failed: '+r.stderr[-500:])
 if len(r.stdout)>2*1024*1024:raise ValueError('javap output limit exceeded')
 flags=method_flags(r.stdout);after=jar.stat()
 if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('JAR changed during inspection')
 return {'schema':'eog-create-belt-write-bytecode/v1','record_id':'manifest:000148','version':'6.0.10-280','artifact_url':ARTIFACT,'artifact_sha256':digest,'class_path':CLASS,'class_sha256':hashlib.sha256(data).hexdigest(),'source_reference':SOURCE,'method':'BeltInventory.write','flags':flags,
  'interpretation':'In this exact development candidate, the write method checks the pending lists, iterates and clears pending inserts, removes and clears pending removals, then serializes Items. This differs from the upstream pull request description of writing separate ToInsert and ToRemove tags.',
  'limitations':['Static disassembly only; the mod class was not loaded or executed.','The lambda target, all control-flow scenarios, chunk unload semantics, data integrity and runtime behavior were not tested.','This creator Maven development build is not established as the player-release JAR or selected pack version; differing bytecode does not prove the fix is absent.'],
  'limits':{'javap_timeout_seconds':30,'javap_output_characters':2*1024*1024,'class_bytes':jar_audit.MAX_CLASS}}

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');args=p.parse_args(argv)
 try:
  data=inspect()
  if args.check:
   if not OUTPUT.exists() or json.loads(OUTPUT.read_text(encoding='utf-8'))!=data:raise ValueError('Evidence is missing or stale')
   print('Create belt-write bytecode evidence matches the pinned candidate.')
  else:print(json.dumps(data,sort_keys=True,ensure_ascii=True,indent=2))
  return 0
 except (ValueError,OSError,zipfile.BadZipFile,KeyError) as exc:print('ERROR: '+str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
