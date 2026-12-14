"""Probe exact Corpse x Curios candidate queue bytecode without executing mod code."""
from __future__ import annotations
import argparse,hashlib,json,re,shutil,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights,jar_audit
RID='manifest:000364'
SHA='0236bda4df5f57e708431278b355034f8f318492909809bd20945c393f5fc918'
URL='https://api.modrinth.com/maven/maven/modrinth/pJGcKPh1/hTWoiitP/pJGcKPh1-hTWoiitP.jar'
PATH='.cache/mod-research/artifacts/manifest-000364--'+SHA+'.jar'
OUTPUT=ROOT/'docs/research/corpse-curios-delayed-queue-evidence.json'
SOURCE='https://github.com/Leclowndu93150/Corpse-Gravestone-Curios-Compat/commit/df77c8071341d1a2407e03f23ec542febcd779f0'
CLASSES=('com.leclowndu93150.corpsecurioscompat.util.DelayedCurioHandler','com.leclowndu93150.corpsecurioscompat.mixin.CorpseContainerMixin')

def method(text,signature):
 match=re.search(r'(?ms)^  '+re.escape(signature)+r'[^\n]*\n(.*?)(?=^  (?:public|private|protected|static)\b|^}\s*$|\Z)',text)
 if not match:raise ValueError('expected bytecode method missing: '+signature)
 return match.group(1)

def flags(queue,container):
 scheduled=method(queue,'public static void scheduleCurioRestoration(')
 processed=method(queue,'private static void processPendingItems(')
 transferred=method(container,'private void transferItemsToCurios(')
 def ordered(body,items):
  pos=0
  for item in items:
   at=body.find(item,pos)
   if at<0:raise ValueError('expected bytecode sequence missing: '+item)
   pos=at+len(item)
 ordered(scheduled,('Field pendingItems:','java/util/Map.put:','pop','Field scheduledTimes:','java/util/Map.put:'))
 ordered(processed,('Field pendingItems:','java/util/Map.remove:','CuriosApi.getCuriosInventory:','java/util/Optional.ifPresent:','return'))
 ordered(transferred,('java/util/function/Consumer.accept:','java/util/List.set:','DelayedCurioHandler.scheduleCurioRestoration:'))
 return {'pending_map_put_previous_value_discarded':True,'pending_removed_before_optional_handler_callback':True,'transfer_has_consumer_and_list_set_before_scheduling':True}

def inspect(jar=PATH,expected=SHA,javap=None):
 rows=[json.loads(x) for x in (ROOT/'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines() if x]
 policy=artifact_rights.load_policy_with_backlog(rows);artifact_rights.assert_allowed({'record_id':RID,'sha256':expected},policy)
 path=jar_audit.local_path(jar);before=path.stat()
 with path.open('rb') as f:
  if hashlib.file_digest(f,'sha256').hexdigest()!=expected:raise ValueError('candidate SHA-256 mismatch')
  f.seek(0)
  with zipfile.ZipFile(f) as z:
   infos=z.infolist();jar_audit.validate_entries(infos);hashes={}
   for name in CLASSES:
    entry=name.replace('.','/')+'.class'
    if sum(x.filename==entry for x in infos)!=1:raise ValueError('missing or ambiguous class: '+entry)
    data=jar_audit.read_limited(z,z.getinfo(entry),jar_audit.MAX_CLASS);hashes[entry]=hashlib.sha256(data).hexdigest()
 exe=javap or shutil.which('javap')
 if not exe:raise ValueError('javap not found; activate Java 21')
 parts=[]
 for name in CLASSES:
  try:r=subprocess.run([str(exe),'-c','-p','-classpath',str(path),name],capture_output=True,text=True,timeout=30,check=False)
  except subprocess.TimeoutExpired as e:raise ValueError('javap exceeded 30 seconds') from e
  if r.returncode or len(r.stdout)>2*1024*1024:raise ValueError('javap failed or output too large')
  parts.append(r.stdout)
 after=path.stat()
 if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('candidate changed during inspection')
 return {'schema':'eog-corpse-curios-queue-bytecode/v1','record_id':RID,'artifact_sha256':expected,'artifact_source':URL,'class_sha256':hashes,'pinned_source_commit':SOURCE,'flags':flags(*parts),'limitations':['Static bytecode pattern only; no mod or game code was run.','Patterns do not establish reachability, actual multiple scheduling, absent Curios capability, item loss or duplication, complete control flow, event ordering, selected files or runtime.','Pinned creator source is separately observed and not independently proven byte-for-byte equivalent to the candidate binary.','Producer-controlled release notes report fixes; these observations do not imply all fixed cases fail.']}

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');args=p.parse_args(argv)
 try:
  data=inspect()
  if args.write:OUTPUT.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n',encoding='utf-8',newline='\n');print('Wrote exact candidate queue-bytecode evidence.')
  else:
   if not OUTPUT.exists() or json.loads(OUTPUT.read_text(encoding='utf-8'))!=data:raise ValueError('evidence missing or stale')
   print('Exact candidate queue-bytecode evidence reproduced.')
  return 0
 except (ValueError,OSError,KeyError,zipfile.BadZipFile) as e:print('ERROR:',str(e),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
