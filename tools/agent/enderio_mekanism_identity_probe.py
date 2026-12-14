"""Verify the exact Ender IO and Mekanism candidate metadata without running mods."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import tomllib
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import artifact_rights

EXPECTED = {
    'manifest:000160': '004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43',
    'manifest:001017': '1f6131db148b9bff5faa2c8678bcea0f5e8a097557d65119df7ced8db090856d',
}
NESTED = 'META-INF/jarjar/com.enderio.enderio-modded-conduits-8.2.14-beta.jar'
NESTED_SHA = '93e11c7d10289a0548df6fb0e9d8506de6c66c9c47b9b9c89bf50fb95aa51cac'
TOML = 'META-INF/neoforge.mods.toml'

def entry(z, name, limit):
    matches = [i for i in z.infolist() if i.filename == name]
    if len(matches) != 1 or matches[0].file_size > limit:
        raise ValueError('missing, duplicated or oversized archive entry: ' + name)
    return z.read(matches[0])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--input-root', type=Path, default=Path(__file__).resolve().parents[2])
    args = ap.parse_args()
    root = args.input_root.resolve()
    artifact_rights.POLICY_PATH = root / 'docs/research/artifact-rights-hold.json'
    rows = [json.loads(line) for line in (root/'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines()]
    backlog = [json.loads(line) for line in (root/'docs/research/artifact-acquisition-backlog.jsonl').read_text(encoding='utf-8').splitlines()]
    policy = artifact_rights.load_policy(rows + [r for r in backlog if r.get('record_id') and r.get('sha256')])
    chosen = {}
    for rid, sha in EXPECTED.items():
        matching = [r for r in rows if r.get('record_id') == rid and r.get('sha256') == sha]
        if len(matching) != 1: raise ValueError('missing or ambiguous exact candidate: ' + rid)
        candidate = matching[0]
        artifact_rights.assert_allowed(candidate, policy)
        path = (root / candidate['path']).resolve()
        if not path.is_relative_to(root): raise ValueError('candidate path outside root')
        if path.stat().st_size > 32 * 1024 * 1024: raise ValueError('candidate too large: ' + rid)
        content = path.read_bytes()
        if len(content) > 32 * 1024 * 1024 or hashlib.sha256(content).hexdigest() != sha:
            raise ValueError('candidate size/hash mismatch: ' + rid)
        chosen[rid] = content
    with zipfile.ZipFile(io.BytesIO(chosen['manifest:000160'])) as z:
        mek = tomllib.loads(entry(z, TOML, 256000).decode('utf-8'))
    with zipfile.ZipFile(io.BytesIO(chosen['manifest:001017'])) as z:
        nested = entry(z, NESTED, 8 * 1024 * 1024)
    if hashlib.sha256(nested).hexdigest() != NESTED_SHA: raise ValueError('nested digest mismatch')
    artifact_rights.assert_allowed({'record_id': 'manifest:001017', 'sha256': NESTED_SHA}, policy)
    with zipfile.ZipFile(io.BytesIO(nested)) as z:
        eio = tomllib.loads(entry(z, TOML, 256000).decode('utf-8'))
    rules = [d for d in mek['dependencies']['mekanism'] if d['modId'] == 'enderio_conduits_modded']
    mods = eio['mods']
    if len(rules) != 1 or len(mods) != 1: raise ValueError('unexpected metadata structure')
    rule, mod = rules[0], mods[0]
    assert rule['type'] == 'incompatible' and rule['versionRange'] == '[,6.0.24.351-nightly+d8261275]'
    assert mod['modId'] == 'enderio_modded_conduits' and mod['version'] == '8.2.14-beta'
    assert rule['modId'] != mod['modId']
    print(json.dumps({'mekanism_sha256':EXPECTED['manifest:000160'], 'enderio_parent_sha256':EXPECTED['manifest:001017'], 'enderio_nested_sha256':NESTED_SHA, 'mekanism_rule':rule, 'enderio_nested_mod_id':mod['modId'], 'enderio_nested_version':mod['version'], 'literal_ids_equal':False}, indent=2))
if __name__ == '__main__': main()
