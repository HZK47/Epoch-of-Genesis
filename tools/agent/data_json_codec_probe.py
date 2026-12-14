"""Reproduce exact data JSON reader and tag-codec observations without starting Minecraft.

Uses only pinned Minecraft/NeoForge utility classes and library JARs, never mod
classes. Results describe isolated parsing/codec behavior, not effective packs.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile
import artifact_rights
import jar_audit

ROOT=Path(__file__).resolve().parents[2]
CASES=ROOT/'docs/research/data-json-codec-cases.json'
INPUTS=ROOT/'docs/research/data-json-codec-inputs.json'
OUTPUT=ROOT/'docs/research/data-json-codec-evidence.json'
SOURCE=ROOT/'tools/agent/DataJsonCodecProbe.java'
MAX_ENTRY=256*1024
MAX_CASES=40
MAX_OUTPUT=256*1024

class Pairs(list):
    """Distinguish JSON object member pairs from an ordinary JSON array."""


def duplicate_keys(raw):
    """Report exact duplicate member kinds and equality; refuse malformed JSON."""
    def reject(value):raise ValueError('Nonstandard JSON constant')
    obj=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=Pairs,parse_constant=reject)
    found=[];visited=0
    def kind(value):
        if isinstance(value,Pairs):return 'object'
        if isinstance(value,list):return 'array'
        if value is None:return 'null'
        if isinstance(value,bool):return 'boolean'
        if isinstance(value,(int,float)):return 'number'
        return 'string'
    def visit(value):
        nonlocal visited
        visited+=1
        if visited>100000:raise ValueError('JSON node limit exceeded')
        if isinstance(value,Pairs):
            grouped={}
            for key,v in value:
                grouped.setdefault(key,[]).append(v);visit(v)
            for key,values in grouped.items():
                if len(values)>1:
                    found.append({'key':key,'count':len(values),'ordered_kinds':[kind(v) for v in values],
                                  'all_values_equal':all(v==values[0] for v in values[1:])})
        elif isinstance(value,list):
            for v in value:visit(v)
    visit(obj)
    return found


def checked(root,relative,digest):
    if not re.fullmatch(r'[0-9a-f]{64}',digest):raise ValueError('Invalid input hash')
    path=(root/relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():raise ValueError('Input path escapes project')
    with path.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
    if actual!=digest:raise ValueError('Input checksum mismatch: '+str(relative))
    return path


def source_anchors(jar,anchors):
    required={
      'net/minecraft/tags/TagLoader.java':('JsonParser.parseReader(reader)','TagFile.CODEC.parse'),
      'net/minecraft/tags/TagFile.java':('TagEntry.CODEC.listOf().fieldOf("values")',),
      'net/minecraft/util/GsonHelper.java':('jsonreader.setLenient(p_13784_)','getAdapter(p_13783_).read(jsonreader)','return fromJson(p_13777_, p_13778_, p_13779_, false);'),
      'net/minecraft/server/packs/resources/SimpleJsonResourceReloadListener.java':('GsonHelper.fromJson',),
      'net/minecraft/world/item/crafting/RecipeManager.java':('extends SimpleJsonResourceReloadListener','Recipe.CONDITIONAL_CODEC.parse'),
      'net/minecraft/world/item/crafting/SimpleCookingSerializer.java':('Codec.FLOAT.fieldOf("experience").orElse(0.0F)','Codec.INT.fieldOf("cookingtime").orElse(p_44331_)'),
      'net/minecraft/world/item/crafting/RecipeSerializer.java':('SmeltingRecipe::new, 200','SmokingRecipe::new, 100','CampfireCookingRecipe::new, 100')}
    if set(required)!={x['entry'] for x in anchors} or len(anchors)!=len(required):raise ValueError('Source anchor inventory differs')
    with zipfile.ZipFile(jar) as archive:
        jar_audit.validate_entries(archive.infolist())
        for item in anchors:
            raw=jar_audit.read_limited(archive,archive.getinfo(item['entry']),MAX_ENTRY)
            if hashlib.sha256(raw).hexdigest()!=item['sha256']:raise ValueError('Source anchor checksum differs')
            text=raw.decode('utf-8')
            if any(token not in text for token in required[item['entry']]):raise ValueError('Source anchor behavior differs')


def select_cases(cases,rows,policy):
    index={(r['record_id'],r['sha256']):r for r in rows}
    if len(index)!=len(rows):raise ValueError('Duplicate catalog candidate')
    if not 1<=len(cases)<=MAX_CASES:raise ValueError('Case limit exceeded')
    seen=set();selected=[]
    for case in cases:
        key=(case['record_id'],case['sha256'],case['entry'])
        if key in seen:raise ValueError('Duplicate case')
        seen.add(key);row=index[(case['record_id'],case['sha256'])]
        artifact_rights.assert_allowed(row,policy)
        if row['source_url']!=case['source_url']:raise ValueError('Case source mismatch')
        path=case['entry']
        if not path.startswith('data/') or not path.endswith('.json') or case['mode'] not in ('tag','recipe'):
            raise ValueError('Unsupported case')
        if case['mode']=='tag' and '/tags/' not in path:raise ValueError('Tag path mismatch')
        if case['mode']=='recipe' and '/recipe/' not in path:raise ValueError('Recipe path mismatch')
        if case['reason'] not in ('strict_json_error','duplicate_json_key'):raise ValueError('Unsupported selection reason')
        selected.append((case,row))
    return selected


def read_entry(root,row,entry):
    path=checked(root,row['path'],row['sha256']);before=path.stat()
    if before.st_size>jar_audit.MAX_ARCHIVE:raise ValueError('Oversized artifact')
    with zipfile.ZipFile(path) as archive:
        jar_audit.validate_entries(archive.infolist())
        data=jar_audit.read_limited(archive,archive.getinfo(entry),MAX_ENTRY)
    after=path.stat()
    if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('Artifact changed during read')
    return data


def inspect(input_root):
    root=input_root.resolve(strict=True)
    if not (root==ROOT or (ROOT.is_relative_to(root) and (root/'.git').is_dir())):
        raise ValueError('Input root must be this project or its main checkout')
    if root!=ROOT:
        local=json.loads((ROOT/'docs/research/artifact-rights-hold.json').read_text(encoding='utf-8'))
        external=json.loads((root/'docs/research/artifact-rights-hold.json').read_text(encoding='utf-8'))
        if local!=external:raise ValueError('Input and checkout rights policies differ')
    data=json.loads(INPUTS.read_text(encoding='utf-8'));cases_doc=json.loads(CASES.read_text(encoding='utf-8'))
    if data.get('schema')!='eog-data-json-codec-inputs/v1' or cases_doc.get('schema')!='eog-data-json-codec-cases/v1':raise ValueError('Unsupported probe inputs')
    lock=json.loads((ROOT/'tools/toolchain/lock.json').read_text(encoding='utf-8'))['neoforge_mdk']
    if (data.get('java_major')!=21 or data.get('minecraft')!=lock.get('minecraft') or data.get('neoforge')!=lock.get('neoforge')):
        raise ValueError('Probe baseline differs from toolchain lock')
    libraries=data['libraries']
    if len(libraries)!=17 or any(not x['path'].startswith('.tools/gradle/caches/') or not x['path'].endswith('.jar') for x in libraries):
        raise ValueError('Unexpected pinned libraries')
    libs=[checked(root,x['path'],x['sha256']) for x in libraries]
    source_anchors(libs[0],data['source_anchors'])
    rows=[json.loads(line) for line in (ROOT/'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines() if line]
    backlog=[json.loads(line) for line in (ROOT/'docs/research/artifact-acquisition-backlog.jsonl').read_text(encoding='utf-8').splitlines() if line]
    selected=select_cases(cases_doc['cases'],rows,artifact_rights.load_policy(rows+backlog))
    version=subprocess.run(['javac','-version'],capture_output=True,text=True,timeout=15)
    runtime=subprocess.run(['java','-version'],capture_output=True,text=True,timeout=15)
    if (version.returncode or not (version.stdout+version.stderr).strip().startswith('javac 21.')
        or runtime.returncode or not re.search(r'version "21(?:\.|")',runtime.stdout+runtime.stderr)):
        raise ValueError('JDK and Java runtime 21 are required')
    temp_root=ROOT/'.tmp';temp_root.mkdir(exist_ok=True)
    results=[]
    with tempfile.TemporaryDirectory(prefix='data-json-codec-',dir=temp_root) as tmp:
        env=os.environ.copy();env['TEMP']=tmp;env['TMP']=tmp
        classpath=os.pathsep.join(map(str,libs))
        compile_cmd=['javac','-proc:none','-encoding','UTF-8','-cp',classpath,'-d',tmp,str(SOURCE)]
        result=subprocess.run(compile_cmd,capture_output=True,text=True,timeout=30,env=env)
        if result.returncode:raise ValueError('Isolated harness compilation failed')
        classpath=tmp+os.pathsep+classpath
        for case,row in selected:
            raw=read_entry(root,row,case['entry'])
            try:duplicates=duplicate_keys(raw);duplicate_status='parsed'
            except (ValueError,UnicodeError,RecursionError):duplicates=[];duplicate_status='malformed'
            cmd=['java','-Xmx192m','-Djava.io.tmpdir='+tmp,'-cp',classpath,'DataJsonCodecProbe',case['mode']]
            result=subprocess.run(cmd,input=raw,capture_output=True,timeout=30,env=env)
            if result.returncode or len(result.stdout)>MAX_OUTPUT:raise ValueError('Isolated parser execution failed')
            parsed=json.loads(result.stdout.decode('utf-8'))
            failure=parsed.get('failure_class')
            if failure and failure!='com.google.gson.JsonParseException':raise ValueError('Unexpected harness failure: '+failure)
            if case['reason']=='duplicate_json_key' and not duplicates:raise ValueError('Expected duplicate key not found')
            results.append({**case,'entry_sha256':hashlib.sha256(raw).hexdigest(),
                            'duplicate_scan':duplicate_status,'duplicate_members':duplicates,'reader_result':parsed})
    canonical=lambda path:hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
    return {'schema':'eog-data-json-codec-evidence/v1','inputs_sha256_lf':canonical(INPUTS),'cases_sha256_lf':canonical(CASES),'harness_sha256_lf':canonical(SOURCE),
      'probe_sha256_lf':canonical(Path(__file__)),'minecraft':data['minecraft'],'neoforge':data['neoforge'],'java_major':data['java_major'],'toolchain_lock_sha256_lf':canonical(ROOT/'tools/toolchain/lock.json'),'libraries':libraries,'source_anchors':data['source_anchors'],
      'scope':'Exact unselected candidates only. Isolated pinned JsonParser/TagFile.CODEC or GsonHelper parsing; no mod classes or game are launched.',
      'limitations':['Tags are decoded without registry resolution, resource-pack merging, actual selection or game startup.',
       'Recipe JSON is read only; recipe serializers, conditions, registry resolution and runtime are not exercised.',
       'Cooking defaults are pinned-source observations and are conditional on successful later recipe decoding.',
       'Case selection is limited to the named files and does not establish that other resources are valid.'],
      'source_observation':'Pinned RecipeManager uses SimpleJsonResourceReloadListener; GsonHelper reads one JSON element. Pinned SimpleCookingSerializer defaults missing experience to 0.0 and missing cookingtime to its constructor value. RecipeSerializer passes 200 smelting, 100 smoking and 100 campfire ticks.',
      'limits':{'case_count':MAX_CASES,'entry_bytes':MAX_ENTRY,'java_timeout_seconds':30,'java_heap_mib':192},'results':results}


def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');p.add_argument('--input-root',type=Path,default=ROOT);args=p.parse_args()
    try:
        data=inspect(args.input_root)
        if args.write:
            OUTPUT.write_text(json.dumps(data,indent=2,sort_keys=True,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n');print('Wrote',len(data['results']),'isolated JSON reader observations.')
        elif json.loads(OUTPUT.read_text(encoding='utf-8'))==data:print('All pinned JSON reader observations match.')
        else:raise ValueError('Recorded evidence differs')
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:
        print('ERROR:',str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
