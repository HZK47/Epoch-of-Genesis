"""Bounded, read-only static inspection of a project-local mod JAR.

This tool never extracts, imports, decompiles, or runs archive contents. Results
are evidence of declarations and bytecode references, not a compatibility test.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, datetime, time
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import struct
import sys
import tomllib
from urllib.parse import urlsplit
import zipfile

ROOT = Path(__file__).resolve().parents[2]
MAX_ARCHIVE = 512 * 1024 * 1024
MAX_ENTRIES = 100_000
MAX_TOTAL_UNPACKED = 2 * 1024 * 1024 * 1024
MAX_RATIO = 1000
MAX_METADATA = 4 * 1024 * 1024
MAX_CLASS = 2 * 1024 * 1024
MAX_MIXIN_CONFIGS = 100
MAX_MIXIN_BYTES = 32 * 1024 * 1024
MAX_CLASSES = 500
HARD_MAX_CLASSES = 20_000
MAX_CLASS_BYTES = 256 * 1024 * 1024
MAX_EVIDENCE_PER_CATEGORY = 20
DUPLICATE_DOCUMENTATION = {'META-INF/LICENSE.txt', 'META-INF/NOTICE.txt'}
METADATA = {'META-INF/neoforge.mods.toml', 'META-INF/mods.toml', 'fabric.mod.json',
            'quilt.mod.json', 'META-INF/MANIFEST.MF'}
# Constant-pool references indicate possible interaction only; they are not
# evidence the referenced method is reached or is incompatible with another mod.
SIGNALS = {
    'mixin': ('org/spongepowered/asm/mixin/', 'org/spongepowered/asm/mixin/injection/'),
    'event_hooks': ('net/neoforged/neoforge/event/', 'net/minecraftforge/event/'),
    'registry_references': ('net/neoforged/neoforge/registries/', 'net/minecraft/core/registries/', 'DeferredRegister', 'RegisterEvent'),
    'networking': ('net/minecraft/network/', 'net/neoforged/neoforge/network/'),
    'world_or_chunk': ('net/minecraft/world/level/', 'net/minecraft/server/level/'),
    'entities': ('net/minecraft/world/entity/',),
    'commands': ('com/mojang/brigadier/', 'net/minecraft/commands/'),
    'client_references': ('net/minecraft/client/',),
    'filesystem_references': ('java/io/File', 'java/nio/file/'),
    'process_references': ('java/lang/Runtime', 'java/lang/ProcessBuilder'),
    'reflection_references': ('java/lang/reflect/', 'java/lang/invoke/MethodHandles'),
}


def local_path(value):
    import artifact_rights
    artifact_rights.assert_named_path_allowed(value)
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT):
        raise ValueError('JAR must be inside the project folder')
    if not path.is_file() or path.suffix.lower() != '.jar':
        raise ValueError('Input must be an existing project-local .jar file')
    if path.stat().st_size > MAX_ARCHIVE:
        raise ValueError('Archive exceeds compressed-size limit')
    return path


def validate_url(value):
    if value is None:
        return None
    p = urlsplit(value)
    if p.scheme not in ('http', 'https') or not p.hostname or p.username or p.password:
        raise ValueError('Source URL must be HTTP(S) without credentials')
    return value


def is_native_bundle(name):
    """Known native bundles are listed, never read, decompressed or extracted."""
    known_native_paths = {
        'libs/ffmpeg-linux-arm64.zip', 'libs/ffmpeg-linux.zip',
        'libs/ffmpeg-macos-arm64.zip', 'libs/ffmpeg-macos.zip',
        'libs/ffmpeg-windows.zip',
        'META-INF/native/libysm-core.so', 'META-INF/native/libysm-core-android.so',
        'META-INF/native/ysm-core.dll',
        'lib/libSuperResolution+linux64+release.so',
        'lib/libSuperResolution+win64+release.dll',
        'lib/libSuperResolutionFSR+linux64+release.so',
        'lib/libSuperResolutionFSR+win64+release.dll',
        'lib/libSuperResolutionFSR4+win64+release.dll',
        'lib/libSuperResolutionNGX+linux64+release.so',
        'lib/libSuperResolutionNGX+win64+release.dll',
        'lib/libSuperResolutionStreamline+win64+release.dll',
        'lib/libSuperResolutionXeSS+win64+release.dll',
        'discord_game_sdk/lib/x86/discord_game_sdk.dll',
        'discord_game_sdk/lib/x86_64/discord_game_sdk.bundle',
        'discord_game_sdk/lib/x86_64/discord_game_sdk.dll',
        'discord_game_sdk/lib/x86_64/discord_game_sdk.dylib',
        'discord_game_sdk/lib/x86_64/discord_game_sdk.so',
        'linux/arm32/org/lwjgl/assimp/libassimp.so',
        'linux/arm32/org/lwjgl/assimp/libdraco.so',
        'linux/arm64/org/lwjgl/assimp/libassimp.so',
        'linux/arm64/org/lwjgl/assimp/libdraco.so',
        'linux/x64/org/lwjgl/assimp/libassimp.so',
        'linux/x64/org/lwjgl/assimp/libdraco.so',
        'macos/arm64/org/lwjgl/assimp/libassimp.dylib',
        'macos/arm64/org/lwjgl/assimp/libdraco.dylib',
        'macos/x64/org/lwjgl/assimp/libassimp.dylib',
        'macos/x64/org/lwjgl/assimp/libdraco.dylib',
        'windows/arm64/org/lwjgl/assimp/assimp.dll',
        'windows/arm64/org/lwjgl/assimp/draco.dll',
        'windows/x64/org/lwjgl/assimp/assimp.dll',
        'windows/x64/org/lwjgl/assimp/draco.dll',
        'windows/x86/org/lwjgl/assimp/assimp.dll',
        'windows/x86/org/lwjgl/assimp/draco.dll',
    }
    return (name.startswith('natives/') and name.endswith('.zip.l4z')) or name in known_native_paths


def is_uninspected_bulk_data(name):
    """List known bulk assets without reading or extracting them."""
    return name in {'mappings/mappings.tiny', 'mappings.tsrg', 'wan_ancient_beasts_logo.png', 'cards.xcf', 'entityjs/parchment/parchment.json',
                    'sites/clancraft_forums/file.bin',
                    'nostalgia/assets/minecraft/sounds/music/menu/menu3.ogg',
                    'respack/assets/minecolonies/sounds.json'} or (name.startswith('musicpack/music/') and name.endswith('.mp3'))


def validate_entries(infos):
    if len(infos) > MAX_ENTRIES:
        raise ValueError('Archive has too many entries')
    total = 0
    names = {}
    for info in infos:
        name = info.filename
        path = PurePosixPath(name)
        if ('\\' in name or '\x00' in name or path.is_absolute() or
                any(part in ('.', '..') for part in name.split('/')) or
                (path.parts and ':' in path.parts[0])):
            raise ValueError('Unsafe archive member path')
        key = name.casefold()
        if key in names and not (name in DUPLICATE_DOCUMENTATION and names[key] == name):
            raise ValueError('Archive has duplicate or case-colliding paths')
        names[key] = name
        mode = (info.external_attr >> 16) & 0xffff
        if stat.S_ISLNK(mode):
            raise ValueError('Archive contains a symbolic link')
        if info.flag_bits & 1:
            raise ValueError('Encrypted entries cannot be inspected')
        total += info.file_size
        if total > MAX_TOTAL_UNPACKED:
            raise ValueError('Archive exceeds total expanded-size limit')
        if info.file_size > MAX_METADATA and not (name.endswith('.class') or name.endswith('.jar') or
                                                   name.startswith(('assets/', 'data/')) or
                                                   is_native_bundle(name) or is_uninspected_bulk_data(name)):
            raise ValueError('Archive member exceeds safe inspection limit')
        if info.file_size > 1024 * 1024 and info.file_size > max(1, info.compress_size) * MAX_RATIO:
            raise ValueError('Archive entry exceeds expansion-ratio limit')
    return total


def duplicate_documentation(infos):
    """Report only the two allowed exact documentation names; no extraction."""
    counts = Counter(info.filename for info in infos if info.filename in DUPLICATE_DOCUMENTATION)
    return {name: count for name, count in sorted(counts.items()) if count > 1}


def read_limited(archive, info, limit):
    if info.file_size > limit:
        raise ValueError('Entry exceeds inspection limit: ' + info.filename)
    with archive.open(info) as handle:
        data = handle.read(limit + 1)
    if len(data) > limit or len(data) != info.file_size:
        raise ValueError('Entry size differs from archive metadata: ' + info.filename)
    return data


def class_utf8(data):
    """Read constant-pool UTF-8 entries only; no class loading or execution."""
    if len(data) < 10 or data[:4] != b'\xca\xfe\xba\xbe':
        raise ValueError('Invalid Java class header')
    count = struct.unpack_from('>H', data, 8)[0]
    offset, index, strings = 10, 1, []
    sizes = {3: 4, 4: 4, 5: 8, 6: 8, 7: 2, 8: 2, 9: 4, 10: 4,
             11: 4, 12: 4, 15: 3, 16: 2, 17: 4, 18: 4, 19: 2, 20: 2}
    while index < count:
        if offset >= len(data):
            raise ValueError('Truncated constant pool')
        tag = data[offset]
        offset += 1
        if tag == 1:
            if offset + 2 > len(data):
                raise ValueError('Truncated constant-pool text length')
            length = struct.unpack_from('>H', data, offset)[0]
            offset += 2
            if offset + length > len(data):
                raise ValueError('Truncated constant-pool text')
            strings.append(data[offset:offset + length].decode('utf-8', errors='replace'))
            offset += length
        else:
            if tag not in sizes or offset + sizes[tag] > len(data):
                raise ValueError('Unsupported or truncated constant-pool entry')
            offset += sizes[tag]
            if tag in (5, 6):
                index += 1
        index += 1
    return strings


def inspect(path, source_url=None, record_id=None, max_classes=None):
    class_limit = MAX_CLASSES if max_classes is None else max_classes
    if isinstance(class_limit, bool) or not isinstance(class_limit, int) or not 1 <= class_limit <= HARD_MAX_CLASSES:
        raise ValueError(f'Class scan limit must be an integer between 1 and {HARD_MAX_CLASSES}')
    path = local_path(path)
    validate_url(source_url)
    before = path.stat()
    digest = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            digest.update(chunk)
    # A renamed file can match a held catalog/backlog hash even when its path does not.
    import artifact_rights
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({'record_id': record_id or 'manifest:000000', 'sha256': digest.hexdigest()}, policy)
    findings, errors, counters, indicators = {}, [], Counter(), defaultdict(list)
    scanned, attempted, skipped, class_bytes, mixin_bytes, mixin_attempted = 0, 0, 0, 0, 0, 0
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist()
        unpacked = validate_entries(infos)
        for info in sorted(infos, key=lambda item: item.filename):
            name = info.filename
            if info.is_dir():
                continue
            if name in METADATA:
                try:
                    content = read_limited(archive, info, MAX_METADATA)
                    if name.endswith('.toml'):
                        findings[name] = tomllib.loads(content.decode('utf-8-sig'))
                    elif name.endswith('.json'):
                        findings[name] = json.loads(content.decode('utf-8-sig'))
                    else:
                        findings[name] = content.decode('utf-8', errors='replace')
                except (ValueError, UnicodeError, zipfile.BadZipFile, RecursionError) as exc:
                    errors.append({'entry': name, 'error': str(exc)})
            if name.endswith('.mixins.json') or name.endswith('.mixin.json'):
                counters['mixin_config_files'] += 1
                if mixin_attempted >= MAX_MIXIN_CONFIGS or mixin_bytes + info.file_size > MAX_MIXIN_BYTES:
                    counters['mixin_configs_skipped_due_to_limits'] += 1
                    continue
                mixin_bytes += info.file_size
                mixin_attempted += 1
                try:
                    cfg = json.loads(read_limited(archive, info, MAX_METADATA).decode('utf-8-sig'))
                    indicators['mixin_configs'].append({'path': name, 'config': cfg})
                except (ValueError, UnicodeError, zipfile.BadZipFile, RecursionError) as exc:
                    errors.append({'entry': name, 'error': str(exc)})
            if name.startswith('META-INF/services/'):
                indicators['services'].append(name)
            if 'accesstransformer' in name.casefold() or name.endswith('.accesswidener'):
                indicators['access_transformers_or_wideners'].append(name)
            if name.endswith('.jar'):
                indicators['nested_archives'].append(name)
            if is_native_bundle(name):
                indicators['uninspected_native_bundles'].append(name)
            if is_uninspected_bulk_data(name):
                indicators['uninspected_bulk_data'].append(name)
            if name.startswith('assets/'):
                counters['asset_files'] += 1
            if name.startswith('data/'):
                counters['data_files'] += 1
                parts = name.split('/')
                if len(parts) > 3:
                    counters['data_category:' + parts[2]] += 1
            if name.endswith('.class'):
                counters['class_files'] += 1
                if (attempted >= class_limit or info.file_size > MAX_CLASS or
                        class_bytes + info.file_size > MAX_CLASS_BYTES):
                    skipped += 1
                    continue
                attempted += 1
                class_bytes += info.file_size
                try:
                    values = class_utf8(read_limited(archive, info, MAX_CLASS))
                    scanned += 1
                    for category, prefixes in SIGNALS.items():
                        matches = sorted({value[:240] for value in values if any(p in value for p in prefixes)})
                        if matches:
                            counters['bytecode_classes:' + category] += 1
                            if len(indicators['bytecode:' + category]) < MAX_EVIDENCE_PER_CATEGORY:
                                indicators['bytecode:' + category].append({'class': name, 'references': matches[:5]})
                except (ValueError, zipfile.BadZipFile) as exc:
                    errors.append({'entry': name, 'error': str(exc)})
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('JAR changed during inspection; retry with a stable artifact')
    return {
        'schema': 'eog-static-jar-audit/v1',
        'artifact': {'path': path.relative_to(ROOT).as_posix(), 'size_bytes': path.stat().st_size,
                     'sha256': digest.hexdigest(), 'source_url_supplied': source_url,
                     'record_id_supplied': record_id},
        'archive': {'entries': len(infos), 'declared_uncompressed_bytes': unpacked,
                    'duplicate_documentation_entries': duplicate_documentation(infos)},
        'loader_metadata': findings, 'counts': dict(sorted(counters.items())),
        'indicators': dict(sorted(indicators.items())), 'errors': errors,
        'class_scan': {'attempted': attempted, 'scanned': scanned, 'skipped_due_to_limits': skipped,
                       'order': 'lexicographic archive path', 'max_classes': class_limit,
                       'class_bytes_attempted': class_bytes, 'max_class_bytes': MAX_CLASS_BYTES},
        'limitations': [
            'Static inspection only; no code was run and compatibility or runtime behavior was not verified.',
            'Supplied source URL and record ID are not independently authenticated or matched to this artifact.',
            'Dependencies are archive declarations, not resolved or tested compatibility.',
            'Bytecode categories are bounded lexical constant-pool clues; references need not be reachable or incompatible.',
            'Only bounded sets of class files and mixin configurations are inspected; nested archives are not traversed.',
            'Resource counts are archive entries, not a complete runtime registry.',
            'Listed native bundles and bulk mapping, sound metadata, or music data are not read, decompressed, or inspected.',
            'Repeated exact META-INF/LICENSE.txt or META-INF/NOTICE.txt paths are reported but not read; ZIP readers may handle duplicates differently.',
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('jar', help='Project-local JAR to inspect')
    parser.add_argument('--source-url', help='User-supplied provenance URL (not independently verified)')
    parser.add_argument('--record-id', help='User-supplied research row ID (not independently matched)')
    parser.add_argument('--max-classes', type=int, default=None,
                        help=f'Maximum attempted class files (default {MAX_CLASSES}, hard ceiling {HARD_MAX_CLASSES})')
    args = parser.parse_args()
    try:
        result = inspect(args.jar, args.source_url, args.record_id, args.max_classes)
    except (OSError, ValueError, zipfile.BadZipFile, NotImplementedError) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        return 1
    def encode_extra(value):
        if isinstance(value, (date, datetime, time)):
            return value.isoformat()
        raise TypeError('Unsupported metadata type')
    print(json.dumps(result, ensure_ascii=True, sort_keys=True, separators=(',', ':'), default=encode_extra))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
