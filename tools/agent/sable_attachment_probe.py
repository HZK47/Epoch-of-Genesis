"""Reproduce static Sable chunk-attachment save/load bytecode anchors.

No mod class is loaded or executed. The anchors do not prove actual data loss,
selected versions, attachment usage, or runtime reachability.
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

RID = 'manifest:001343'
SHA = '9c199157843bf953a47dff625fc5bb41c01a90538d35ad18e6996bbcb8a617c2'
CLASSES = ('dev.ryanhcode.sable.sublevel.plot.ServerLevelPlot', 'dev.ryanhcode.sable.neoforge.platform.SablePlotPlatformImpl')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def method(text, signature):
    found = re.findall(r'(?ms)^  ' + re.escape(signature) + r'\s*\n(.*?)(?=^  (?:public|private|protected) |\Z)', text)
    if len(found) != 1:
        raise ValueError('Missing or ambiguous bytecode method: ' + signature)
    return found[0]


def local_at(block, slot, name, offset):
    pattern = r'^\s*(\d+)\s+(\d+)\s+' + str(slot) + r'\s+' + re.escape(name) + r'\s+Lnet/minecraft/nbt/CompoundTag;\s*$'
    return any(int(m.group(1)) <= offset < int(m.group(1)) + int(m.group(2)) for m in re.finditer(pattern, block, re.M))


def call_prefix(block, marker):
    lines = block.splitlines()
    indices = [i for i, line in enumerate(lines) if marker in line and 'invokeinterface' in line]
    if len(indices) != 1:
        raise ValueError('Missing or ambiguous call: ' + marker)
    i = indices[0]
    offset = int(re.match(r'\s*(\d+):', lines[i]).group(1))
    instructions = [line.strip() for line in lines[:i] if re.match(r'\s*\d+:', line)]
    return offset, instructions[-5:]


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
    class_hashes = {}
    with zipfile.ZipFile(archive) as z:
        jar_audit.validate_entries(z.infolist())
        for cls in CLASSES:
            name = cls.replace('.', '/') + '.class'
            class_hashes[name] = hashlib.sha256(jar_audit.read_limited(z, z.getinfo(name), jar_audit.MAX_CLASS)).hexdigest()
    javap = shutil.which('javap')
    if not javap:
        raise ValueError('Java JDK javap not found on PATH')
    outputs = []
    for cls in CLASSES:
        result = subprocess.run([javap, '-classpath', str(archive), '-p', '-c', '-l', cls], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20, check=True)
        if len(result.stdout) > 1_000_000:
            raise ValueError('javap output exceeds limit')
        outputs.append(result.stdout)
    plot, platform = outputs
    save = method(plot, 'public net.minecraft.nbt.CompoundTag save();')
    load = method(plot, 'public void load(net.minecraft.nbt.CompoundTag);')
    write = method(platform, 'public void writeChunkAttachments(net.minecraft.nbt.CompoundTag, net.minecraft.core.RegistryAccess, net.minecraft.world.level.chunk.LevelChunk);')
    read = method(platform, 'public void readChunkAttachments(net.minecraft.nbt.CompoundTag, net.minecraft.core.RegistryAccess, net.minecraft.world.level.chunk.LevelChunk);')
    save_offset, save_prefix = call_prefix(save, 'SablePlotPlatform.writeChunkAttachments:')
    load_offset, load_prefix = call_prefix(load, 'SablePlotPlatform.readChunkAttachments:')
    anchors = {
        'save_passes_root_tag_slot_1': len(save_prefix) == 5 and 'aload_1' in save_prefix[1] and local_at(save, 1, 'tag', save_offset),
        'save_has_distinct_chunk_tag_slot_9': local_at(save, 9, 'chunkTag', save_offset),
        'save_allocates_root_and_chunk_tags_separately': bool(re.search(r'new[^\n]*CompoundTag\n\s*\d+:\s+dup\n\s*\d+:\s+invokespecial[^\n]*CompoundTag.*\n\s*\d+:\s+astore_1\b', save)) and bool(re.search(r'new[^\n]*CompoundTag\n\s*\d+:\s+dup\n\s*\d+:\s+invokespecial[^\n]*CompoundTag.*\n\s*\d+:\s+astore\s+9\b', save)),
        'load_passes_chunk_tag_slot_15': len(load_prefix) == 5 and re.search(r'\baload\s+15\b', load_prefix[1]) is not None and local_at(load, 15, 'chunkTag', load_offset),
        'platform_writes_attachments_key': all(x in write for x in ('LevelChunk.writeAttachmentsToNBT:', 'String neoforge:attachments', 'CompoundTag.put:')),
        'platform_reads_attachments_key': all(x in read for x in ('String neoforge:attachments', 'CompoundTag.getCompound:', 'LevelChunk.readAttachmentsFromNBT:')),
    }
    if not all(anchors.values()):
        raise ValueError('Expected bytecode anchors absent: ' + json.dumps(anchors))
    after = archive.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns) or digest(archive) != SHA:
        raise ValueError('Archive changed during inspection')
    print(json.dumps({'record_id': RID, 'candidate_version': candidate['version'], 'sha256': SHA,
                      'source_url': candidate['source_url'], 'class_sha256': class_hashes,
                      'save_call_offset': save_offset, 'load_call_offset': load_offset, 'anchors': anchors,
                      'scope': 'Static candidate bytecode and debug-variable anchors only; runtime reachability, overrides, actual attachments and data loss remain unverified.'}, indent=2))


if __name__ == '__main__':
    main()
