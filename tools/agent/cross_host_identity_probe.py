'''Verify cached bytes against previously fetched official cross-host receipts.'''
from __future__ import annotations
import argparse, hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights, jar_audit

CASES = {
    'manifest:001046': 'c3085a8ab45025ff581dbdeba334514611b68d41995cb8685264a595029de969',
    'manifest:001221': 'ee774b72135450ef9db1c7a75837304f30d05c3541e3a348c4f5769ab0f04912',
    'manifest:001344': '48cc7a8b4448d539aa7f4b56ae899b1484ec40ed8481af56818416726ee01193',
    'manifest:001091': '64b74ddad661deae1cfe7e8334cfa3d39bb8ef7b761f83595ba0476c4a9bb1d5',
    'manifest:000897': '1589259e7c6adfcd742c829ee607b49345f569b07c7e771281b2ec2a744d8824',
}
OUTPUT = ROOT / 'docs/research/cross-host-artifact-evidence.json'


def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if root != ROOT or not (root / '.git').exists():
        raise ValueError('Input must be this checkout')
    artifact_rights.POLICY_PATH = root / 'docs/research/artifact-rights-hold.json'
    artifact_rights.CATALOG_PATH = root / 'docs/research/artifact-catalog.jsonl'
    artifact_rights.BACKLOG_PATH = root / 'docs/research/artifact-acquisition-backlog.jsonl'
    policy = artifact_rights.load_current_policy()
    for rid, sha in CASES.items():
        artifact_rights.assert_allowed({'record_id':rid, 'sha256':sha}, policy)
    results = []
    for rid, sha in sorted(CASES.items()):
        stem = rid.replace(':','-') + '--' + sha
        base = root / '.cache/mod-research/artifacts'
        jar = jar_audit.local_path(base / (stem + '.jar'))
        receipt_path = (base / (stem + '.curseforge.json')).resolve(strict=True)
        if not receipt_path.is_relative_to(root) or receipt_path.stat().st_size > 32768:
            raise ValueError('Receipt outside root or too large')
        receipt = json.loads(receipt_path.read_text(encoding='utf-8'))
        if receipt.get('record_id') != rid or receipt.get('sha256') != sha:
            raise ValueError('Receipt identity mismatch')
        for key in ('source_url','modrinth_version_url','modrinth_file_url'):
            jar_audit.validate_url(receipt.get(key))
        if not receipt['source_url'].startswith('https://www.curseforge.com/api/v1/mods/'):
            raise ValueError('Unexpected CurseForge source')
        if not receipt['modrinth_version_url'].startswith('https://api.modrinth.com/v2/version/'):
            raise ValueError('Unexpected Modrinth source')
        with jar.open('rb') as f:
            observed_sha256 = hashlib.file_digest(f,'sha256').hexdigest()
            f.seek(0)
            observed_sha512 = hashlib.file_digest(f,'sha512').hexdigest()
        if observed_sha256 != sha or observed_sha512 != receipt.get('modrinth_sha512') or jar.stat().st_size != receipt.get('size_bytes'):
            raise ValueError('Cached bytes differ from pinned or recorded provider digest')
        results.append({'record_id':rid, 'sha256':sha, 'sha512':observed_sha512,
                        'size_bytes':jar.stat().st_size, 'curseforge_url':receipt['source_url'],
                        'modrinth_version_url':receipt['modrinth_version_url'],
                        'modrinth_file_url':receipt['modrinth_file_url']})
    return {'schema':'eog-cross-host-identity/v1','candidates':results,
            'limits':['Local digest comparison and previously recorded provider metadata only; no network re-fetch occurs during this check.',
                      'Matching files do not establish valid loader packaging, selected versions, runtime behavior, or redistribution permissions.',
                      'Existing metadata, packaging and rights concerns remain unchanged.']}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-root',type=Path,required=True)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--write',action='store_true')
    group.add_argument('--check',action='store_true')
    args=parser.parse_args()
    try:
        result=inspect(args.input_root)
        if args.write:
            OUTPUT.write_text(json.dumps(result,sort_keys=True,indent=2)+chr(10),encoding='utf-8',newline=chr(10))
        elif json.loads(OUTPUT.read_text(encoding='utf-8')) != result:
            raise ValueError('Saved evidence differs')
        print('PASS: five exact cross-host artifact digests')
        return 0
    except (ValueError,OSError,KeyError,TypeError) as exc:
        print('ERROR:',exc,file=sys.stderr)
        return 1

if __name__=='__main__':
    raise SystemExit(main())
