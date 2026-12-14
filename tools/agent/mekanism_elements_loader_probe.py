"""Reproduce an exact candidate's loader-range semantics without running mod code.

Uses the pinned real Maven/FML matrix with a synthetic MC-version context. The
JDK module descriptor observation does not establish a live launcher's module.
"""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys, tempfile, tomllib, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights,jar_audit,minecolonies_range_probe as base
RID='manifest:000024'
SHA='61cc939c337672e6e2b903eb99c663e52bec7295d6cd93509ed8ceb13a633b0c'
PATH='.cache/mod-research/artifacts/manifest-000024--'+SHA+'.jar'
SOURCE='https://www.curseforge.com/api/v1/mods/1103224/files/8839186/download'
OUTPUT=ROOT/'docs/research/mekanism-elements-loader-evidence.json'
LOADER='.tools/gradle/caches/modules-2/files-2.1/net.neoforged.fancymodloader/loader/4.0.45/4a0968c2ec6234d58e0a9ed97acafc08cc8f33b5/loader-4.0.45.jar'
LOGAPI='.tools/gradle/caches/modules-2/files-2.1/org.apache.logging.log4j/log4j-api/2.22.1/bea6fede6328fabafd7e68363161a7ea6605abd1/log4j-api-2.22.1.jar'
LOGCORE='.tools/gradle/caches/modules-2/files-2.1/org.apache.logging.log4j/log4j-core/2.22.1/7183a25510a02ad00cc6a95d3b3d2a7d3c5a8dc4/log4j-core-2.22.1.jar'
HASHES={**base.TOOL_HASHES,LOADER:'8390398e67df23e72d85ed809685be2752c8ec545b7cbb6ad4b70fdc81e4dcd4',LOGAPI:'5d7beae7ff15d8516d6517121d7f12a79a6ac180df64b5fcec55d5be21056e53',LOGCORE:'46dccecac556623d8e2ce8648496824a82951d139062a4e61148aff1a25ed18d'}
JAVA=r'''import java.lang.module.ModuleFinder;
import java.nio.file.Path;
import net.neoforged.neoforgespi.language.MavenVersionAdapter;
import net.neoforged.fml.loading.VersionSupportMatrix;
import org.apache.maven.artifact.versioning.DefaultArtifactVersion;
public final class ElementLoaderProbe {
 public static void main(String[] a) {
  var d=ModuleFinder.of(Path.of(a[0])).findAll().iterator().next().descriptor();
  System.out.println("module\t"+d.name()+"\t"+d.rawVersion().orElse("missing"));
  for(int i=1;i<a.length;i++){
   var r=MavenVersionAdapter.createFromVersionSpec(a[i]);
   System.out.println("range\t"+a[i]+"\t"+r.getRecommendedVersion()+"\t"+r.getRestrictions());
   for(String v:new String[]{"1","4.0.45","21.1.240","999"}){
    var version=new DefaultArtifactVersion(v);
    boolean direct=r.containsVersion(version);
    boolean matrix=VersionSupportMatrix.testVersionSupportMatrix(r,"javafml","languageloader",(name,range)->range.containsVersion(version));
    System.out.println("case\t"+a[i]+"\t"+v+"\t"+direct+"\t"+matrix);
   }
  }
 }
}'''

def inspect(root):
 root=root.resolve(strict=True)
 if not (root==ROOT or (ROOT.is_relative_to(root) and (root/'.git').is_dir())):raise ValueError('input root must be this project or parent project')
 artifact_rights.POLICY_PATH=root/'docs/research/artifact-rights-hold.json'
 rows=[]
 for f in ('artifact-catalog.jsonl','artifact-acquisition-backlog.jsonl'):
  rows.extend(json.loads(x) for x in (root/'docs/research'/f).read_text(encoding='utf-8').splitlines() if x)
 policy=artifact_rights.load_policy(rows);artifact_rights.assert_allowed({'record_id':RID,'sha256':SHA},policy)
 jar=base.checked(root,PATH,SHA);before=jar.stat()
 with zipfile.ZipFile(jar) as z:
  jar_audit.validate_entries(z.infolist());raw=jar_audit.read_limited(z,z.getinfo('META-INF/neoforge.mods.toml'),jar_audit.MAX_METADATA);meta=tomllib.loads(raw.decode('utf-8-sig'))
 deps=meta.get('dependencies',{}).get('mekanismelements',[])
 if meta.get('modLoader')!='javafml' or meta.get('loaderVersion')!='21.1.240':raise ValueError('unexpected loader metadata')
 if len([m for m in meta.get('mods',[]) if m.get('modId')=='mekanismelements' and m.get('version')=='3.0.16'])!=1:raise ValueError('unexpected mod identity')
 bare={d['modId']:d['versionRange'] for d in deps if d.get('modId') in ('minecraft','mekanism','mekanismgenerators','jei')}
 expected={'minecraft':'1.21.1','mekanism':'10.7.19.85','mekanismgenerators':'10.7.19.85','jei':'19.39.0.369'}
 if bare!=expected:raise ValueError('unexpected dependency ranges')
 tools={p:base.checked(root,p,h) for p,h in HASHES.items()}
 if not base.pom_has(tools[base.NEO_POM],'net.neoforged.fancymodloader','loader','4.0.45') or not base.pom_has(tools[base.LOADER_POM],'org.apache.maven','maven-artifact','3.8.5') or not base.pom_has(tools[base.LOADER_POM],'org.apache.logging.log4j','log4j-api','2.22.1'):raise ValueError('pinned dependency bindings differ')
 javap=subprocess.run(['javap','-c','-p','-classpath',str(tools[LOADER]),'net.neoforged.fml.loading.BuiltInLanguageLoader','net.neoforged.fml.loading.JarVersionLookupHandler','net.neoforged.fml.loading.LanguageProviderLoader','net.neoforged.fml.javafmlmod.FMLJavaModLanguageProvider'],capture_output=True,text=True,timeout=30)
 anchors=('JarVersionLookupHandler.getVersion','ModuleDescriptor.rawVersion','VersionSupportMatrix.testVersionSupportMatrix','VersionRange.containsVersion','String javafml')
 if javap.returncode or len(javap.stdout)>2*1024*1024 or any(a not in javap.stdout for a in anchors):raise ValueError('pinned FML bytecode anchors differ')
 specs=['21.1.240','[21.1.240,)','[21.1.240]','1.21.1','10.7.19.85','19.39.0.369']
 tmpbase=ROOT/'.tmp';tmpbase.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='elements-loader-probe-',dir=tmpbase) as td:
  tmp=Path(td);pkg=tmp/'net/neoforged/fml/loading';pkg.mkdir(parents=True)
  (pkg/'FMLLoader.java').write_text('package net.neoforged.fml.loading; public final class FMLLoader { public static VersionInfo versionInfo(){return new VersionInfo();} }',encoding='utf-8')
  (pkg/'VersionInfo.java').write_text('package net.neoforged.fml.loading; public final class VersionInfo { public String mcVersion(){return "1.21.1";} }',encoding='utf-8')
  (tmp/'ElementLoaderProbe.java').write_text(JAVA,encoding='utf-8')
  config=tmp/'log4j2.xml';config.write_text('<Configuration status="OFF"><Appenders/><Loggers><Root level="off"/></Loggers></Configuration>',encoding='utf-8')
  cp=os.pathsep.join(str(tools[p]) for p in (LOADER,base.MAVEN,base.COMMONS,LOGAPI,LOGCORE));env=os.environ.copy();env['TMP']=env['TEMP']=str(tmp.resolve())
  compile=subprocess.run(['javac','-proc:none','-encoding','UTF-8','-cp',cp,'-d',str(tmp),str(pkg/'FMLLoader.java'),str(pkg/'VersionInfo.java'),str(tmp/'ElementLoaderProbe.java')],capture_output=True,text=True,timeout=30,env=env)
  if compile.returncode:raise ValueError('probe compilation failed: '+compile.stderr[-500:])
  run=subprocess.run(['java','-Xmx128m','-Dlog4j.configurationFile='+str(config.resolve()),'-cp',str(tmp)+os.pathsep+cp,'ElementLoaderProbe',str(tools[LOADER]),*specs],capture_output=True,text=True,timeout=30,env=env)
  if run.returncode or len(run.stdout)>32768:raise ValueError('probe execution failed or exceeded output budget: '+run.stderr[-500:])
  lines=[x.split('\t') for x in run.stdout.splitlines()]
 if not lines or lines[0]!=['module','fml_loader','4.0.45']:raise ValueError('unexpected JDK module descriptor')
 ranges={};cases=[]
 for x in lines[1:]:
  if len(x)==4 and x[0]=='range' and x[1] in specs and x[1] not in ranges:ranges[x[1]]={'recommended':x[2],'restrictions':x[3]}
  elif len(x)==5 and x[0]=='case' and x[1] in specs and x[2] in ('1','4.0.45','21.1.240','999') and x[3] in ('true','false') and x[4] in ('true','false'):cases.append({'spec':x[1],'version':x[2],'maven_contains':x[3]=='true','fml_matrix_result':x[4]=='true'})
  else:raise ValueError('unexpected probe output')
 if set(ranges)!=set(specs) or len(cases)!=len(specs)*4 or len({(x['spec'],x['version']) for x in cases})!=len(cases):raise ValueError('missing or duplicate probe result')
 for c in cases:
  expected_match=(c['version'] in ('21.1.240','999') if c['spec']=='[21.1.240,)' else c['version']=='21.1.240' if c['spec']=='[21.1.240]' else True)
  if c['maven_contains']!=expected_match or c['fml_matrix_result']!=expected_match:raise ValueError('unexpected version membership')
 if (before.st_size,before.st_mtime_ns)!=(jar.stat().st_size,jar.stat().st_mtime_ns):raise ValueError('candidate changed during inspection')
 return {'schema':'eog-elements-loader-range/v1','record_id':RID,'candidate_sha256':SHA,'candidate_source':SOURCE,'metadata':{'mod_loader':'javafml','loader_version':'21.1.240','bare_dependency_ranges':bare},'jdk_automatic_module':{'name':'fml_loader','raw_version':'4.0.45'},'ranges':ranges,'cases':cases,'fml_loader_sha256':HASHES[LOADER],'maven_artifact_sha256':HASHES[base.MAVEN],'probe_source_sha256_lf':hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest(),'interpretation':'For these bare literals, Maven uses an unbounded restriction with a recommended version; the isolated FML language matrix accepted all four sampled versions. Bracketed controls reject lower versions. A required dependency can still be absent or fail for other reasons.','limits':['Only metadata, tooling code, and FML support matrix were run; no mod or Minecraft code executed.','Synthetic FMLLoader/VersionInfo stubs supply Minecraft 1.21.1 to the real matrix; this is not full loader discovery or a launched game.','The JDK automatic module descriptor is not proof of the descriptor or provider version in the actual launch layer; official 1.21.1 documentation describes javafml version 1.','Static membership and requirement metadata do not establish pack selection, presence, successful mod loading, semantic compatibility or runtime behavior.']}

def main(argv=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input-root',type=Path,default=ROOT);g=p.add_mutually_exclusive_group();g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');a=p.parse_args(argv)
 try:
  result=inspect(a.input_root);text=json.dumps(result,indent=2,sort_keys=True)+'\n'
  if a.write:OUTPUT.write_text(text,encoding='utf-8',newline='\n');print('Wrote Elements loader-range evidence.')
  elif a.check:
   if not OUTPUT.exists() or json.loads(OUTPUT.read_text(encoding='utf-8'))!=result:raise ValueError('evidence missing or stale')
   print('Elements loader-range evidence reproduced.')
  else:print(text)
  return 0
 except (ValueError,OSError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:print('ERROR: '+str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
