"""Bounded, rights-gated comparison of unselected Typewriter 1.2 variants."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import artifact_rights
import jar_audit

ROOT = Path(__file__).resolve().parents[2]
RECORD = 'manifest:000920'
JAR_SHA = 'a66a3e25d4f9029eb4d9c044bba5718e0aa1b35269e7ece308f509143385150e'
ZIP_SHA = 'b730e9b4c690a8d325042bee6de766a7db9bc0ee28d46f8c81ef3d591ff9235e'
OUT = ROOT / 'docs/research/daycounter-datapack-evidence.json'
MAX_FILE = 2 * 1024 * 1024
MAX_ENTRIES = 2000
MAX_TOTAL = 16 * 1024 * 1024
MAX_MEMBER = 1024 * 1024


def digest(data):
    return hashlib.sha256(data).hexdigest()


def policy_for(root):
    artifact_rights.POLICY_PATH = root / 'docs/research/artifact-rights-hold.json'
    artifact_rights.CATALOG_PATH = root / 'docs/research/artifact-catalog.jsonl'
    artifact_rights.BACKLOG_PATH = root / 'docs/research/artifact-acquisition-backlog.jsonl'
    return artifact_rights.load_current_policy()


def archive_members(root, sha, suffix, policy):
    path = root / '.cache/mod-research/artifacts' / ('manifest-000920--' + sha + suffix)
    artifact_rights.assert_named_path_allowed(path, policy)
    artifact_rights.assert_allowed({'record_id': RECORD, 'sha256': sha}, policy)
    cache = (root / '.cache/mod-research/artifacts').resolve(strict=True)
    path = path.resolve(strict=True)
    if not cache.is_relative_to(root) or path.parent != cache or path.stat().st_size > MAX_FILE:
        raise ValueError('artifact outside cache or exceeds size limit')
    data = path.read_bytes()
    if len(data) > MAX_FILE or digest(data) != sha:
        raise ValueError('artifact digest or size mismatch')
    artifact_rights.assert_allowed({'record_id': RECORD, 'sha256': digest(data)}, policy)
    import io
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        infos = archive.infolist()
        if len(infos) > MAX_ENTRIES:
            raise ValueError('entry limit exceeded')
        if jar_audit.validate_entries(infos) > MAX_TOTAL:
            raise ValueError('expanded limit exceeded')
        members = {}
        for info in infos:
            if not info.is_dir():
                if info.filename in members:
                    raise ValueError('duplicate file')
                members[info.filename] = jar_audit.read_limited(archive, info, MAX_MEMBER)
    return members


def compare(jar, pack):
    common = set(jar) & set(pack)
    same = sorted(name for name in common if jar[name] == pack[name])
    changed = sorted(name for name in common if jar[name] != pack[name])
    functions = sorted(name for name in common if name.endswith('.mcfunction'))
    paths = ['pack.mcmeta',
             '1.21-above/data/minecraft/tags/function/load.json',
             '1.21-above/data/minecraft/tags/function/tick.json',
             '1.21-above/data/vanilla_refresh/function/day_counter/load.mcfunction',
             '1.21-above/data/vanilla_refresh/function/day_counter/tick.mcfunction']
    return {
        'schema': 'eog-daycounter-datapack-comparison/v1',
        'record_id': RECORD,
        'mod_jar_sha256': JAR_SHA,
        'datapack_zip_sha256': ZIP_SHA,
        'datapack_provider_version': 'https://api.modrinth.com/v2/version/bnFmuIDZ',
        'datapack_source': 'https://cdn.modrinth.com/data/j6YEKDZd/versions/bnFmuIDZ/vr_typewriter_daycounter_v1.2.zip',
        'counts': {'jar_files': len(jar), 'datapack_files': len(pack),
                   'common_files': len(common), 'common_identical': len(same),
                   'common_different': len(changed), 'common_functions': len(functions),
                   'common_functions_identical': sum(jar[n] == pack[n] for n in functions)},
        'jar_only': sorted(set(jar) - set(pack)),
        'datapack_only': sorted(set(pack) - set(jar)),
        'different_common_paths': changed,
        'selected_paths': {p: {'jar_sha256': digest(jar[p]) if p in jar else None,
                               'datapack_sha256': digest(pack[p]) if p in pack else None}
                           for p in paths},
        'limitations': [
            'Static byte comparison only; neither artifact was installed or run.',
            'The separately published datapack ZIP is not a NeoForge mod JAR and is not selected for the pack.',
            'Byte equality for common files does not establish runtime behavior, load order, or compatibility.',
            'Creator terms must be reviewed for the intended use and distribution.'
        ],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--input-root', required=True, type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--write', action='store_true')
    group.add_argument('--check', action='store_true')
    args = parser.parse_args()
    root = args.input_root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / '.git').exists():
        raise ValueError('input root must contain this checkout and have git metadata')
    policy = policy_for(root)
    jar = archive_members(root, JAR_SHA, '.jar', policy)
    pack = archive_members(root, ZIP_SHA, '.zip', policy)
    rendered = json.dumps(compare(jar, pack), indent=2, ensure_ascii=False) + '\n'
    if args.write:
        OUT.write_text(rendered, encoding='utf-8')
    elif OUT.read_text(encoding='utf-8') != rendered:
        raise ValueError('recorded comparison differs')
    print('datapack comparison', 'written' if args.write else 'verified')


if __name__ == '__main__':
    main()
