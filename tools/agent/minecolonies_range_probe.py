"""Compare hash-pinned MineColonies candidate metadata with Maven ranges, without loading mods."""
from __future__ import annotations
import argparse, hashlib, json, os, subprocess, sys, tempfile, tomllib, xml.etree.ElementTree as ET, zipfile
from pathlib import Path
import artifact_rights
import jar_audit

ROOT=Path(__file__).resolve().parents[2]
OUTPUT=ROOT/'docs/research/minecolonies-candidate-range-evidence.json'
MAVEN='.tools/gradle/caches/modules-2/files-2.1/org.apache.maven/maven-artifact/3.8.5/4433f50c07debefaed0553bd0068f4f48d449313/maven-artifact-3.8.5.jar'
LOADER_POM='.tools/gradle/caches/modules-2/files-2.1/net.neoforged.fancymodloader/loader/4.0.45/c65a176a8b16f8f6d24f16dcf42f0a53af682642/loader-4.0.45.pom'
NEO_POM='.tools/gradle/caches/modules-2/files-2.1/net.neoforged/neoforge/21.1.268/2b4200986f5d042eed68a796f78652da289cde82/neoforge-21.1.268.pom'
COMMONS='.tools/research/commons-lang3-3.12.0.jar'
TOOL_HASHES={MAVEN:'91172bc294d6eab02fc9f45f4ea01fd0e418962d128cf489abea7b6957d988ee',
 LOADER_POM:'25bf9d8368bb90e34d7aba0cf45b652ee4ece8a9e5e4723e1a951c59fa8fdf5e',
 NEO_POM:'1d6549cba5815ae58eecf0cfabc75f4381239fd66e5c221cc160aabeab7d0680',
 COMMONS:'d919d904486c037f8d193412da0c92e22a9fa24230b9d67a57855c5c31c7e94e'}
CANDIDATES={
 'old':('manifest:000030','56064c63615e55b33649ce8a1fde5a6092640547c7c771ed08eb036426df428b','minecolonies'),
 'new':('manifest:000030','5039f9576b358585c85e6dec6211c048573344191971dc52067fc9ab495b5a0d','minecolonies'),
 'trade':('manifest:000034','f0c6f7859fa6a069d617944c19cab9d67af78502b3fcca1a79df30b49620d1ef','mctradepost'),
 'voyager':('manifest:000036','6d0cbbdbc53b644480d378744113544a34265a7a8e701ca53ae9eb16accf5235','voyager'),
 'blockui':('manifest:000025','238b2e9fda99620318dfa9197754b3f803fff73f7f711f1065ac900d2e4ee9ef','blockui'),
 'domum':('manifest:000028','e208671d86050bd49e48b9524dfa12f1f642efefc8fa31eff88ef24709d31f83','domum_ornamentum'),
 'multipiston':('manifest:000031','d0eafb395fdf1e6962b5cb127f26488124dc7d5008361b164576423820f3782e','multipiston'),
 'structurize':('manifest:000032','604a4671b401ca40d0ead6547cfbcb58c37efccd1dc88f4d703e064671999e1b','structurize')}
# Check only explicit direct declarations; this is not dependency closure.
CASES=(('old_vs_trade','trade','minecolonies','old'),('new_vs_trade','trade','minecolonies','new'),
 ('old_vs_voyager','voyager','minecolonies','old'),('new_vs_voyager','voyager','minecolonies','new'),
 ('structurize_vs_new','new','structurize','structurize'),('blockui_vs_new','new','blockui','blockui'),
 ('domum_vs_new','new','domum_ornamentum','domum'),('blockui_vs_structurize','structurize','blockui','blockui'),
 ('domum_vs_structurize','structurize','domum_ornamentum','domum'),('blockui_vs_multipiston','multipiston','blockui','blockui'),
 ('structurize_vs_multipiston','multipiston','structurize','structurize'),('structurize_vs_voyager','voyager','structurize','structurize'),
 ('domum_vs_voyager','voyager','domum_ornamentum','domum'))


def checked(root,relative,expected):
    path=(root/relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():raise ValueError('Input outside project or missing')
    with path.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
    if actual!=expected:raise ValueError('Input SHA-256 mismatch: '+str(relative))
    return path


def main_manifest_version(data):
    result={};key=None
    for line in data.decode('utf-8-sig').splitlines():
        if not line:break
        if line.startswith(' '):
            if key is None:raise ValueError('Invalid manifest continuation')
            result[key]+=line[1:]
        else:
            if ': ' not in line:raise ValueError('Invalid manifest line')
            key,value=line.split(': ',1);key=key.casefold()
            if key in result:raise ValueError('Duplicate manifest attribute')
            result[key]=value
    return result.get('implementation-version')


def extract_metadata(jar,modid):
    with zipfile.ZipFile(jar) as archive:
        jar_audit.validate_entries(archive.infolist())
        raw=jar_audit.read_limited(archive,archive.getinfo('META-INF/neoforge.mods.toml'),jar_audit.MAX_METADATA)
        meta=tomllib.loads(raw.decode('utf-8-sig'))
        found=[m for m in meta.get('mods',[]) if m.get('modId')==modid]
        if len(found)!=1:raise ValueError('Mod metadata identity missing or ambiguous')
        declared=found[0].get('version')
        if not isinstance(declared,str) or not declared:raise ValueError('Missing mod version')
        version=declared
        if declared=='${file.jarVersion}':
            version=main_manifest_version(jar_audit.read_limited(archive,archive.getinfo('META-INF/MANIFEST.MF'),jar_audit.MAX_METADATA))
            if not version:raise ValueError('Missing implementation version')
        deps=meta.get('dependencies',{}).get(modid,[])
        if not isinstance(deps,list):raise ValueError('Malformed dependency list')
        return {'declared_version':declared,'comparison_version':version,'dependencies':deps}


def select_dependency(meta,dep_id):
    matches=[d for d in meta['dependencies'] if d.get('modId')==dep_id]
    if len(matches)!=1:raise ValueError('Dependency declaration missing or ambiguous: '+dep_id)
    dep=matches[0]
    if dep.get('type','required')!='required' or not isinstance(dep.get('versionRange'),str):
        raise ValueError('Expected a required versioned declaration: '+dep_id)
    return dep


def pom_has(path,group,artifact,version):
    ns={'m':'http://maven.apache.org/POM/4.0.0'}
    deps=ET.parse(path).findall('.//m:dependency',ns)
    return any(d.findtext('m:groupId',namespaces=ns)==group and d.findtext('m:artifactId',namespaces=ns)==artifact and d.findtext('m:version',namespaces=ns)==version for d in deps)


def inspect(root):
    root=root.resolve(strict=True)
    if not (root==ROOT or (ROOT.is_relative_to(root) and (root/'.git').is_dir())):raise ValueError('Inputs must be within the project or parent worktree checkout')
    tools={p:checked(root,p,h) for p,h in TOOL_HASHES.items()}
    if not pom_has(tools[NEO_POM],'net.neoforged.fancymodloader','loader','4.0.45'):raise ValueError('NeoForge loader POM binding differs')
    if not pom_has(tools[LOADER_POM],'org.apache.maven','maven-artifact','3.8.5') or not pom_has(tools[LOADER_POM],'org.apache.commons','commons-lang3','3.12.0'):raise ValueError('Loader POM dependency binding differs')
    catalog=[json.loads(x) for x in (ROOT/'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines() if x]
    backlog=[json.loads(x) for x in (ROOT/'docs/research/artifact-acquisition-backlog.jsonl').read_text(encoding='utf-8').splitlines() if x]
    policy=artifact_rights.load_policy(catalog+backlog);metadata={};summary={}
    for label,(rid,digest,modid) in CANDIDATES.items():
        artifact_rights.assert_allowed({'record_id':rid,'sha256':digest},policy)
        relative='.cache/mod-research/artifacts/'+rid.replace(':','-')+'--'+digest+'.jar'
        jar=checked(root,relative,digest);before=jar.stat();metadata[label]=extract_metadata(jar,modid);after=jar.stat()
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Candidate changed during inspection')
        summary[label]={'record_id':rid,'sha256':digest,'mod_id':modid,'declared_version':metadata[label]['declared_version'],'comparison_version':metadata[label]['comparison_version']}
    triples=[];details=[]
    for case,src,dep_id,dst in CASES:
        dep=select_dependency(metadata[src],dep_id);ver=metadata[dst]['comparison_version'];rng=dep['versionRange']
        if len(ver)>128 or len(rng)>512:raise ValueError('Version input limit exceeded')
        triples.extend((case,ver,rng));details.append({'case':case,'source':src,'dependency_mod_id':dep_id,'target':dst,'target_version':ver,'declared_range':rng,'declared_side':dep.get('side','BOTH')})
    temp_root=ROOT/'.tmp';temp_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='colony-range-probe-',dir=temp_root) as tmp:
        env=os.environ.copy();env['TEMP']=env['TMP']=tmp
        cp=os.pathsep.join((str(tools[MAVEN]),str(tools[COMMONS])))
        compile=subprocess.run(['javac','-proc:none','-encoding','UTF-8','-cp',cp,'-d',tmp,str(ROOT/'tools/agent/MineColoniesRangeProbe.java')],capture_output=True,text=True,timeout=30,env=env)
        if compile.returncode:raise ValueError('Probe compilation failed')
        run=subprocess.run(['java','-cp',tmp+os.pathsep+cp,'MineColoniesRangeProbe',*triples],capture_output=True,text=True,timeout=30,env=env)
        if run.returncode or len(run.stdout)>8192:raise ValueError('Maven range comparison failed')
        output=run.stdout.splitlines()
        if len(output)!=len(details):raise ValueError('Unexpected comparison count')
        for detail,line in zip(details,output):
            parts=line.split('\t')
            if len(parts)!=2 or parts[0]!=detail['case'] or parts[1] not in ('true','false'):raise ValueError('Unexpected comparison result')
            detail['range_contains_target']=parts[1]=='true'
    return {'schema':'eog-minecolonies-candidate-ranges/v1','candidates':summary,'comparisons':details,
      'tool_inputs':TOOL_HASHES,'probe_java_sha256_lf':hashlib.sha256((ROOT/'tools/agent/MineColoniesRangeProbe.java').read_bytes().replace(b'\r\n',b'\n')).hexdigest(),
      'scope':'Exact unselected candidate metadata and isolated Maven 3.8.5 range checks only. No Minecraft or mod class is loaded or executed.',
      'limitations':['Direct listed comparisons are not complete dependency closure and do not establish actual pack selection, loader overrides, fallback behavior, startup, binary compatibility, save behavior or gameplay.',
       'Domum Ornamentum uses ${file.jarVersion}; the comparison uses its JAR manifest Implementation-Version as described by NeoForge documentation, not a runtime-observed substitution.',
       'Maven ordering for snapshot qualifiers need not correspond to chronological release ordering.','Different unselected candidates declaring the same mod ID must not be treated as simultaneous installed versions.'],
      'references':['https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/','https://maven.neoforged.net/releases/net/neoforged/neoforge/21.1.268/neoforge-21.1.268.pom','https://repo.maven.apache.org/maven2/org/apache/maven/maven-artifact/3.8.5/']}


def main():
    p=argparse.ArgumentParser(description=__doc__);mode=p.add_mutually_exclusive_group(required=True);mode.add_argument('--write',action='store_true');mode.add_argument('--check',action='store_true');p.add_argument('--input-root',type=Path,default=ROOT);args=p.parse_args()
    try:
        result=inspect(args.input_root)
        if args.write:OUTPUT.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n');print('Wrote exact candidate range evidence.')
        elif json.loads(OUTPUT.read_text(encoding='utf-8'))==result:print('Exact MineColonies candidate range evidence matches.')
        else:raise ValueError('Recorded evidence differs')
        return 0
    except (OSError,ValueError,KeyError,TypeError,UnicodeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:print('ERROR:',str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
