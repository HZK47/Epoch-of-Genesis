"""Statically inspect a pinned AE2 class with javap; never execute mod code."""
from __future__ import annotations
import argparse,hashlib,json,re,shutil,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import jar_audit
SHA='219cbf2b3e677567d843ddeea568eda75db35dea545b04b7b904c8587c264077'
JAR=ROOT/'.cache/mod-research/artifacts/manifest-000131-appliedenergistics2-19.2.20.jar'
OUTPUT=ROOT/'docs/research/ae2-cell-map-evidence.json'
CLASS='appeng/me/cells/BasicCellInventory.class'
SOURCE='https://github.com/AppliedEnergistics/Applied-Energistics-2/blob/ef54477d756dca07800904777b3b4b1f400f4bcb/src/main/java/appeng/me/cells/BasicCellInventory.java'
ARTIFACT='https://github.com/AppliedEnergistics/Applied-Energistics-2/releases/download/neoforge/v19.2.20/appliedenergistics2-19.2.20.jar'

def method_flags(disassembly):
 match=re.search(r'(?ms)^  private void loadCellItems\(\);\s*\n(.*?)(?=^  (?:public|private|protected|static)\b|\Z)',disassembly)
 if not match:raise ValueError('Expected loadCellItems method not found')
 body=match.group(1)
 tokens=('getStoredStacks:()Ljava/util/List;', 'java/util/Iterator.hasNext:()Z', 'java/util/Iterator.next:()Ljava/lang/Object;', 'GenericStack.what:()Lappeng/api/stacks/AEKey;', 'GenericStack.amount:()J', 'Object2LongMap.put:(Ljava/lang/Object;J)J')
 positions=[body.find(t) for t in tokens]
 if any(x<0 for x in positions) or positions!=sorted(positions):raise ValueError('Expected iteration and map-put sequence not found')
 if not re.search(r'\bpop2\b',body[positions[-1]:]) or not re.search(r'\bgoto\s+\d+',body[positions[-1]:]):raise ValueError('Expected discarded return and loop not found')
 return {'stack_list_read':True,'iterator_loop_present':True,'key_then_amount_then_map_put':True,'put_return_discarded':True}

def inspect(jar=JAR,expected=SHA,javap=None):
 jar=jar_audit.local_path(jar);before=jar.stat()
 with jar.open('rb') as stream:
  digest=hashlib.file_digest(stream,'sha256').hexdigest()
  if digest!=expected:raise ValueError('JAR SHA-256 mismatch')
  stream.seek(0)
  with zipfile.ZipFile(stream) as z:
   jar_audit.validate_entries(z.infolist());data=jar_audit.read_limited(z,z.getinfo(CLASS),jar_audit.MAX_CLASS)
 exe=javap or shutil.which('javap')
 if not exe:raise ValueError('javap not found; activate the Java 21 toolchain')
 try:result=subprocess.run([str(exe),'-c','-p','-classpath',str(jar),'appeng.me.cells.BasicCellInventory'],capture_output=True,text=True,timeout=30,check=False)
 except subprocess.TimeoutExpired as exc:raise ValueError('javap exceeded 30 second limit') from exc
 if result.returncode:raise ValueError('javap failed: '+result.stderr[-500:])
 if len(result.stdout)>2*1024*1024:raise ValueError('javap output limit exceeded')
 flags=method_flags(result.stdout);after=jar.stat()
 if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('JAR changed during inspection')
 return {'schema':'eog-ae2-cell-map-bytecode/v1','record_id':'manifest:000131','version':'19.2.20','artifact_url':ARTIFACT,'artifact_sha256':digest,'class_path':CLASS,'class_sha256':hashlib.sha256(data).hexdigest(),'source_reference':SOURCE,'method':'loadCellItems','flags':flags,'interpretation':'The disassembled method reads stored stacks, derives each key and amount, and calls a map put while discarding its previous value. If decoded keys compare equal, standard map replacement semantics can overwrite an earlier mapped amount.','limitations':['Static disassembly only; the mod class was not loaded or executed.','The probe does not establish how item components are decoded, whether two keys become equal, when persistence occurs, or behavior of the selected runtime.','The source reference is release-commit evidence; byte identity is established only for the inspected JAR and class hashes.'],'limits':{'javap_timeout_seconds':30,'javap_output_characters':2*1024*1024,'class_bytes':jar_audit.MAX_CLASS}}

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--check',action='store_true');args=p.parse_args(argv)
 try:
  data=inspect()
  if args.check:
   if not OUTPUT.exists() or json.loads(OUTPUT.read_text(encoding='utf-8'))!=data:raise ValueError('Evidence is missing or stale')
   print('AE2 cell-map bytecode evidence matches pinned candidate.')
  else:print(json.dumps(data,sort_keys=True,ensure_ascii=True,indent=2))
  return 0
 except (ValueError,OSError,zipfile.BadZipFile,KeyError) as exc:print('ERROR: '+str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
