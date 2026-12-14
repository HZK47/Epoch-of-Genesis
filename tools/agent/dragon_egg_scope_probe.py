"""Check static Ender Dragon mixin anchors in a rights-permitted cached JAR.

No mod class is loaded or executed. The anchors do not establish mixin
application, gameplay behavior, or support for other dragon types.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

RID = 'manifest:000672'
SHA = 'd70d9560783e2aa30945185e543c793f890c642e4268c6c2116102a26b73d6bf'
CLASS = 'com.darkere.moredragoneggs.mixin.DragonEggMixin'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', type=Path, required=True)
    args = parser.parse_args()
    root = args.project_root.resolve(strict=True)
    sys.path.insert(0, str(root / 'tools/agent'))
    import artifact_rights
    import jar_audit
    rows = [json.loads(line) for line in (root / 'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines() if line]
    matches = [row for row in rows if row['record_id'] == RID and row['sha256'] == SHA]
    if len(matches) != 1:
        raise ValueError('Expected exactly one catalog candidate')
    candidate = matches[0]
    artifact_rights.assert_allowed(candidate, artifact_rights.load_policy_with_backlog(rows))
    archive = (root / candidate['path']).resolve(strict=True)
    if not archive.is_relative_to((root / '.cache/mod-research/artifacts').resolve(strict=True)):
        raise ValueError('Artifact is outside project cache')
    before = archive.stat()
    if before.st_size > jar_audit.MAX_ARCHIVE or digest(archive) != SHA:
        raise ValueError('Archive too large or SHA-256 mismatch')
    name = CLASS.replace('.', '/') + '.class'
    with zipfile.ZipFile(archive) as z:
        jar_audit.validate_entries(z.infolist())
        class_sha = hashlib.sha256(jar_audit.read_limited(z, z.getinfo(name), jar_audit.MAX_CLASS)).hexdigest()
    javap = shutil.which('javap')
    if not javap:
        raise ValueError('Java JDK javap not found on PATH')
    result = subprocess.run([javap, '-classpath', str(archive), '-p', '-c', '-v', CLASS], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20, check=True)
    if len(result.stdout) > 300_000:
        raise ValueError('javap output exceeds limit')
    output = result.stdout
    anchors = {
        'mixin_targets_end_dragon_fight': 'value=[class Lnet/minecraft/world/level/dimension/end/EndDragonFight;]' in output,
        'injection_names_ender_dragon_killed': 'method=["setDragonKilled(Lnet/minecraft/world/entity/boss/enderdragon/EnderDragon;)V"]' in output,
        'method_references_vanilla_dragon_egg': 'net/minecraft/world/level/block/Blocks.DRAGON_EGG:' in output,
        'method_references_server_block_update': 'net/minecraft/server/level/ServerLevel.setBlockAndUpdate:' in output,
    }
    if not all(anchors.values()):
        raise ValueError('Expected bytecode anchors absent: ' + json.dumps(anchors))
    after = archive.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or digest(archive) != SHA:
        raise ValueError('Archive changed during inspection')
    print(json.dumps({'record_id': RID, 'candidate_version': candidate['version'], 'sha256': SHA,
                      'source_url': candidate['source_url'], 'class_sha256': class_sha,
                      'anchors': anchors, 'scope': 'Static candidate markers only; other dragon types, loader application and runtime remain unverified.'}, indent=2))


if __name__ == '__main__':
    main()
