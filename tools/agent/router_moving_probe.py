"""Statically inspect exact router candidates; never execute mod code."""
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights, jar_audit

RECORD = 'manifest:000139'
SHAS = ('3bb8ff7096c87920ecda1bc9d81a3ca5df6e7830b9dcfe1836be4e205ea02049', '10f84e7f2d1bc7b655d8398d8c2e7146c4929c3ad2c97408f940ca86c1bf898c', '04aae75bfd61b46bde2a5cb17b29b776ae12517314925600cb2add4c2e54759f')
CLASS = 'me.desht.modularrouters.block.ModularRouterBlock'
CLASS_SHA = '23b4ac07224d18bc11d3b95e3fa2c028279f69477eedec07c20a8c17bba73690'
REPORT = ROOT / 'docs/research/router-moving-evidence.json'

def method(text, name):
    p = r'(?ms)^  (?:public|private|protected)[^\n]* ' + re.escape(name) + r'\([^\n]*\);\s*\n(.*?)(?=^  (?:public|private|protected|static)\b|\Z)'
    matches = re.findall(p, text)
    if len(matches) != 1: raise ValueError('Missing or ambiguous method: ' + name)
    return matches[0]

def verify(text):
    outer, callback = method(text, 'onRemove'), method(text, 'lambda$onRemove$0')
    if not re.search(r'29:\s+iload\s+5[\s\S]*?36:\s+invokedynamic[^\n]*InvokeDynamic #0:accept:\(Lme/desht/modularrouters/block/ModularRouterBlock;Z', outer):
        raise ValueError('Movement flag capture missing')
    if not re.search(r'0:\s+iload_1\s+1:\s+ifne\s+14[\s\S]*?8:\s+invokevirtual[^\n]*getBuffer[\s\S]*?11:\s+invokestatic[^\n]*dropInventoryItems[\s\S]*?14:\s+aload_2', callback):
        raise ValueError('Buffer-drop branch changed')
    boot = text.rsplit('BootstrapMethods:', 1)[-1]
    if not re.search(r'^\s*0:.*?Method arguments:.*?REF_invokeVirtual me/desht/modularrouters/block/ModularRouterBlock\.lambda\$onRemove\$0:\(Z', boot, re.M | re.S):
        raise ValueError('Bootstrap callback linkage missing')
    return {'flag_captured_by_callback': True, 'true_flag_skips_direct_buffer_drop': True}

def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / '.git').exists(): raise ValueError('Input must contain project checkout')
    artifact_rights.POLICY_PATH = root / 'docs/research/artifact-rights-hold.json'
    artifact_rights.CATALOG_PATH = root / 'docs/research/artifact-catalog.jsonl'
    artifact_rights.BACKLOG_PATH = root / 'docs/research/artifact-acquisition-backlog.jsonl'
    policy = artifact_rights.load_current_policy()
    paths = []
    def digest(path):
        with path.open('rb') as f: return hashlib.file_digest(f, 'sha256').hexdigest()
    for sha in SHAS:
        artifact_rights.assert_allowed({'record_id': RECORD, 'sha256': sha}, policy)
        path = (root / '.cache/mod-research/artifacts' / ('manifest-000139--' + sha + '.jar')).resolve(strict=True)
        if not path.is_relative_to(root) or path.stat().st_size > 20000000: raise ValueError('Invalid candidate path or size')
        if digest(path) != sha: raise ValueError('Candidate digest mismatch')
        with zipfile.ZipFile(path) as archive:
            jar_audit.validate_entries(archive.infolist())
            raw = jar_audit.read_limited(archive, archive.getinfo(CLASS.replace('.', '/') + '.class'), 300000)
            if hashlib.sha256(raw).hexdigest() != CLASS_SHA: raise ValueError('Router class mismatch')
        paths.append(path)
    try: p = subprocess.run(['javap', '-c', '-p', '-v', '-classpath', str(paths[0]), CLASS], capture_output=True, text=True, encoding='utf8', errors='replace', timeout=30)
    except subprocess.TimeoutExpired as e: raise ValueError('javap timed out') from e
    if p.returncode or len(p.stdout) > 2000000: raise ValueError('javap failed or output too large')
    flags = verify(p.stdout)
    for path, sha in zip(paths, SHAS):
        if digest(path) != sha: raise ValueError('Candidate changed during inspection')
    return {'schema':'eog-router-moving/v1', 'record_id':RECORD, 'version':'13.2.7', 'candidate_sha256':list(SHAS), 'class_name':CLASS, 'class_sha256':CLASS_SHA, 'flags':flags, 'limits':['Unselected candidate JARs only; no game or mod execution.', 'The flag actually supplied during Sable movement and whole-system item conservation are unverified.', 'Equal class hashes do not imply identical JARs or source ancestry.']}

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--input-root', type=Path, required=True)
    g=p.add_mutually_exclusive_group(required=True); g.add_argument('--write',action='store_true'); g.add_argument('--check',action='store_true'); a=p.parse_args()
    try:
        result=inspect(a.input_root)
        if a.write: REPORT.write_text(json.dumps(result, indent=2, sort_keys=True)+'\n', encoding='utf8', newline='\n')
        elif json.loads(REPORT.read_text(encoding='utf8')) != result: raise ValueError('Recorded evidence differs')
        print('PASS: exact router movement evidence'); return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print('FAIL:', exc, file=sys.stderr); return 1
if __name__ == '__main__': raise SystemExit(main())
