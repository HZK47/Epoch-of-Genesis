"""Reproduce bounded static anchors in the cached Copycats+ candidate.

This does not load, execute, decompile or distribute mod classes. The upstream
fix author describes a conditional lifecycle concern; these anchors do not
establish reachability, saved-data loss, or any runtime behavior.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

SHA = 'eab9c71e0cc133c38f1063fc9c892599207240a1f0559ce1e3ecddc4ad7aa759'
RID = 'manifest:000153'
PACKAGE = 'com.copycatsplus.copycats.foundation.copycat.multistate.'
CLASSES = ('MaterialItemStorage', 'MultiStateCopycatBlockEntity')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def method(text, signature):
    marker = re.escape(signature)
    found = re.search(r'(?ms)^  ' + marker + r'\s*$\n(.*?)(?=^  (?:public|private|protected) |^})', text)
    if found is None:
        raise ValueError('Missing bytecode method: ' + signature)
    return found.group(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-root', type=Path, required=True)
    args = parser.parse_args()
    root = args.project_root.resolve(strict=True)
    sys.path.insert(0, str(root / 'tools/agent'))
    import artifact_rights
    import jar_audit

    rows = [json.loads(line) for line in (root / 'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines() if line]
    matches = [r for r in rows if r['record_id'] == RID and r['sha256'] == SHA]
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
    class_hashes = {}
    with zipfile.ZipFile(archive) as z:
        jar_audit.validate_entries(z.infolist())
        for cls in CLASSES:
            name = (PACKAGE + cls).replace('.', '/') + '.class'
            info = z.getinfo(name)
            class_hashes[name] = hashlib.sha256(jar_audit.read_limited(z, info, jar_audit.MAX_CLASS)).hexdigest()
    javap = shutil.which('javap')
    if not javap:
        raise ValueError('Java JDK javap not found on PATH')
    output = {}
    for cls in CLASSES:
        result = subprocess.run([javap, '-classpath', str(archive), '-p', '-c', PACKAGE + cls],
                                capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20, check=True)
        if len(result.stdout) > 2_000_000:
            raise ValueError('javap output exceeds limit')
        output[cls] = result.stdout
    storage = output['MaterialItemStorage']
    entity = output['MultiStateCopycatBlockEntity']
    getter = method(storage, 'public com.copycatsplus.copycats.foundation.copycat.multistate.MaterialItemStorage$MaterialItem getMaterialItem(java.lang.String);')
    fallback = method(storage, 'private static com.copycatsplus.copycats.foundation.copycat.multistate.MaterialItemStorage$MaterialItem lambda$getMaterialItem$0(java.lang.String);')
    clear = method(storage, 'public void clear();')
    invalidate = method(entity, 'public void invalidate();')
    anchors = {
        'storage_mentions_concurrent_hash_map': 'class java/util/concurrent/ConcurrentHashMap' in storage,
        'getter_calls_compute_if_absent': 'java/util/Map.computeIfAbsent:' in getter,
        'fallback_mentions_copycat_base_and_empty_item': 'AllBlocks.COPYCAT_BASE:' in fallback and 'ItemStack.EMPTY:' in fallback,
        'clear_calls_map_clear': 'java/util/Map.clear:' in clear,
        'invalidate_calls_super_and_storage_clear': ('SmartBlockEntity.invalidate:' in invalidate and 'MaterialItemStorage.clear:' in invalidate and invalidate.index('SmartBlockEntity.invalidate:') < invalidate.index('MaterialItemStorage.clear:')),
    }
    if not all(anchors.values()):
        raise ValueError('Expected bytecode anchors absent: ' + json.dumps(anchors))
    after = archive.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or digest(archive) != SHA:
        raise ValueError('Archive changed during inspection')
    print(json.dumps({'record_id': RID, 'candidate_version': candidate['version'], 'sha256': SHA,
                      'source_url': candidate['source_url'], 'class_sha256': class_hashes,
                      'anchors': anchors, 'scope': 'Static bytecode markers only; actual loader lifecycle, NBT reload, data loss and runtime are unverified.'}, indent=2))


if __name__ == '__main__':
    main()
