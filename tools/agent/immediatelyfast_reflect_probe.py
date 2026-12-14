"""Inspect a nested multi-release library and its Java 21 resource view; never load mod classes."""
from __future__ import annotations
import argparse, hashlib, io, json, os, re, shutil, struct, subprocess, sys, tempfile, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights, jar_audit
RECORD='manifest:000089'
OUTER='7d7b1d7b9f71d5303e42b2fa45f222a5ab06e0ef5982abb6da5dd9cc449b3702'
NESTED='2ba24d511ec40ac0ad18134d42e585d210a2bc86beb45239e6f8e9691e6cdd54'
MEMBER='META-INF/jars/Reflect-1.6.2.jar'
PREFIX='net/lenni0451/reflect/bytecode/impl/classfile/'
NAMES=('ClassFileBuilder','ClassFileBuiltClass','ClassFileClassBuilder','ClassFileFieldBuilder','ClassFileMethodBuilder')
BUILDER='net/lenni0451/reflect/bytecode/builder/BytecodeBuilder.class'
ASM='net/lenni0451/reflect/bytecode/impl/asm/ASMBuilder.class'
REPORT=ROOT/'docs/research/immediatelyfast-reflect-evidence.json'
HELPER=ROOT/'tools/agent/ReflectJarViewProbe.java'


def main_manifest(raw):
    values={}; key=None
    for line in raw.decode('utf-8-sig').splitlines():
        if not line: break
        if line.startswith(' '):
            if key is None: raise ValueError('Invalid manifest continuation')
            values[key]+=line[1:]
        else:
            if ': ' not in line: raise ValueError('Invalid manifest line')
            key,value=line.split(': ',1); key=key.casefold()
            if key in values: raise ValueError('Duplicate main manifest key')
            values[key]=value
    return values


def class_version(raw):
    if len(raw)<8 or raw[:4]!=b'\xca\xfe\xba\xbe': raise ValueError('Invalid class header')
    minor,major=struct.unpack('>HH',raw[4:8]); return major,minor


def inspect_nested(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        jar_audit.validate_entries(z.infolist())
        manifest=main_manifest(jar_audit.read_limited(z,z.getinfo('META-INF/MANIFEST.MF'),131072))
        if manifest.get('multi-release','').casefold()!='true': raise ValueError('Not a multi-release main manifest')
        expected=sorted('META-INF/versions/24/'+PREFIX+n+'.class' for n in NAMES)
        actual=sorted(i.filename for i in z.infolist() if i.filename.startswith('META-INF/versions/24/') and i.filename.endswith('.class'))
        if actual!=expected: raise ValueError('Unexpected Java 24 class inventory')
        for n in NAMES:
            path=PREFIX+n+'.class'; full='META-INF/versions/24/'+path
            if path in z.namelist(): raise ValueError('Unexpected root classfile counterpart')
            raw=jar_audit.read_limited(z,z.getinfo(full),100000)
            if class_version(raw)!=(68,0): raise ValueError('Unexpected versioned class header')
        builder=jar_audit.read_limited(z,z.getinfo(BUILDER),100000)
        asm=jar_audit.read_limited(z,z.getinfo(ASM),100000)
        if class_version(builder)[0]>65 or class_version(asm)[0]>65: raise ValueError('Root class requires newer than Java 21')
        return {'versioned_classes':len(NAMES),'versioned_major':68,'no_root_counterparts':True,'builder_sha256':hashlib.sha256(builder).hexdigest(),'builder_major':class_version(builder)[0],'asm_sha256':hashlib.sha256(asm).hexdigest(),'asm_major':class_version(asm)[0]}


def verify_builder(text):
    found=list(re.finditer(r'(?ms)^  public static .* get\(\);\s*\n(.*?)(?=^  public |^})',text))
    if len(found)!=1: raise ValueError('Missing or ambiguous builder get method')
    body=found[0].group(1); tokens=('String net.lenni0451.reflect.bytecode.impl.classfile.ClassFileBuilder','Classes.forName:', 'areturn','String org.objectweb.asm.Opcodes','String jdk.internal.org.objectweb.asm.Opcodes','String net.lenni0451.reflect.bytecode.impl.asm.ASMBuilder','Classes.forName:', 'areturn','UnsupportedOperationException')
    pos=0
    for token in tokens:
        pos=body.find(token,pos)
        if pos<0: raise ValueError('Missing or reordered builder token: '+token)
        pos+=len(token)
    if not re.search(r'(?m)^\s*0\s+27\s+28\s+Class java/lang/Throwable\s*$',body): raise ValueError('Expected Throwable fallback handler not found')
    return {'tries_classfile_builder_first':True,'catches_throwable_from_first_attempt':True,'checks_external_and_jdk_asm_then_fallback_builder':True,'throws_if_no_supported_library':True}


def inspect(input_root):
    root=Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root/'.git').is_dir(): raise ValueError('Input must contain the project checkout')
    artifact_rights.POLICY_PATH=root/'docs/research/artifact-rights-hold.json'; artifact_rights.CATALOG_PATH=root/'docs/research/artifact-catalog.jsonl'; artifact_rights.BACKLOG_PATH=root/'docs/research/artifact-acquisition-backlog.jsonl'
    policy=artifact_rights.load_current_policy(); artifact_rights.assert_allowed({'record_id':RECORD,'sha256':OUTER},policy)
    path=(root/'.cache/mod-research/artifacts'/('manifest-000089--'+OUTER+'.jar')).resolve(strict=True)
    if not path.is_relative_to(root) or path.stat().st_size>8*1024*1024: raise ValueError('Candidate path or size invalid')
    def outer_hash():
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=OUTER: raise ValueError('Outer SHA-256 mismatch')
    outer_hash()
    with zipfile.ZipFile(path) as z:
        jar_audit.validate_entries(z.infolist()); data=jar_audit.read_limited(z,z.getinfo(MEMBER),3*1024*1024)
    if hashlib.sha256(data).hexdigest()!=NESTED: raise ValueError('Nested SHA-256 mismatch')
    artifact_rights.assert_allowed({'record_id':RECORD,'sha256':NESTED},policy)
    metadata=inspect_nested(data)
    for name in ('java','javac','javap'):
        if not shutil.which(name): raise ValueError('Missing project toolchain executable '+name)
    env=os.environ.copy()
    for name in ('_JAVA_OPTIONS','JAVA_TOOL_OPTIONS','JDK_JAVA_OPTIONS','CLASSPATH'): env.pop(name,None)
    tmp=ROOT/'.tmp';tmp.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='reflect-java-view-',dir=tmp) as d:
        d=Path(d); child=d/'reflect.jar';child.write_bytes(data)
        dis=subprocess.run(['javap','-c','-p','-classpath',str(child),'net.lenni0451.reflect.bytecode.builder.BytecodeBuilder'],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=30,check=False,env=env)
        if dis.returncode or len(dis.stdout)>1024*1024: raise ValueError('javap failed or output too large')
        flags=verify_builder(dis.stdout)
        compile=subprocess.run(['javac','-proc:none','-encoding','UTF-8','-d',str(d),str(HELPER)],capture_output=True,text=True,timeout=30,check=False,env=env)
        if compile.returncode: raise ValueError('JDK helper compilation failed')
        run=subprocess.run(['java','-Xmx64m','-cp',str(d),'ReflectJarViewProbe',str(child)],capture_output=True,text=True,timeout=30,check=False,env=env)
        expected='runtime_feature=21\nmulti_release=true\nlogical_classfile_entries=0\nexplicit_java24_entries=5\nroot_asm_builder_present=true'
        if run.returncode or run.stdout.replace('\r\n','\n').strip()!=expected: raise ValueError('Unexpected JDK JarFile view')
    outer_hash()
    return {'schema':'eog-immediatelyfast-reflect-java21/v1','record_id':RECORD,'outer_sha256':OUTER,'nested_sha256':NESTED,'nested_path':MEMBER,'nested_metadata':metadata,'builder_flags':flags,'jdk_jarfile_view':{'runtime_feature':21,'multi_release':True,'java24_logical_entries_visible':0,'java24_explicit_entries_visible':5,'asm_root_entry_visible':True},'limits':['Exact unselected candidate; no mod classes or game code were executed.','JDK 21 JarFile resource lookup is not a test of NeoForge SecureJar, class-loader selection, ASM availability or application runtime.','A bytecode fallback path does not prove it is reached or succeeds in the selected pack.']}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input-root',type=Path,required=True);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');a=p.parse_args()
    try:
        result=inspect(a.input_root)
        if a.write: REPORT.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n',encoding='utf-8',newline='\n')
        elif json.loads(REPORT.read_text(encoding='utf-8'))!=result: raise ValueError('Saved evidence differs')
        print('PASS: exact nested Reflect Java 21 resource-view evidence');return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as e:
        print('FAIL:',e,file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
