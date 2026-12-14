"""Reproduce static Create held-item evidence without executing mod code."""
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights, jar_audit

RECORD = 'manifest:000148'
SHA = '192c7b0be13f523dcec9a7a2393bbc2614c3c9bd3edb1f7720a97bcd4f0b87a7'
GIT_HASH = 'ac0c444d9828da3453ae8cc65338e8de063286fb'
CLASSES = {
    'drain': 'com.simibubi.create.content.fluids.drain.ItemDrainBlockEntity',
    'arm': 'com.simibubi.create.content.kinetics.mechanicalArm.ArmBlockEntity',
    'depot': 'com.simibubi.create.content.logistics.depot.DepotBehaviour',
}
REPORT = ROOT / 'docs/research/create-sable-clearable-evidence.json'

def method(text, name):
    pattern = r'(?ms)^  (?:public|private|protected)[^\n]* ' + re.escape(name) + r'\([^\n]*\);\s*\n(.*?)(?=^  (?:public|private|protected|static)\b|\Z)'
    matches = re.findall(pattern, text)
    if len(matches) != 1:
        raise ValueError('Missing or ambiguous method: ' + name)
    return matches[0]

def verify(disassemblies):
    for key in ('drain', 'arm', 'depot'):
        text = disassemblies[key]
        header = next((line for line in text.splitlines() if line.startswith('public class ')), '')
        direct = 'implements net.minecraft.world.Clearable' in header
        if direct != (key == 'depot'):
            raise ValueError('Unexpected direct Clearable declaration: ' + key)
        clear_declared = bool(re.search(r'(?m)^  (?:public|protected|private)[^\n]* clearContent\(', text))
        if clear_declared != (key == 'depot'):
            raise ValueError('Unexpected direct clearContent declaration: ' + key)
        write = method(text, 'write')
        if 'String HeldItem' not in write or 'Field heldItem:' not in write:
            raise ValueError('Missing held-item serialization: ' + key)
    arm_destroy = method(disassemblies['arm'], 'destroy')
    if not all(s in arm_destroy for s in ('Field heldItem:', 'ItemStack.isEmpty:', 'Block.popResource:')):
        raise ValueError('Missing arm destroy anchors')
    if re.search(r'putfield[^\n]*Field heldItem:', arm_destroy):
        raise ValueError('Arm destroy directly changes heldItem')
    clear = method(disassemblies['depot'], 'clearContent')
    if not re.search(r'Field processingOutputBuffer:[\s\S]*NonNullList.clear:[\s\S]*Field incoming:[\s\S]*java/util/List.clear:[\s\S]*aconst_null[\s\S]*putfield[^\n]*Field heldItem:', clear):
        raise ValueError('Depot clear sequence changed')
    write = method(disassemblies['depot'], 'write')
    if not all(s in write for s in ('String OutputBuffer', 'String Incoming')):
        raise ValueError('Depot write anchors missing')
    return {'drain_and_arm_no_direct_clearable_or_clearcontent': True,
            'all_three_write_held_item': True,
            'arm_destroy_checks_and_drops_held_item_without_direct_field_write': True,
            'depot_direct_clearable_clears_buffer_incoming_and_held_item': True,
            'depot_writes_output_buffer_and_incoming': True}

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / '.git').exists():
        raise ValueError('Input must contain project checkout')
    artifact_rights.POLICY_PATH = root / 'docs/research/artifact-rights-hold.json'
    artifact_rights.CATALOG_PATH = root / 'docs/research/artifact-catalog.jsonl'
    artifact_rights.BACKLOG_PATH = root / 'docs/research/artifact-acquisition-backlog.jsonl'
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({'record_id': RECORD, 'sha256': SHA}, policy)
    directory = (root / '.cache/mod-research/artifacts').resolve(strict=True)
    path = (directory / ('manifest-000148--' + SHA + '.jar')).resolve(strict=True)
    if not directory.is_relative_to(root) or not path.is_relative_to(directory) or path.stat().st_size > 50000000:
        raise ValueError('Invalid candidate path or size')
    if digest(path) != SHA:
        raise ValueError('Candidate digest mismatch')
    hashes = {}
    with zipfile.ZipFile(path) as archive:
        jar_audit.validate_entries(archive.infolist())
        manifest = jar_audit.read_limited(archive, archive.getinfo('META-INF/MANIFEST.MF'), 100000).decode('utf8')
        if not re.search(r'(?m)^Git-Hash: ' + GIT_HASH + r'\s*$', manifest):
            raise ValueError('Manifest Git hash mismatch')
        for key, name in CLASSES.items():
            raw = jar_audit.read_limited(archive, archive.getinfo(name.replace('.', '/') + '.class'), 500000)
            hashes[key] = hashlib.sha256(raw).hexdigest()
    disassemblies = {}
    for key, name in CLASSES.items():
        try:
            p = subprocess.run(['javap', '-c', '-p', '-classpath', str(path), name], capture_output=True, text=True, encoding='utf8', errors='replace', timeout=30)
        except subprocess.TimeoutExpired as e:
            raise ValueError('javap timed out') from e
        if p.returncode or len(p.stdout) > 2000000:
            raise ValueError('javap failed or output too large')
        disassemblies[key] = p.stdout
    flags = verify(disassemblies)
    artifact_rights.assert_allowed({'record_id': RECORD, 'sha256': SHA}, artifact_rights.load_current_policy())
    if digest(path) != SHA:
        raise ValueError('Candidate changed during inspection')
    return {'schema':'eog-create-sable-clearable/v1', 'record_id':RECORD, 'candidate_version':'6.0.10-280',
            'candidate_sha256':SHA, 'manifest_git_hash':GIT_HASH, 'class_sha256':hashes, 'flags':flags,
            'limits':['Unselected candidate only; no Minecraft or mod code executed.',
                      'No direct declaration does not exclude an inherited interface or method.',
                      'Static bytecode does not establish runtime movement, conservation or a reproducible exploit.',
                      'Manifest Git hash is not independent proof of exact source ancestry.']}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-root', type=Path, required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--write', action='store_true')
    g.add_argument('--check', action='store_true')
    args = p.parse_args()
    try:
        result = inspect(args.input_root)
        if args.write:
            REPORT.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf8', newline='\n')
        elif json.loads(REPORT.read_text(encoding='utf8')) != result:
            raise ValueError('Recorded evidence differs')
        print('PASS: Create held-item static evidence')
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print('FAIL:', exc, file=sys.stderr)
        return 1
if __name__ == '__main__':
    raise SystemExit(main())
