"""Reproduce a pinned World Host Mixin JSON parser observation without running mod code."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
import artifact_rights
import jar_audit

ROOT = Path(__file__).resolve().parents[2]
RESULT = ROOT / 'docs/research/world-host-mixin-probe.json'
JAR = '.cache/mod-research/artifacts/excluded-000149--1e7b57741712f80561b40fe93a99c11564147d4ed093cada0d37eb884b32b98a.jar'
MIXIN = '.tools/gradle/caches/modules-2/files-2.1/net.fabricmc/sponge-mixin/0.16.4+mixin.0.8.7/26d01f0567ab46e9ca0d2ed89d0ecc11aadbd433/sponge-mixin-0.16.4+mixin.0.8.7.jar'
POM = '.tools/gradle/caches/modules-2/files-2.1/net.neoforged/neoforge/21.1.268/2b4200986f5d042eed68a796f78652da289cde82/neoforge-21.1.268.pom'
SOURCE = 'tools/agent/WorldHostMixinProbe.java'
SHA = {
    JAR:'1e7b57741712f80561b40fe93a99c11564147d4ed093cada0d37eb884b32b98a',
    MIXIN:'921a2ca066d82d15d2939efd5eb22754e308db74b1e4277130a76625c3638dfd',
    POM:'1d6549cba5815ae58eecf0cfabc75f4381239fd66e5c221cc160aabeab7d0680',
    SOURCE:'b1cd424f6dbd6aeb4f56c6848ad5852ba0019c6fd56e62990447271865f5eaad',
}
EXPECTED = 'client_entries=19\nclient_null_entries=1\nlast_entry_null=true\n'


def checked(name):
    path=(ROOT/name).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file():
        raise ValueError('Missing project-local input: '+name)
    if name == SOURCE:
        digest=hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    else:
        with path.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
    if digest != SHA[name]:raise ValueError('Input digest differs: '+name)
    return path


def run():
    catalog=[json.loads(x) for x in (ROOT/'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines() if x]
    backlog=[json.loads(x) for x in (ROOT/'docs/research/artifact-acquisition-backlog.jsonl').read_text(encoding='utf-8').splitlines() if x]
    identity={'record_id':'excluded:000149','sha256':SHA[JAR]}
    policy=artifact_rights.load_policy(catalog+backlog+[identity])
    artifact_rights.assert_allowed(identity,policy)
    jar=checked(JAR);mixin=checked(MIXIN);pom=checked(POM);source=checked(SOURCE)
    ns={'m':'http://maven.apache.org/POM/4.0.0'}
    deps=ET.parse(pom).findall('.//m:dependency',ns)
    if not any(d.findtext('m:groupId',namespaces=ns)=='net.fabricmc'
               and d.findtext('m:artifactId',namespaces=ns)=='sponge-mixin'
               and d.findtext('m:version',namespaces=ns)=='0.16.4+mixin.0.8.7' for d in deps):
        raise ValueError('Pinned NeoForge POM does not select the expected Mixin library')
    with zipfile.ZipFile(jar) as z:
        infos=z.infolist();jar_audit.validate_entries(infos)
        match=[i for i in infos if i.filename=='world-host.mixins.json']
        if len(match)!=1 or match[0].file_size>262144:raise ValueError('Mixin configuration is absent, ambiguous or too large')
    disasm=subprocess.run(['javap','-c','-p','-classpath',str(mixin),'org.spongepowered.asm.mixin.transformer.MixinConfig'],
                          capture_output=True,text=True,encoding='utf-8',timeout=30)
    if disasm.returncode:raise ValueError('Mixin bytecode inspection failed')
    code=disasm.stdout
    section=code.split('private void prepareMixins(java.lang.String',1)[-1].split('\n  private ',1)[0]
    if ('org/spongepowered/include/com/google/gson/Gson.fromJson:(Ljava/io/Reader;Ljava/lang/Class;)' not in code
        or '120: ifnull        72' not in section or 'java/util/Iterator.next' not in section):
        raise ValueError('Expected shaded Gson parse and null-skip bytecode anchors missing')
    temp=Path(tempfile.mkdtemp(prefix='world-host-mixin-',dir=ROOT/'.tmp'))
    compile_run=subprocess.run(['javac','-proc:none','-cp',str(mixin),'-d',str(temp),str(source)],
                               capture_output=True,text=True,encoding='utf-8',timeout=30)
    if compile_run.returncode:raise ValueError('Probe compilation failed: '+compile_run.stderr[-800:])
    probe=subprocess.run(['java','-cp',str(temp)+os.pathsep+str(mixin),'WorldHostMixinProbe',str(jar)],
                         capture_output=True,text=True,encoding='utf-8',timeout=30)
    if probe.returncode:raise ValueError('Probe failed: '+probe.stderr[-800:])
    actual=probe.stdout.replace('\r\n','\n')
    if actual != EXPECTED:raise ValueError('Shaded Gson probe output differs')
    return {
      'schema':'eog-world-host-mixin-probe/v1','candidate_record_id':identity['record_id'],
      'candidate_sha256':SHA[JAR],'candidate_path':JAR,'mixin_path':MIXIN,'mixin_sha256':SHA[MIXIN],
      'neoforge_pom_path':POM,'neoforge_pom_sha256':SHA[POM],
      'probe_source':SOURCE,'probe_source_sha256_lf':SHA[SOURCE],
      'mixin_version':'0.16.4+mixin.0.8.7','probe_output':actual,
      'static_bytecode_observation':'Pinned MixinConfig uses its shaded Gson fromJson(Reader, Class); its prepareMixins loop branches past a null class name.',
      'scope':'Excluded, unselected World Host candidate only. Isolated shaded Gson and static Mixin bytecode, not full loader discovery, Mixin application, game startup or runtime compatibility.',
      'restrictions':'The mod is never loaded or executed. Annotation processing is disabled. Archive paths, candidate/library hashes and per-entry size are checked.',
    }


def main():
    try:
        result=run()
        if '--write' in sys.argv[1:]:
            RESULT.write_text(json.dumps(result,sort_keys=True,indent=2,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n')
            print('Wrote isolated World Host Mixin evidence.')
        elif '--check' in sys.argv[1:]:
            if json.loads(RESULT.read_text(encoding='utf-8')) != result:
                raise ValueError('Recorded World Host evidence differs')
            print('World Host shaded Gson and pinned Mixin evidence match.')
        else:raise ValueError('Specify --write or --check')
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as e:
        print('ERROR: '+str(e),file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
