"""Static source and bytecode review of KFF 5.13.0 wrapper discovery; no mod execution."""
from __future__ import annotations
import argparse, hashlib, io, json, re, subprocess, sys, tomllib, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights, jar_audit, kff_combined_probe as kff
LOADER = '.tools/gradle/caches/modules-2/files-2.1/net.neoforged.fancymodloader/loader/4.0.45/4a0968c2ec6234d58e0a9ed97acafc08cc8f33b5/loader-4.0.45.jar'
LOADER_SHA = '8390398e67df23e72d85ed809685be2752c8ec545b7cbb6ad4b70fdc81e4dcd4'
SOURCE_SHA = '232db58b2b6ac1bf3834e659fb156e8943b42cc2bc18ff8201ffb404d559c952'
SOURCE_URL = 'https://maven.neoforged.net/releases/net/neoforged/fancymodloader/loader/4.0.45/loader-4.0.45-sources.jar'
OUT = ROOT / 'docs/research/kff-loader-discovery-evidence.json'
NAMES = {'reader':'net/neoforged/fml/loading/moddiscovery/readers/JarModsDotTomlModFileReader', 'unique':'net/neoforged/fml/loading/UniqueModListBuilder', 'discover':'net/neoforged/fml/loading/moddiscovery/ModDiscoverer', 'locator':'net/neoforged/fml/loading/moddiscovery/locators/JarInJarDependencyLocator', 'modfile':'net/neoforged/fml/loading/moddiscovery/ModFile'}
LANG = 'META-INF/jarjar/thedarkcolour.kfflang-5.13.0.jar'
MOD = 'META-INF/jarjar/thedarkcolour.kffmod-5.13.0.jar'
def digest(path, expected, cap):
    if not path.is_file() or path.stat().st_size > cap: raise ValueError('Missing or oversized input: '+str(path))
    with path.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
    if actual != expected: raise ValueError('Input hash mismatch: '+str(path))
    return actual

def require_all(value, *anchors):
    missing=[a for a in anchors if a not in value]
    if missing: raise ValueError('Missing control-flow anchors: '+', '.join(missing))

def inspect(root, source):
    root=root.resolve(strict=True); source=source.resolve(strict=True)
    if not (ROOT.is_relative_to(root) and (root/'.git').is_dir()) or not source.is_relative_to(root): raise ValueError('Inputs must remain in the containing project')
    artifact_rights.POLICY_PATH=root/'docs/research/artifact-rights-hold.json'; artifact_rights.CATALOG_PATH=root/'docs/research/artifact-catalog.jsonl'; artifact_rights.BACKLOG_PATH=root/'docs/research/artifact-acquisition-backlog.jsonl'
    policy=artifact_rights.load_current_policy(); artifact_rights.assert_allowed({'record_id':kff.RECORD_ID,'sha256':kff.OUTER_SHA},policy)
    outer=root/kff.JAR; loader=root/LOADER
    digest(outer,kff.OUTER_SHA,128*1024*1024); digest(loader,LOADER_SHA,4*1024*1024); digest(source,SOURCE_SHA,4*1024*1024)
    with zipfile.ZipFile(outer) as z:
        jar_audit.validate_entries(z.infolist())
        manifest=jar_audit.read_limited(z,z.getinfo('META-INF/MANIFEST.MF'),131072).decode('utf-8')
        if len(re.findall(r'^FMLModType:\s*LIBRARY\s*$',manifest,re.I|re.M))!=1 or 'META-INF/neoforge.mods.toml' in z.namelist(): raise ValueError('Unexpected outer manifest')
        meta=json.loads(jar_audit.read_limited(z,z.getinfo('META-INF/jarjar/metadata.json'),131072)); paths=[x['path'] for x in meta['jars']]
        if len(paths)!=11 or len(set(paths))!=11 or any(n not in paths for n in (LANG,MOD)): raise ValueError('Unexpected direct nested declarations')
        payloads={}
        for n in (LANG,MOD):
            raw=jar_audit.read_limited(z,z.getinfo(n),kff.MAX_NESTED); actual=hashlib.sha256(raw).hexdigest()
            if actual != kff.COMPONENTS[n]: raise ValueError('Nested hash mismatch')
            artifact_rights.assert_allowed({'record_id':kff.RECORD_ID,'sha256':actual},policy)
            with zipfile.ZipFile(io.BytesIO(raw)) as child:
                jar_audit.validate_entries(child.infolist())
                if n==LANG:
                    m=jar_audit.read_limited(child,child.getinfo('META-INF/MANIFEST.MF'),131072).decode(); require_all(m,'FMLModType: LIBRARY')
                    provider=jar_audit.read_limited(child,child.getinfo('META-INF/services/net.neoforged.neoforgespi.language.IModLanguageLoader'),131072).decode().strip()
                    if provider!='thedarkcolour.kotlinforforge.neoforge.KotlinLanguageLoader': raise ValueError('Unexpected language provider')
                    payloads['language_provider']={'sha256':actual,'fml_type':'LIBRARY','service':provider}
                else:
                    m=tomllib.loads(jar_audit.read_limited(child,child.getinfo('META-INF/neoforge.mods.toml'),131072).decode())
                    if m.get('modLoader')!='kotlinforforge' or m.get('loaderVersion')!='[5,)' or not any(x.get('modId')=='kotlinforforge' and x.get('version')=='5.13.0' for x in m.get('mods',[])): raise ValueError('Unexpected nested mod metadata')
                    payloads['mod']={'sha256':actual,'mod_id':'kotlinforforge','version':'5.13.0','mod_loader':'kotlinforforge','loader_range':'[5,)'}
    with zipfile.ZipFile(source) as z:
        jar_audit.validate_entries(z.infolist()); src={k:jar_audit.read_limited(z,z.getinfo(v+'.java'),262144).decode('utf-8') for k,v in NAMES.items()}
    require_all(src['reader'],'contents.findFile(MODS_TOML).isPresent()','else if (type != null)','JarModsDotTomlModFileReader::manifestParser','IModFile.Type.valueOf(typeString)')
    require_all(src['unique'],'loadedList.addAll(uniqueModList)','loadedList.addAll(uniqueLibListWithVersion)','new UniqueModListData(loadedList, uniqueModFilesByFirstId)')
    require_all(src['discover'],'loadedFiles = uniqueModsData.modFiles()','locator.scanMods(List.copyOf(loadedFiles), pipeline)')
    require_all(src['locator'],'JarSelector.detectAndSelect(', 'loadedMods,', 'this::loadResourceFromModFile', 'pipeline.addModFile(modFile)')
    require_all(src['modfile'],'FMLModType')
    anchors={'reader':('META-INF/neoforge.mods.toml','Type.valueOf','META-INF/MANIFEST.MF'), 'unique':('UniqueModListData','List.addAll'), 'discover':('UniqueModListBuilder.buildUniqueList','List.copyOf','IDependencyLocator.scanMods'), 'locator':('JarSelector.detectAndSelect','IDiscoveryPipeline.addModFile','IDiscoveryPipeline.readModFile'), 'modfile':('String FMLModType',)}
    for name,cls in NAMES.items():
        r=subprocess.run(['javap','-c','-p','-classpath',str(loader),cls.replace('/','.')],capture_output=True,text=True,encoding='utf-8',timeout=20)
        if r.returncode or len(r.stdout)>2*1024*1024: raise ValueError('javap failed or output limit exceeded: '+name)
        require_all(r.stdout,*anchors[name])
    digest(outer,kff.OUTER_SHA,128*1024*1024); digest(loader,LOADER_SHA,4*1024*1024); digest(source,SOURCE_SHA,4*1024*1024)
    return {'schema':'eog-kff-loader-discovery/v1','candidate_sha256':kff.OUTER_SHA,'outer_type':'LIBRARY','outer_neoforge_metadata':False,'declared_direct_nested':11,'nested':payloads,'loader_binary_sha256':LOADER_SHA,'official_loader_source_sha256':SOURCE_SHA,'official_loader_source_url':SOURCE_URL,'source_checksum_url':SOURCE_URL+'.sha256','checked_paths':['manifest reader','unique file list','dependency locator forwarding','jar-in-jar selector'],'scope':['Exact unselected KFF 5.13.0 candidate and FML 4.0.45 only.','Static source and pinned binary review; no loader or mod code was executed.','Conditional on candidate discovery, uniqueness, dependencies, services and actual jar selection; not proof of loader acceptance or runtime compatibility.']}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--input-root',type=Path,required=True); p.add_argument('--source-jar',type=Path,required=True); g=p.add_mutually_exclusive_group(required=True); g.add_argument('--write',action='store_true'); g.add_argument('--check',action='store_true'); a=p.parse_args()
    try:
        r=inspect(a.input_root,a.source_jar)
        if a.write: OUT.write_text(json.dumps(r,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
        elif json.loads(OUT.read_text(encoding='utf-8')) != r: raise ValueError('Evidence differs')
        print('PASS: exact wrapper and pinned loader static discovery evidence'); return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as e:
        print('FAIL:',str(e),file=sys.stderr); return 1
if __name__=='__main__': raise SystemExit(main())
