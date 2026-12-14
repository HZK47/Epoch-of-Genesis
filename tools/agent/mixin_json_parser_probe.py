"""Compare eight exact rejected Mixin configs to pinned Mixin shaded Gson, without loading mod code."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile

import artifact_rights
import jar_audit

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'docs/research/mixin-json-parser-probe.json'
MIXIN = '.tools/gradle/caches/modules-2/files-2.1/net.fabricmc/sponge-mixin/0.16.4+mixin.0.8.7/26d01f0567ab46e9ca0d2ed89d0ecc11aadbd433/sponge-mixin-0.16.4+mixin.0.8.7.jar'
POM = '.tools/gradle/caches/modules-2/files-2.1/net.neoforged/neoforge/21.1.268/2b4200986f5d042eed68a796f78652da289cde82/neoforge-21.1.268.pom'
MIXIN_SHA = '921a2ca066d82d15d2939efd5eb22754e308db74b1e4277130a76625c3638dfd'
POM_SHA = '1d6549cba5815ae58eecf0cfabc75f4381239fd66e5c221cc160aabeab7d0680'
CASES = {
 'manifest:000038': ('23a8b4a21d0d8744f097c77c8a96fcba14c4b95f3b1bb542412f40dab272872e', 'apotheosis.mixins.json'),
 'manifest:000039': ('17c42bb6dd5c0d820fe090e1bb5959578cd5ab7b70caf98a2a59b319fcc7e1ba', 'apothic_attributes.mixins.json'),
 'manifest:000099': ('d4f9576b6593db9486a89d35c1d84c31ee89141d99dbae2aa470350ab53c4e09', 'carryon.neoforge.mixins.json'),
 'manifest:000761': ('7d369c53d12a6f4a678ab7e45c6c7b4d34fe27d63ae9abfabd1cc07b3d0c51b8', 'fastfurnace.mixins.json'),
 'manifest:001207': ('cf4be0fb960654527d971b6848087c29cbef5fbe849ec9945a5259f75a72c354', 'fastsuite.mixins.json'),
 'manifest:001210': ('a09466d03e3dde0c0f5c179146a8247b33a720a88979eb813c5f2aa2ad1c7a78', 'getittogetherdrops.mixins.json'),
 'manifest:001213': ('f5351cf9a838ae1624fcda78a8734b52cfde20de824db30e3f00dd00b9128ec8', 'irisflw.mixins.flw.json'),
 'reserve:000202': ('4485e76bf5763c530921a0abfbe8385fbd8b5bd606d4d9693e73c36d64b3d3bd', 'walkers.mixins.json'),
}
MAX_ENTRY = 256 * 1024


def checked(root, relative, expected):
    path = (root / relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('Input is outside project or not a file')
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if digest != expected:
        raise ValueError('Input hash differs: ' + relative)
    return path


def config_bytes(path, name):
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        jar_audit.validate_entries(infos)
        matches = [entry for entry in infos if entry.filename == name]
        if len(matches) != 1 or matches[0].file_size > MAX_ENTRY:
            raise ValueError('Config missing, ambiguous or oversized: ' + name)
        content = jar_audit.read_limited(archive, matches[0], MAX_ENTRY)
        content.decode('utf-8')
        return content


def select_rows(rows, policy):
    selected = []
    for record_id, (digest, entry) in sorted(CASES.items()):
        matches = [row for row in rows if row.get('record_id') == record_id and row.get('sha256') == digest]
        if len(matches) != 1:
            raise ValueError('Pinned candidate is missing or ambiguous: ' + record_id)
        row = matches[0]
        artifact_rights.assert_allowed(row, policy)
        selected.append((row, entry))
    return selected


def run(input_root):
    root = input_root.resolve(strict=True)
    if not (ROOT == root or (ROOT.is_relative_to(root) and (root / '.git').is_dir())):
        raise ValueError('Inputs must be in this project or its parent worktree checkout')
    rows = [json.loads(line) for line in (ROOT/'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines() if line]
    backlog = [json.loads(line) for line in (ROOT/'docs/research/artifact-acquisition-backlog.jsonl').read_text(encoding='utf-8').splitlines() if line]
    policy = artifact_rights.load_policy(rows + backlog)
    selected = select_rows(rows, policy)
    mixin = checked(root, MIXIN, MIXIN_SHA)
    pom = checked(root, POM, POM_SHA)
    ns = {'m':'http://maven.apache.org/POM/4.0.0'}
    deps = ET.parse(pom).findall('.//m:dependency', ns)
    if not any(d.findtext('m:groupId', namespaces=ns) == 'net.fabricmc' and
               d.findtext('m:artifactId', namespaces=ns) == 'sponge-mixin' and
               d.findtext('m:version', namespaces=ns) == '0.16.4+mixin.0.8.7' for d in deps):
        raise ValueError('Pinned NeoForge POM does not select expected Mixin')
    env = os.environ.copy()
    temp_root = ROOT/'.tmp'; temp_root.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='mixin-json-probe-', dir=temp_root) as tmp:
        env['TEMP'] = tmp; env['TMP'] = tmp
        disasm = subprocess.run(['javap','-c','-p','-classpath',str(mixin),'org.spongepowered.asm.mixin.transformer.MixinConfig'], capture_output=True, text=True, timeout=30, env=env)
        if disasm.returncode or 'org/spongepowered/include/com/google/gson/Gson.fromJson:(Ljava/io/Reader;Ljava/lang/Class;)' not in disasm.stdout:
            raise ValueError('Pinned Mixin shaded Gson bytecode anchor absent')
        source = ROOT/'tools/agent/MixinJsonProbe.java'
        compiled = subprocess.run(['javac','-proc:none','-cp',str(mixin),'-d',tmp,str(source)], capture_output=True, text=True, timeout=30, env=env)
        if compiled.returncode:
            raise ValueError('Probe compilation failed')
        results = []
        for row, entry in selected:
            path = checked(root, row['path'], row['sha256'])
            content = config_bytes(path, entry)
            probe = subprocess.run(['java','-cp',tmp+os.pathsep+str(mixin),'MixinJsonProbe'], input=content, capture_output=True, timeout=30, env=env)
            if probe.returncode or len(probe.stdout) > 256 * 1024:
                raise ValueError('Isolated parser probe failed for '+row['record_id'])
            parsed = json.loads(probe.stdout.decode('utf-8'))
            if parsed.get('status') not in ('parsed','null_config','parse_error'):
                raise ValueError('Unexpected probe status')
            results.append({'record_id':row['record_id'], 'name':row['name'], 'sha256':row['sha256'],
                            'source_url':row['source_url'], 'entry':entry,
                            'entry_sha256':hashlib.sha256(content).hexdigest(), 'parser_result':parsed})
    return {'schema':'eog-mixin-json-parser-probe/v1', 'neoforge_version':'21.1.268',
            'neoforge_pom_sha256':POM_SHA, 'mixin_version':'0.16.4+mixin.0.8.7', 'mixin_sha256':MIXIN_SHA,
            'probe_source_sha256_lf':hashlib.sha256((ROOT/'tools/agent/MixinJsonProbe.java').read_bytes().replace(b'\r\n',b'\n')).hexdigest(),
            'scope':'Exact candidate bytes, pinned shaded Gson fromJson(Reader, Class), and selected fields in a representative class only; not full MixinConfig deserialization, loader discovery, effective configuration, Mixin selection or application, startup, or compatibility. Top-level maxShiftBy observation is not evidence of an effective Mixin setting. Candidate mods are not loaded or executed.',
            'results':results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write', action='store_true'); mode.add_argument('--check', action='store_true')
    parser.add_argument('--input-root', type=Path, default=ROOT)
    args = parser.parse_args()
    try:
        result = run(args.input_root)
        if args.write:
            OUT.write_text(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False)+'\n', encoding='utf-8', newline='\n')
            print('Wrote eight pinned Mixin JSON parser observations.')
        elif json.loads(OUT.read_text(encoding='utf-8')) == result:
            print('Eight pinned Mixin JSON parser observations match.')
        else:
            raise ValueError('Recorded parser observations differ')
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
        print('ERROR: '+str(exc), file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
