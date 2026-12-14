"""Bounded static loader-identity and Maven range screen; never load mod code."""
from __future__ import annotations
import argparse, hashlib, json, os, re, subprocess, sys, tempfile, tomllib, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights, jar_audit, minecolonies_range_probe as base
OUTPUT=ROOT/'docs/research/scalacat-quarry-loader-evidence.json'
PROVIDER=('manifest:001344','48cc7a8b4448d539aa7f4b56ae899b1484ec40ed8481af56818416726ee01193')
CONSUMER=('manifest:000985','1946aee8ae213106c3cd4e537c6f1e40259f295f6aa49d5bdaacb7c436c2cbea')
CLASS='com.kotori316.scala_lib.ScalaLanguageProvider'
CLASS_SHA='4956f75cfb7e185777fb9f81c2c69891369ed110594974b185b0016889f0f776'
TOML_SHA='512f59170b6cb28f2419e759bcb53e80cc6e00e4014108bbc9cab0d75a15f344'
LOADER_RANGE='[3.3.1, ),[1,)'
FML='.tools/gradle/caches/modules-2/files-2.1/net.neoforged.fancymodloader/loader/4.0.45/4a0968c2ec6234d58e0a9ed97acafc08cc8f33b5/loader-4.0.45.jar'
FML_SHA='8390398e67df23e72d85ed809685be2752c8ec545b7cbb6ad4b70fdc81e4dcd4'
FML_SOURCE='.cache/mod-research/references/loader-4.0.45-sources--232db58b2b6ac1bf3834e659fb156e8943b42cc2bc18ff8201ffb404d559c952.jar'
FML_SOURCE_SHA='232db58b2b6ac1bf3834e659fb156e8943b42cc2bc18ff8201ffb404d559c952'


def checked_candidate(root, row, policy):
    rid, sha=row; artifact_rights.assert_allowed({'record_id':rid,'sha256':sha},policy)
    path=(root/'.cache/mod-research/artifacts'/(rid.replace(':','-')+'--'+sha+'.jar')).resolve(strict=True)
    if not path.is_relative_to(root) or path.stat().st_size>32*1024*1024: raise ValueError('Candidate outside root or too large')
    with path.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=sha: raise ValueError('Candidate SHA-256 mismatch: '+rid)
    return path


def require_sequence(text, values):
    offset=0
    for value in values:
        pos=text.find(value,offset)
        if pos<0: raise ValueError('Unexpected provider bytecode; missing '+value)
        offset=pos+len(value)


def inspect(input_root):
    root=input_root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root/'.git').is_dir(): raise ValueError('Input must be containing project')
    artifact_rights.POLICY_PATH=root/'docs/research/artifact-rights-hold.json'; artifact_rights.CATALOG_PATH=root/'docs/research/artifact-catalog.jsonl'; artifact_rights.BACKLOG_PATH=root/'docs/research/artifact-acquisition-backlog.jsonl'
    policy=artifact_rights.load_current_policy()
    provider=checked_candidate(root,PROVIDER,policy); consumer=checked_candidate(root,CONSUMER,policy)
    with zipfile.ZipFile(provider) as z:
        jar_audit.validate_entries(z.infolist())
        manifest=jar_audit.read_limited(z,z.getinfo('META-INF/MANIFEST.MF'),1024*1024)
        if base.main_manifest_version(manifest)!='3.7.1-build-11': raise ValueError('Provider main manifest version changed')
        svc=jar_audit.read_limited(z,z.getinfo('META-INF/services/net.neoforged.neoforgespi.language.IModLanguageLoader'),4096).decode('utf-8').strip()
        klass=jar_audit.read_limited(z,z.getinfo(CLASS.replace('.','/')+'.class'),100000)
        if svc!=CLASS or hashlib.sha256(klass).hexdigest()!=CLASS_SHA: raise ValueError('Unexpected provider service/class')
    with zipfile.ZipFile(consumer) as z:
        jar_audit.validate_entries(z.infolist())
        raw=jar_audit.read_limited(z,z.getinfo('META-INF/neoforge.mods.toml'),131072)
        if hashlib.sha256(raw).hexdigest()!=TOML_SHA: raise ValueError('Unexpected consumer metadata hash')
        mod=tomllib.loads(raw.decode('utf-8'))
        if mod.get('modLoader')!='kotori_scala' or mod.get('loaderVersion')!=LOADER_RANGE or not any(x.get('modId')=='quarryplus' and x.get('version')=='21.1.171' for x in mod.get('mods',[])): raise ValueError('Unexpected consumer loader metadata')
    result=subprocess.run(['javap','-c','-p','-classpath',str(provider),CLASS],capture_output=True,text=True,encoding='utf-8',timeout=30,check=True)
    if len(result.stdout)>2*1024*1024: raise ValueError('javap output too large')
    name=re.search(r'(?ms)^  public java.lang.String name\(\);(.*?)(?=^  public |^})',result.stdout); version=re.search(r'(?ms)^  public java.lang.String version\(\);(.*?)(?=^  public |^})',result.stdout)
    if not name or not version: raise ValueError('Missing provider methods')
    require_sequence(name.group(1),('String kotori_scala','areturn')); require_sequence(version.group(1),('Object.getClass','Class.getPackage','Package.getImplementationVersion','areturn'))
    fml=base.checked(root,FML,FML_SHA); source_jar=base.checked(root,FML_SOURCE,FML_SOURCE_SHA)
    with zipfile.ZipFile(source_jar) as z:
        jar_audit.validate_entries(z.infolist())
        loader_src=jar_audit.read_limited(z,z.getinfo('net/neoforged/fml/loading/LanguageProviderLoader.java'),262144).decode('utf-8')
        info_src=jar_audit.read_limited(z,z.getinfo('net/neoforged/fml/loading/moddiscovery/ModFileInfo.java'),262144).decode('utf-8')
        for token in ('ServiceLoaderUtil.loadServices', 'lp.version()', 'version == null || version.isBlank()', 'new DefaultArtifactVersion(version)', 'VersionSupportMatrix.testVersionSupportMatrix', 'range.containsVersion(mlw.version())'):
            if token not in loader_src: raise ValueError('Loader source anchor missing: '+token)
        for token in ('getConfigElement(\"loaderVersion\")','MavenVersionAdapter::createFromVersionSpec'):
            if token not in info_src: raise ValueError('Mod-file source anchor missing: '+token)
    fml_javap=subprocess.run(['javap','-c','-p','-classpath',str(fml),'net.neoforged.fml.loading.LanguageProviderLoader'],capture_output=True,text=True,encoding='utf-8',timeout=30,check=True)
    if len(fml_javap.stdout)>2*1024*1024: raise ValueError('FML javap output too large')
    for token in ('ServiceLoaderUtil.loadServices','IModLanguageLoader.version','String.isBlank','DefaultArtifactVersion','VersionSupportMatrix.testVersionSupportMatrix'):
        if token not in fml_javap.stdout: raise ValueError('Loader binary anchor missing: '+token)
    tools={p:base.checked(root,p,h) for p,h in base.TOOL_HASHES.items()}; cp=os.pathsep.join(str(tools[p]) for p in (base.MAVEN,base.COMMONS)); tmp=ROOT/'.tmp'; tmp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='scala-loader-range-',dir=tmp) as out:
        source=ROOT/'tools/agent/MineColoniesRangeProbe.java'
        javac=subprocess.run(['javac','-proc:none','-encoding','UTF-8','-cp',cp,'-d',out,str(source)],capture_output=True,text=True,timeout=30,check=True)
        run=subprocess.run(['java','-Xmx128m','-cp',out+os.pathsep+cp,'MineColoniesRangeProbe','low','0.9',LOADER_RANGE,'edge','1.0',LOADER_RANGE,'candidate','3.7.1-build-11',LOADER_RANGE],capture_output=True,text=True,timeout=30,check=True)
        parsed=dict(line.split('\t',1) for line in run.stdout.strip().splitlines())
        if parsed!={'low':'false','edge':'true','candidate':'true'}: raise ValueError('Unexpected Maven comparison')
    checked_candidate(root,PROVIDER,policy); checked_candidate(root,CONSUMER,policy)
    return {'schema':'eog-scalacat-quarry-loader/v1','provider':{'record_id':PROVIDER[0],'sha256':PROVIDER[1],'manifest_version':'3.7.1-build-11','class_sha256':CLASS_SHA,'service':CLASS,'name_constant':'kotori_scala','version_method':'Package.getImplementationVersion'},'consumer':{'record_id':CONSUMER[0],'sha256':CONSUMER[1],'toml_sha256':TOML_SHA,'mod_id':'quarryplus','version':'21.1.171','loader':'kotori_scala','loader_range':LOADER_RANGE},'maven_3_8_5_membership':{'0.9':False,'1.0':True,'3.7.1-build-11':True},'fml_loader':{'version':'4.0.45','binary_sha256':FML_SHA,'source_sha256':FML_SOURCE_SHA,'rejects_null_or_blank_provider_version':True,'applies_support_matrix_before_range_test':True},'limits':['Exact unselected candidates and static metadata only; no game or mod code was executed.','Manifest version may differ from the Package implementation version actually exposed by the runtime loader.','Maven literal range membership is not proof of loader discovery, acceptance, dependency closure or runtime compatibility.']}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input-root',type=Path,required=True);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');a=p.parse_args()
    try:
        result=inspect(a.input_root)
        if a.write: OUTPUT.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n',encoding='utf-8',newline='\n')
        elif json.loads(OUTPUT.read_text(encoding='utf-8'))!=result: raise ValueError('Saved evidence differs')
        print('PASS: Scala provider and QuarryPlus static loader evidence');return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.SubprocessError) as exc:
        print('FAIL:',str(exc),file=sys.stderr);return 1
if __name__=='__main__': raise SystemExit(main())
