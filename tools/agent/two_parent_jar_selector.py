"""Reproduce a bounded, metadata-only two-parent Jar-in-Jar selection.

Runs the pinned NeoForge selector library, never Minecraft or mod classes.
The callbacks model only two exact parent candidates and their six direct nested
artifacts; full loader discovery, all other mods and runtime remain untested.
"""
from __future__ import annotations
import argparse, copy, hashlib, io, json, os, subprocess, tempfile, tomllib, zipfile
from pathlib import Path
import artifact_rights, jar_audit, minecolonies_range_probe as base

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'tools/agent/TwoParentJarSelectorProbe.java'
OUTPUT=ROOT/'docs/research/two-parent-jarjar-selection-20261214.json'
META='META-INF/jarjar/metadata.json'
TOOL_HASHES={
 '.tools/gradle/caches/modules-2/files-2.1/net.neoforged/JarJarSelector/0.4.1/fb3cc7a58af22ad2880adb98af6d518128c47dae/JarJarSelector-0.4.1.jar':'f34bab02a5e967650dc52b7cb37a200051a7078f7d1868597699d78697da2400',
 '.tools/gradle/caches/modules-2/files-2.1/net.neoforged/JarJarMetadata/0.4.1/f8da03683dc81694556dc3e177c5e3bb77ae6fcb/JarJarMetadata-0.4.1.jar':'05d7b89f09c6de1a9b61d0e786c8fd808aed044babf321653e14abd6740d5546',
 '.tools/gradle/caches/modules-2/files-2.1/com.google.code.gson/gson/2.10.1/b3add478d4382b78ea20b1671390a858002feb6c/gson-2.10.1.jar':'4241c14a7727c34feea6507ec801318a3d4a90f070e4525681079fb94ee4c593',
 '.tools/gradle/caches/modules-2/files-2.1/com.google.guava/guava/32.1.2-jre/5e64ec7e056456bef3a4bc4c6fdaef71e8ab6318/guava-32.1.2-jre.jar':'bc65dea7cfd9e4dacf8419d8af0e741655857d27885bb35d943d7187fc3a8fce',
 '.tools/gradle/caches/modules-2/files-2.1/com.machinezoo.noexception/noexception/1.7.1/b65330c98e38a1f915fa54a6e5eca496505e3f0a/noexception-1.7.1.jar':'3d70aaea3904918587a21bdf99ab6ade9ab1dd0eaf6119344ba513f60f575816',
 '.tools/gradle/caches/modules-2/files-2.1/org.slf4j/slf4j-api/2.0.9/7cf2726fdcfbc8610f9a71fb3ed639871f315340/slf4j-api-2.0.9.jar':'0818930dc8d7debb403204611691da58e49d42c50b6ffcfdce02dadb7c3c2b6c',
 **base.TOOL_HASHES,
}
PARENTS={
 'create':('manifest:000148','192c7b0be13f523dcec9a7a2393bbc2614c3c9bd3edb1f7720a97bcd4f0b87a7',{
  'META-INF/jarjar/Registrate-MC1.21-1.3.0+67.jar':('510f4041c41739f1d8ea8850ab8364d3e3a5fada8529beed5d9f479e2523db52',None),
  'META-INF/jarjar/flywheel-neoforge-1.21.1-1.0.6.jar':('31dda15c205eb596d3b3449ef03f6af7363a6cd35b3da4bfe916b304f9e5337e','flywheel'),
  'META-INF/jarjar/ponder-neoforge-1.0.82+mc1.21.1.jar':('0cf4611ad853042b689ac386184c5bbe02950efcffddb49e5f604e82baddb0dc','ponder')}),
 'productivemetalworks':('manifest:000503','100132424f9659b76fd1326a8f0068a58b91d6d94351d47484b5b9cee394e812',{
  'META-INF/jarjar/productivelib-1.21.1-0.2.0.jar':('6671c8aa783d5fc3056b5a24b041edcf51b9c774b68fd85a790ae3346e4550e7','productivelib'),
  'META-INF/jarjar/flywheel-neoforge-1.21.1-1.0.4-30.jar':('f427a88b8af5afca237b40367ca3ced8707472461497985fa21105f6681a99af','flywheel'),
  'META-INF/jarjar/ponder-neoforge-1.0.81+mc1.21.1.jar':('b94099a82d51fa378f6ce30d788ca3f8cf0699fe16bbb536b516b03025301a42','ponder')})}


def source_sha256_lf(path):
 return hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def read_parent(root,label,policy):
 rid,digest,children=PARENTS[label];artifact_rights.assert_allowed({'record_id':rid,'sha256':digest},policy)
 rel='.cache/mod-research/artifacts/'+rid.replace(':','-')+'--'+digest+'.jar';path=base.checked(root,rel,digest)
 before=path.stat()
 if before.st_size>jar_audit.MAX_ARCHIVE:raise ValueError('Parent archive too large')
 with zipfile.ZipFile(path) as z:
  jar_audit.validate_entries(z.infolist());raw=jar_audit.read_limited(z,z.getinfo(META),1024*1024);meta=json.loads(raw)
  declarations=meta.get('jars');paths=[d['path'] for d in declarations]
  if len(paths)!=len(set(paths)) or set(paths)!=set(children):raise ValueError('Unexpected nested metadata')
  for name,(sha,modid) in children.items():
   raw_child=jar_audit.read_limited(z,z.getinfo(name),16*1024*1024)
   if hashlib.sha256(raw_child).hexdigest()!=sha:raise ValueError('Nested hash mismatch')
   artifact_rights.assert_allowed({'record_id':rid,'sha256':sha},policy)
   with zipfile.ZipFile(io.BytesIO(raw_child)) as c:
    jar_audit.validate_entries(c.infolist())
    if META in c.namelist():raise ValueError('Recursive metadata requires a larger model')
    if modid:
     m=tomllib.loads(jar_audit.read_limited(c,c.getinfo('META-INF/neoforge.mods.toml'),1024*1024).decode('utf-8'))
     if [x['modId'] for x in m.get('mods',[])]!=[modid]:raise ValueError('Unexpected nested mod ID')
    else:
     manifest=jar_audit.read_limited(c,c.getinfo('META-INF/MANIFEST.MF'),1024*1024).decode('utf-8')
     if 'FMLModType: GAMELIBRARY' not in manifest or 'META-INF/neoforge.mods.toml' in c.namelist():raise ValueError('Unexpected library identity')
 after=path.stat()
 if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Parent changed')
 return meta


def run_selector(cp,tmp,metadata,order):
 paths=[]
 for label in ('create','productivemetalworks'):
  p=Path(tmp)/(label+'.json');p.write_text(json.dumps(metadata[label],separators=(',',':')),encoding='utf-8');paths.append(str(p))
 env=os.environ.copy();env['TEMP']=env['TMP']=str(tmp)
 p=subprocess.run(['java','-Xmx128m','-cp',str(tmp)+os.pathsep+cp,'TwoParentJarSelectorProbe',*paths,order],capture_output=True,text=True,timeout=30,env=env)
 if len(p.stdout)>32768 or len(p.stderr)>32768:raise ValueError('Selector output too large')
 return p


def evaluate(root):
 root=root.resolve(strict=True)
 if not (root==ROOT or (ROOT.is_relative_to(root) and (root/'.git').is_dir())):raise ValueError('Input must be project or parent checkout')
 if json.loads((ROOT/'docs/research/artifact-rights-hold.json').read_text(encoding='utf-8'))!=json.loads((root/'docs/research/artifact-rights-hold.json').read_text(encoding='utf-8')):raise ValueError('Rights policies differ')
 rows=[]
 for f in ('artifact-catalog.jsonl','artifact-acquisition-backlog.jsonl'):
  rows.extend(json.loads(x) for x in (root/'docs/research'/f).read_text(encoding='utf-8').splitlines() if x)
 policy=artifact_rights.load_policy(rows)
 tools={k:base.checked(root,k,v) for k,v in TOOL_HASHES.items()}
 if not base.pom_has(tools[base.NEO_POM],'net.neoforged.fancymodloader','loader','4.0.45'):raise ValueError('NeoForge loader binding differs')
 for name in ('JarJarSelector','JarJarMetadata'):
  if not base.pom_has(tools[base.LOADER_POM],'net.neoforged',name,'0.4.1'):raise ValueError('Pinned selector binding differs')
 metadata={label:read_parent(root,label,policy) for label in PARENTS}
 cp=os.pathsep.join(str(p) for key,p in tools.items() if key.endswith('.jar'))
 tmp_root=ROOT/'.tmp';tmp_root.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='two-parent-selector-',dir=tmp_root) as tmp:
  env=os.environ.copy();env['TEMP']=env['TMP']=tmp
  q=subprocess.run(['javac','-proc:none','-encoding','UTF-8','-cp',cp,'-d',tmp,str(SOURCE)],capture_output=True,text=True,timeout=30,env=env)
  if q.returncode:raise ValueError('Probe compilation failed: '+q.stderr[-1500:])
  a=run_selector(cp,tmp,metadata,'forward');b=run_selector(cp,tmp,metadata,'reverse')
  if a.returncode or b.returncode:raise ValueError('Selector probe failed: '+(a.stderr+b.stderr)[-2500:])
  selected=sorted(a.stdout.splitlines())
  if selected!=sorted(b.stdout.splitlines()):raise ValueError('Order-dependent selection')
  expected={'ponder\tcreate|META-INF/jarjar/ponder-neoforge-1.0.82+mc1.21.1.jar','flywheel\tcreate|META-INF/jarjar/flywheel-neoforge-1.21.1-1.0.6.jar','library:registrate\tcreate|META-INF/jarjar/Registrate-MC1.21-1.3.0+67.jar','productivelib\tproductivemetalworks|META-INF/jarjar/productivelib-1.21.1-0.2.0.jar'}
  if set(selected)!=expected:raise ValueError('Unexpected selection: '+repr(selected))
  nomatch=copy.deepcopy(metadata);next(x for x in nomatch['create']['jars'] if x['identifier']['artifact']=='ponder-neoforge')['version']['range']='[9.0,)'
  conflict=copy.deepcopy(metadata);next(x for x in conflict['create']['jars'] if x['identifier']['artifact']=='ponder-neoforge')['version']['range']='[2.0,3.0)';next(x for x in conflict['productivemetalworks']['jars'] if x['identifier']['artifact']=='ponder-neoforge')['version']['range']='[1.0,2.0)'
  c=run_selector(cp,tmp,nomatch,'forward');d=run_selector(cp,tmp,conflict,'forward')
  if c.returncode==0 or 'NO_MATCHING_JAR' not in c.stderr:raise ValueError('No-match control failed: '+c.stderr[-1000:])
  if d.returncode==0 or 'VERSION_RESOLUTION_FAILED' not in d.stderr:raise ValueError('Range-conflict control failed: '+d.stderr[-1000:])
 return {'schema':'eog-two-parent-jarjar-selection/v1','parents':{k:{'record_id':v[0],'sha256':v[1]} for k,v in PARENTS.items()},'metadata':metadata,'selected':selected,'controls':{'reversed_input_same_selection':True,'synthetic_no_matching_jar':'NO_MATCHING_JAR','synthetic_disjoint_ranges':'VERSION_RESOLUTION_FAILED'},'tool_hashes':TOOL_HASHES,'java_probe_sha256_lf':source_sha256_lf(SOURCE),'python_probe_sha256_lf':source_sha256_lf(Path(__file__)),'scope':'Only the pinned NeoForge JarJarSelector 0.4.1 is run, with metadata from two exact unselected parents and synthetic callbacks; six nested archives are hash/rights checked and confirmed to have no further JarJar metadata. Actual pipeline mod-file discovery, top-level mods, additional parents, overrides, classloading, full dependency resolution and Minecraft runtime are not tested. Registrate receives a unique synthetic library identification; its actual module name is not modeled.','references':['https://maven.neoforged.net/releases/net/neoforged/JarJarSelector/0.4.1/JarJarSelector-0.4.1-sources.jar','https://maven.neoforged.net/releases/net/neoforged/fancymodloader/loader/4.0.45/loader-4.0.45-sources.jar','https://docs.neoforged.net/toolchain/docs/dependencies/jarinjar/']}


def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');p.add_argument('--input-root',type=Path,default=ROOT);a=p.parse_args()
 try:
  result=evaluate(a.input_root);text=json.dumps(result,sort_keys=True,ensure_ascii=False,indent=2)+'\n'
  if a.write:OUTPUT.write_text(text,encoding='utf-8',newline='\n');print('Wrote bounded two-parent selector evidence')
  elif OUTPUT.read_text(encoding='utf-8')!=text:raise ValueError('Stored evidence differs')
  else:print('PASS: two-parent selector evidence reproduced')
 except (ValueError,KeyError,TypeError,OSError,zipfile.BadZipFile,subprocess.TimeoutExpired) as e:
  print('Selector probe incomplete:',str(e));return 1
 return 0
if __name__=='__main__':raise SystemExit(main())
