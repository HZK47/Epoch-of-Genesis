"""Compare one exact Ars Elemental dependency range using pinned Maven, not mod code."""
from __future__ import annotations
import argparse,hashlib,json,os,subprocess,sys,tempfile,zipfile
from pathlib import Path
import artifact_rights
import minecolonies_range_probe as helpers

ROOT=Path(__file__).resolve().parents[2]
OUTPUT=ROOT/'docs/research/ars-elemental-range-evidence.json'
ELEMENTAL=('manifest:000067','b1869b3310d35aadd8d388aba5472d517ea453a4c2fedda29310a89e5ed8d6f9','ars_elemental')
STAR=('manifest:000607','9e77726f026bbcaf2899a917140b8b313abe59fda540fdb9785d0c93b67d0ffc','starbunclemania')
NOUVEAU=('manifest:000068','24cb2ec429f830428fb7d133c6240605431d3ea6dfa0a0e5dc513a0f52b22092','ars_nouveau')


def inspect(input_root):
    external=input_root.resolve(strict=True)
    if not (external==ROOT or (ROOT.is_relative_to(external) and (external/'.git').is_dir())):
        raise ValueError('Inputs must be this project or its parent checkout')
    if external!=ROOT:
        a=json.loads((ROOT/'docs/research/artifact-rights-hold.json').read_text(encoding='utf-8'))
        b=json.loads((external/'docs/research/artifact-rights-hold.json').read_text(encoding='utf-8'))
        if a!=b:raise ValueError('Rights policies differ')
    rows=[]
    for name in ('artifact-catalog.jsonl','artifact-acquisition-backlog.jsonl'):
        with (ROOT/'docs/research'/name).open(encoding='utf-8') as f:rows.extend(json.loads(x) for x in f if x.strip())
    policy=artifact_rights.load_policy(rows);metadata={}
    for label,(rid,digest,modid) in (('elemental',ELEMENTAL),('starbuncle',STAR),('nouveau',NOUVEAU)):
        artifact_rights.assert_allowed({'record_id':rid,'sha256':digest},policy)
        relative='.cache/mod-research/artifacts/'+rid.replace(':','-')+'--'+digest+'.jar'
        base=ROOT if (ROOT/relative).is_file() else external
        jar=helpers.checked(base,relative,digest);before=jar.stat();metadata[label]=helpers.extract_metadata(jar,modid);after=jar.stat()
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Candidate changed during read')
    dep=helpers.select_dependency(metadata['elemental'],'ars_nouveau');declared_range=dep['versionRange'];actual=metadata['nouveau']['comparison_version']
    star_dep=helpers.select_dependency(metadata['starbuncle'],'ars_nouveau')
    if len(declared_range)>512 or len(actual)>128:raise ValueError('Range input too large')
    inputs={p:helpers.checked(external,p,h) for p,h in helpers.TOOL_HASHES.items()}
    if not helpers.pom_has(inputs[helpers.NEO_POM],'net.neoforged.fancymodloader','loader','4.0.45'):
        raise ValueError('NeoForge loader POM binding differs')
    if not helpers.pom_has(inputs[helpers.LOADER_POM],'org.apache.maven','maven-artifact','3.8.5'):
        raise ValueError('Pinned Maven POM binding differs')
    if not helpers.pom_has(inputs[helpers.LOADER_POM],'org.apache.commons','commons-lang3','3.12.0'):
        raise ValueError('Pinned commons POM binding differs')
    cases=[('actual_candidate',actual,declared_range,False),('synthetic_unqualified_older','5.0.0',declared_range,True),
           ('synthetic_qualified_older','1.21.1-5.13',declared_range,True),('synthetic_exact_lower','1.21.1-5.14',declared_range,True),
           ('starbuncle_actual_candidate',actual,star_dep['versionRange'],False)]
    temp_root=ROOT/'.tmp';temp_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='ars-elemental-range-',dir=temp_root) as tmp:
        env=os.environ.copy();env['TEMP']=env['TMP']=tmp
        cp=os.pathsep.join((str(inputs[helpers.MAVEN]),str(inputs[helpers.COMMONS])))
        source=ROOT/'tools/agent/MineColoniesRangeProbe.java'
        compile=subprocess.run(['javac','-proc:none','-encoding','UTF-8','-cp',cp,'-d',tmp,str(source)],capture_output=True,text=True,timeout=30,env=env)
        if compile.returncode:raise ValueError('Range probe compilation failed')
        triples=[value for name,ver,rng,_ in cases for value in (name,ver,rng)]
        run=subprocess.run(['java','-Xmx64m','-Djava.io.tmpdir='+tmp,'-cp',tmp+os.pathsep+cp,'MineColoniesRangeProbe',*triples],capture_output=True,text=True,timeout=30,env=env)
        if run.returncode or len(run.stdout)>8192:raise ValueError('Maven range probe failed')
        lines=run.stdout.splitlines()
        if len(lines)!=len(cases):raise ValueError('Unexpected comparison count')
        results=[]
        for (name,version,rng,synthetic),line in zip(cases,lines):
            parts=line.split('\t')
            if len(parts)!=2 or parts[0]!=name or parts[1] not in ('true','false'):raise ValueError('Unexpected comparison result')
            results.append({'case':name,'version':version,'declared_range':rng,'synthetic_control':synthetic,'range_contains_version':parts[1]=='true'})
    return {'schema':'eog-ars-elemental-version-range/v1',
      'elemental':{'record_id':ELEMENTAL[0],'sha256':ELEMENTAL[1],'mod_id':ELEMENTAL[2],'comparison_version':metadata['elemental']['comparison_version'],'declared_dependency':dep},
      'starbuncle':{'record_id':STAR[0],'sha256':STAR[1],'mod_id':STAR[2],'comparison_version':metadata['starbuncle']['comparison_version'],'declared_dependency':star_dep},
      'nouveau':{'record_id':NOUVEAU[0],'sha256':NOUVEAU[1],'mod_id':NOUVEAU[2],'declared_version':metadata['nouveau']['declared_version'],'comparison_version':actual},
      'tool_inputs':helpers.TOOL_HASHES,'probe_java_sha256_lf':hashlib.sha256(source.read_bytes().replace(b'\r\n',b'\n')).hexdigest(),
      'comparisons':results,'scope':'Exact unselected JAR metadata and isolated pinned Maven 3.8.5 range checks only; no game or mod classes loaded.',
      'limitations':['Synthetic versions are controls and do not claim such artifacts exist or are incompatible.',
       'Manifest Implementation-Version models documented ${file.jarVersion} substitution; this is not runtime-observed substitution.',
       'A range match does not establish full loader discovery, API compatibility, selected artifacts or runtime behavior.'],
      'references':['https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/','https://www.curseforge.com/minecraft/mc-mods/ars-elemental']}


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');p.add_argument('--input-root',type=Path,default=ROOT);args=p.parse_args()
    try:
        data=inspect(args.input_root)
        if args.write:OUTPUT.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n',encoding='utf-8',newline='\n');print('Wrote exact Ars Elemental range evidence.')
        elif json.loads(OUTPUT.read_text(encoding='utf-8'))==data:print('Exact Ars Elemental range evidence matches.')
        else:raise ValueError('Recorded evidence differs')
        return 0
    except (OSError,ValueError,KeyError,TypeError,UnicodeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:print('ERROR:',str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
