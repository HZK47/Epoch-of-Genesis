"""Inspect one exact AP chemical class while retaining the archive collision hold.

The only permitted case collision is the two named, byte-identical language
resources in this pinned artifact. No archive contents are extracted or run.
This targeted probe does not replace the normal audit or promote the artifact.
"""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, subprocess, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights, jar_audit
RID = 'manifest:000060'
SHA = '1bf3e11a1aea4cb4ab024d2fd43261d02565c304a705c6a379e7ebfa4c2d277e'
JAR = ROOT / ('.cache/mod-research/artifacts/manifest-000060--' + SHA + '.jar')
CLASS = 'de/srendi/advancedperipherals/common/util/inventory/ChemicalUtil.class'
CLASSNAME = 'de.srendi.advancedperipherals.common.util.inventory.ChemicalUtil'
LANG = ('assets/advancedperipherals/lang/en_US.json', 'assets/advancedperipherals/lang/en_us.json')
OUTPUT = ROOT / 'docs/research/advanced-peripherals-chemical-bytecode-evidence.json'
URL = 'https://api.modrinth.com/maven/maven/modrinth/SOw6jD6x/fxjzpAbL/SOw6jD6x-fxjzpAbL.jar'

def checked_class(z):
    infos = z.infolist()
    if len(infos) > jar_audit.MAX_ENTRIES or sum(i.file_size for i in infos) > jar_audit.MAX_TOTAL_UNPACKED:
        raise ValueError('archive exceeds total entry or size limit')
    for name in (*LANG, CLASS):
        if sum(i.filename == name for i in infos) != 1:
            raise ValueError('expected unique named entry missing or duplicated: ' + name)
    # Validate all other paths together, so every other duplicate/collision,
    # unsafe path, link, encrypted entry, and expansion violation still fails.
    removed = z.getinfo(LANG[1])
    jar_audit.validate_entries([i for i in infos if i is not removed])
    jar_audit.validate_entries([removed])
    first = jar_audit.read_limited(z, z.getinfo(LANG[0]), jar_audit.MAX_METADATA)
    second = jar_audit.read_limited(z, removed, jar_audit.MAX_METADATA)
    if first != second:
        raise ValueError('case-colliding language resources differ')
    return jar_audit.read_limited(z, z.getinfo(CLASS), jar_audit.MAX_CLASS), hashlib.sha256(first).hexdigest()

def method_flags(disassembly):
    match = re.search(r'(?ms)^  public static long moveChemical\([^\n]*\);\s*\n(.*?)(?=^  (?:public|private|protected|static)\b|\Z)', disassembly)
    if not match:
        raise ValueError('moveChemical method not found')
    body = match.group(1)
    patterns = (r'Field mekanism/api/Action\.SIMULATE:', r'InterfaceMethod mekanism/api/chemical/IChemicalHandler\.extractChemical:', r'InterfaceMethod de/srendi/advancedperipherals/common/util/inventory/ChemicalUtil\$ChemicalInserter\.insertChemical:', r'Field mekanism/api/Action\.EXECUTE:', r'InterfaceMethod mekanism/api/chemical/IChemicalHandler\.extractChemical:')
    pos = 0
    for pattern in patterns:
        found = re.search(pattern, body[pos:])
        if not found:
            raise ValueError('expected ordered chemical operation sequence missing')
        pos += found.end()
    return {'simulate_then_extraction': True, 'insertion_after_simulated_extraction': True, 'execute_then_extraction_after_insertion': True}

def inspect(path=JAR, expected=SHA, javap=None):
    rows = []
    for name in ('artifact-catalog.jsonl', 'artifact-acquisition-backlog.jsonl'):
        rows.extend(json.loads(line) for line in (ROOT / 'docs/research' / name).read_text(encoding='utf-8').splitlines() if line)
    policy = artifact_rights.load_policy(rows)
    artifact_rights.assert_allowed({'record_id': RID, 'sha256': expected}, policy)
    path = jar_audit.local_path(path)
    before = path.stat()
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
        if digest != expected:
            raise ValueError('JAR SHA-256 mismatch')
        stream.seek(0)
        with zipfile.ZipFile(stream) as z:
            data, lang_sha = checked_class(z)
    exe = javap or shutil.which('javap')
    if not exe:
        raise ValueError('javap not found; activate Java 21')
    try:
        proc = subprocess.run([str(exe), '-c', '-p', '-classpath', str(path), CLASSNAME], capture_output=True, text=True, timeout=30, check=False)
    except subprocess.TimeoutExpired as exc:
        raise ValueError('javap exceeded 30 second limit') from exc
    if proc.returncode or len(proc.stdout) > 2 * 1024 * 1024:
        raise ValueError('javap failed or exceeded output limit')
    flags = method_flags(proc.stdout)
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('JAR changed during inspection')
    return {'schema': 'eog-ap-chemical-bytecode/v1', 'record_id': RID, 'artifact_url': URL, 'artifact_sha256': digest, 'class_path': CLASS, 'class_sha256': hashlib.sha256(data).hexdigest(), 'collision_paths': list(LANG), 'collision_content_sha256': lang_sha, 'method': 'moveChemical', 'flags': flags, 'limitations': ['Targeted static disassembly only; no mod or game code was run.', 'The exception applies only to these two byte-identical language files in this pinned candidate; it does not establish how every loader or filesystem handles their names.', 'The standard full-archive audit still rejects this archive; no catalog promotion or general collision allowance is implied.', 'The observed operation order is a bytecode clue, not proof of branch reachability, atomic transfer, handler correctness, selected artifacts, or runtime conservation.']}

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(); g.add_argument('--write', action='store_true'); g.add_argument('--check', action='store_true'); args = p.parse_args(argv)
    try:
        result = inspect()
        if args.write:
            OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
            print('Wrote targeted Advanced Peripherals bytecode evidence.')
        elif args.check:
            if not OUTPUT.exists() or json.loads(OUTPUT.read_text(encoding='utf-8')) != result:
                raise ValueError('evidence missing or stale')
            print('Targeted Advanced Peripherals bytecode evidence reproduced.')
        else:
            print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except (ValueError, OSError, zipfile.BadZipFile, KeyError) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr); return 1

if __name__ == '__main__':
    raise SystemExit(main())
