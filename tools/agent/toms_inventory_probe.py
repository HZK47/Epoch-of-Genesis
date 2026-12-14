"""Verify bounded static anchors in one unselected Tom's Storage candidate."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights
import jar_audit

RID = 'manifest:000979'
SHA = 'a703e28391b914298223a515238c8729007606f2f967a83b65b8d5cb39e0789d'
CLASSES = {
    'terminal': 'com.tom.storagemod.block.entity.CraftingTerminalBlockEntity',
    'hopper': 'com.tom.storagemod.block.entity.BasicInventoryHopperBlockEntity',
    'cabinet': 'com.tom.storagemod.block.entity.FilingCabinetBlockEntity',
    'network': 'com.tom.storagemod.inventory.MultiInventoryAccess',
}
OUTPUT = ROOT / 'docs/research/toms-storage-inventory-evidence.json'


def method(text, signature):
    anchor = '  ' + signature
    if text.count(anchor) != 1:
        raise ValueError('Method anchor absent or ambiguous: ' + signature)
    tail = text.split(anchor, 1)[1]
    return re.split(r'\n  (?:public|private|protected) ', tail, maxsplit=1)[0]


def check_clearable(text, cls, field, target):
    heading = next((x for x in text.splitlines() if x.startswith('public class ' + cls + ' ')), '')
    if 'net.minecraft.world.Clearable' not in heading:
        raise ValueError('Clearable interface missing')
    body = method(text, 'public void clearContent();')
    if not re.search(field + r'.*?' + target, body, re.S):
        raise ValueError('clearContent target changed')


def check_network(text):
    body = method(text, 'public void build(')
    pattern = (r'91: new\s+#\d+\s+// class java/util/HashSet\s+94: dup\s+'
               r'95: invokespecial[^\n]+HashSet\."<init>".*?98: astore\s+5\s+'
               r'100: aload\s+4.*?Stream\.flatMap:.*?117: aload\s+5\s+'
               r'119: invokedynamic[^\n]+InvokeDynamic #1:test:\(Ljava/util/Set;\).*?'
               r'Stream\.filter:.*?Collectors\.groupingBy:')
    if not re.search(pattern, body, re.S):
        raise ValueError('HashSet-backed stream filter anchor changed')
    callback = method(text, 'private static boolean lambda$build$1(')
    if not re.search(r'IInventoryAccess\.get:\(\)Ljava/lang/Object;.*?java/util/Set\.add:\(Ljava/lang/Object;\)Z.*?ireturn', callback, re.S):
        raise ValueError('Inventory access filter callback changed')
    bootstrap = text.split('BootstrapMethods:', 1)[-1]
    block = re.search(r'\n\s*1:[^\n]*\n(.*?)(?=\n\s*\d+:|\n(?:InnerClasses|NestMembers):|\Z)', bootstrap, re.S)
    if not block or not re.search(r'REF_invokeStatic com/tom/storagemod/inventory/MultiInventoryAccess\.lambda\$build\$1:\(Ljava/util/Set;Lcom/tom/storagemod/inventory/IInventoryAccess;\)Z', block.group(1)):
        raise ValueError('Filter bootstrap linkage changed')


def inspect(root):
    root = root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / '.git').exists():
        raise ValueError('Input root must contain this worktree and its Git repository')
    artifact_rights.POLICY_PATH = root / 'docs/research/artifact-rights-hold.json'
    artifact_rights.CATALOG_PATH = root / 'docs/research/artifact-catalog.jsonl'
    artifact_rights.BACKLOG_PATH = root / 'docs/research/artifact-acquisition-backlog.jsonl'
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({'record_id': RID, 'sha256': SHA}, policy)
    path = (root / '.cache/mod-research/artifacts' / (RID.replace(':', '-') + '--' + SHA + '.jar')).resolve()
    if not path.is_relative_to((root / '.cache/mod-research/artifacts').resolve()):
        raise ValueError('Candidate path escapes artifact cache')
    if path.stat().st_size > jar_audit.MAX_ARCHIVE:
        raise ValueError('Archive exceeds size limit')
    with path.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != SHA:
            raise ValueError('Candidate SHA-256 mismatch')
    hashes = {}
    with zipfile.ZipFile(path) as archive:
        jar_audit.validate_entries(archive.infolist())
        for label, cls in CLASSES.items():
            info = archive.getinfo(cls.replace('.', '/') + '.class')
            hashes[label] = hashlib.sha256(jar_audit.read_limited(archive, info, jar_audit.MAX_CLASS)).hexdigest()
    disassembly = {}
    for label, cls in CLASSES.items():
        cmd = ['javap', '-p', '-c'] + (['-v'] if label == 'network' else []) + ['-classpath', str(path), cls]
        result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=30)
        if len(result.stdout) > 1000000:
            raise ValueError('Disassembly output limit exceeded')
        disassembly[label] = result.stdout
    check_clearable(disassembly['terminal'], CLASSES['terminal'], r'Field craftMatrix:', r'CraftingContainer\.clearContent:\(\)V')
    check_clearable(disassembly['hopper'], CLASSES['hopper'], r'Field net/minecraft/world/item/ItemStack\.EMPTY:', r'setFilter:\(Lnet/minecraft/world/item/ItemStack;\)V')
    check_clearable(disassembly['cabinet'], CLASSES['cabinet'], r'Field inv:', r'FilingCabinetContainer\.clearContent:\(\)V')
    check_network(disassembly['network'])
    with path.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != SHA:
            raise ValueError('Candidate changed during inspection')
    return {'schema': 'eog-toms-storage-inventory-static/v1', 'record_id': RID, 'sha256': SHA,
            'class_sha256': hashes,
            'result': 'Crafting terminal, basic hopper and filing cabinet implement Clearable with clearContent methods. A HashSet-backed build stream filter invokes Set.add on IInventoryAccess.get.',
            'limits': 'One unselected candidate and static anchors only. HashSet uses equals/hashCode semantics; wrapper equality, Minecraft or Create invocation, effective selection and runtime conservation are unverified. No game or mod code is executed.'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input-root', required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--write', action='store_true')
    g.add_argument('--check', action='store_true')
    args = p.parse_args()
    try:
        content = json.dumps(inspect(Path(args.input_root)), sort_keys=True, indent=2) + '\n'
        if args.write:
            OUTPUT.write_text(content, encoding='utf-8', newline='\n')
        elif OUTPUT.read_text(encoding='utf-8').replace('\r\n', '\n') != content:
            raise ValueError('Evidence missing or stale')
        print('PASS: exact candidate rights, digest and static bytecode anchors')
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        print('ERROR:', exc, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
