"""Inspect pinned FML conflict handling and exact Biomancy/NERB metadata without loading mods."""
from __future__ import annotations
import argparse,hashlib,json,os,re,subprocess,sys,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights,minecolonies_range_probe as base
OUT=ROOT/'docs/research/biomancy-nerb-loader-evidence.json'
LOADER='.tools/gradle/caches/modules-2/files-2.1/net.neoforged.fancymodloader/loader/4.0.45/4a0968c2ec6234d58e0a9ed97acafc08cc8f33b5/loader-4.0.45.jar'
LOADER_SHA='8390398e67df23e72d85ed809685be2752c8ec545b7cbb6ad4b70fdc81e4dcd4'
CANDIDATES={'biomancy':('manifest:000574','22b43944ded8bf13fed902e4a3cca6c2bd50bc3c175648ba2899444a4440e81a'),'nerb':('manifest:001222','a6678f2fb2edbc0bd7434d2dbe69710804ffbad5d6ad38edf1ec8845df0405f1')}

def method(text,name):
 matches=re.findall(r'(?ms)^  (?:public|private|protected) [^\n]*\b'+re.escape(name)+r'\([^\n]*\);\n.*?(?=^  (?:public|private|protected) |\Z)',text)
 if len(matches)!=1:raise ValueError('Missing or ambiguous javap method '+name)
 return matches[0]

def require(text,*anchors):
 if any(x not in text for x in anchors):raise ValueError('Pinned bytecode anchors changed: '+', '.join(x for x in anchors if x not in text))

def inspect(input_root):
 root=input_root.resolve(strict=True)
 if not (root==ROOT or (ROOT.is_relative_to(root) and (root/'.git').is_dir())):raise ValueError('Input root must be project root or containing worktree root')
 artifact_rights.POLICY_PATH=root/'docs/research/artifact-rights-hold.json'
 rows=[]
 for f in ('artifact-catalog.jsonl','artifact-acquisition-backlog.jsonl'):rows.extend(json.loads(x) for x in (root/'docs/research'/f).read_text(encoding='utf-8').splitlines() if x)
 policy=artifact_rights.load_policy(rows);meta={};paths={}
 for modid,(rid,digest) in CANDIDATES.items():
  artifact_rights.assert_allowed({'record_id':rid,'sha256':digest},policy)
  rel='.cache/mod-research/artifacts/'+rid.replace(':','-')+'--'+digest+'.jar';paths[modid]=base.checked(root,rel,digest);meta[modid]=base.extract_metadata(paths[modid],modid)
 deps=[d for d in meta['biomancy']['dependencies'] if d.get('modId')=='nerb']
 if len(deps)!=1:raise ValueError('Expected one nerb declaration')
 dep=deps[0]
 if dep.get('type')!='incompatible' or dep.get('side')!='BOTH' or dep.get('versionRange')!='[0,)':raise ValueError('Unexpected Biomancy dependency metadata')
 if meta['nerb']['comparison_version']!='0.6.2.1+1.21.1':raise ValueError('Unexpected NERB candidate version')
 tools={p:base.checked(root,p,h) for p,h in {**base.TOOL_HASHES,LOADER:LOADER_SHA}.items()}
 if not base.pom_has(tools[base.NEO_POM],'net.neoforged.fancymodloader','loader','4.0.45') or not base.pom_has(tools[base.LOADER_POM],'org.apache.maven','maven-artifact','3.8.5'):raise ValueError('Pinned POM binding changed')
 dis=[]
 for cls in ('net.neoforged.fml.loading.ModSorter','net.neoforged.fml.loading.ModSorter$DependencyResolutionResult'):
  r=subprocess.run(['javap','-c','-p','-classpath',str(tools[LOADER]),cls],capture_output=True,text=True,encoding='utf-8',timeout=30)
  if r.returncode or len(r.stdout)>2*1024*1024:raise ValueError('javap failed or exceeded output limit')
  dis.append(r.stdout)
 sorter,result=dis
 # The source explains the control flow. These scoped anchors ensure the exact
 # pinned binary still has the expected key checks and error construction.
 if sorter.count('  public static net.neoforged.fml.loading.LoadingModList sort(')!=1:raise ValueError('Missing static sort overload')
 sorting=sorter.split('  public static net.neoforged.fml.loading.LoadingModList sort(',1)[1].split('\n  private static <T> java.util.List<T> concat(',1)[0]
 require(sorting,'verifyDependencyVersions','DependencyResolutionResult.incompatibilities','Collection.isEmpty','buildErrorMessages','Method sort:')
 if not (sorting.index('verifyDependencyVersions')<sorting.index('DependencyResolutionResult.incompatibilities')<sorting.index('buildErrorMessages')<sorting.index('Method sort:')):raise ValueError('Unexpected sort branch order')
 require(method(sorter,'lambda$verifyDependencyVersions$22'),'DependencyType.INCOMPATIBLE')
 require(method(sorter,'lambda$verifyDependencyVersions$23'),'Map.containsKey','modVersionNotContained')
 require(method(sorter,'modVersionNotContained'),'VersionSupportMatrix.testVersionSupportMatrix')
 require(method(sorter,'lambda$modVersionNotContained$32'),'Map.containsKey','VersionRange.containsVersion')
 require(method(result,'lambda$buildErrorMessages$2'),'fml.modloadingissue.incompatiblemod','getReason','ModLoadingIssue.error')
 tmpbase=ROOT/'.tmp';tmpbase.mkdir(exist_ok=True)
 with tempfile.TemporaryDirectory(prefix='biomancy-nerb-loader-',dir=tmpbase) as td:
  env=os.environ.copy();env['TEMP']=env['TMP']=td;cp=os.pathsep.join(str(tools[p]) for p in (base.MAVEN,base.COMMONS))
  compiler=subprocess.run(['javac','-proc:none','-encoding','UTF-8','-cp',cp,'-d',td,str(ROOT/'tools/agent/MineColoniesRangeProbe.java')],capture_output=True,text=True,encoding='utf-8',timeout=30,env=env)
  if compiler.returncode:raise ValueError('Maven probe compilation failed: '+compiler.stderr[-500:])
  ver=meta['nerb']['comparison_version'];triples=['actual',ver,dep['versionRange'],'negative_control',ver,'[1,)','positive_control','999',dep['versionRange']]
  r=subprocess.run(['java','-Xmx128m','-cp',td+os.pathsep+cp,'MineColoniesRangeProbe',*triples],capture_output=True,text=True,encoding='utf-8',timeout=30,env=env)
  if r.returncode or len(r.stdout)>1024:raise ValueError('Maven comparison failed')
  actual=r.stdout.replace('\r\n','\n').splitlines()
 if actual!=['actual\ttrue','negative_control\tfalse','positive_control\ttrue']:raise ValueError('Unexpected range comparison: '+repr(actual))
 for modid,(rid,digest) in CANDIDATES.items():base.checked(root,'.cache/mod-research/artifacts/'+rid.replace(':','-')+'--'+digest+'.jar',digest)
 return {'schema':'eog-biomancy-nerb-loader/v1','candidates':{k:{'record_id':v[0],'sha256':v[1],'declared_version':meta[k]['declared_version']} for k,v in CANDIDATES.items()},'biomancy_nerb_declaration':dep,'maven_range_checks':actual,'loader':{'neoforge_pom_version':'21.1.268','fml_version':'4.0.45','sha256':LOADER_SHA,'maven_version':'3.8.5'},'bytecode_anchors':['sort checks incompatibilities before normal sort and calls buildErrorMessages','INCOMPATIBLE type check','candidate-present check and modVersionNotContained','VersionSupportMatrix and Maven containsVersion','incompatible issue error includes reason'],'source_revision':'44982c69cddbb01b27318dfcac0b3c707b3e94a9','probe_sha256_lf':hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n',b'\n')).hexdigest(),'scope':'Exact hashed candidate metadata, Maven checks and static bytecode anchors from the pinned FML loader only. No Minecraft or mod code loaded or executed.','limitations':['Version and ID matching assumes these two candidates are discovered together on an applicable side, and no FML override removes the dependency.','The browsed source commit is not proven to be the exact build source for the pinned loader JAR; anchored bytecode is from the exact pinned JAR.','The bytecode anchors and Maven checks are not a launched-loader integration test, and do not establish mod selection, actual pack startup or gameplay compatibility.']}

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input-root',type=Path,default=ROOT);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');a=p.parse_args()
 try:
  result=inspect(a.input_root)
  if a.write:OUT.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n');print('Wrote Biomancy and NERB loader evidence.')
  elif json.loads(OUT.read_text(encoding='utf-8'))==result:print('Biomancy and NERB loader evidence reproduced.')
  else:raise ValueError('Recorded evidence differs')
  return 0
 except (ValueError,OSError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as e:print('ERROR:',str(e),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
