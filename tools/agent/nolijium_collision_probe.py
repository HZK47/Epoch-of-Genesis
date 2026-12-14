"""Read exact Nolijium class constant pools by ZIP member identity without extraction.

This specialized probe accepts only the researched SHA-256 via its CLI. It does
not relax the general auditor, execute classes, or establish loader behavior.
"""
from __future__ import annotations
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
import sys
import zipfile
import jar_audit

ROOT = Path(__file__).resolve().parents[2]
RECORD_ID = 'manifest:000772'
EXPECTED_SHA256 = 'ccb2a49a592af42afffb25d7fca6cf4ff9b872694cce24875bef1c45fbdb3086'
DEFAULT_JAR = ROOT / '.cache/mod-research/artifacts' / ('manifest-000772--' + EXPECTED_SHA256 + '.jar')
MAX_CLASSES = 20000
MAX_BYTES = 256 * 1024 * 1024
MAX_EXAMPLES = 20


def inspect(path, expected_sha256):
    path = jar_audit.local_path(path)
    before = path.stat()
    with path.open('rb') as handle:
        digest = hashlib.file_digest(handle, 'sha256').hexdigest()
        if digest != expected_sha256:
            raise ValueError('artifact SHA-256 mismatch')
        handle.seek(0)
        with zipfile.ZipFile(handle) as archive:
            infos = archive.infolist()
            if len(infos) > jar_audit.MAX_ENTRIES:
                raise ValueError('archive entry limit exceeded')
            grouped = defaultdict(list)
            exact = set()
            expanded = 0
            for index, info in enumerate(infos):
                # Reuse every per-entry path, size, encryption, symlink and ratio
                # check; keep global duplicate and expanded-size handling here.
                jar_audit.validate_entries([info])
                if info.filename in exact:
                    raise ValueError('exact duplicate member path')
                exact.add(info.filename)
                expanded += info.file_size
                if expanded > jar_audit.MAX_TOTAL_UNPACKED:
                    raise ValueError('archive expanded-size limit exceeded')
                grouped[info.filename.casefold()].append((index, info))
            collisions = [group for group in grouped.values() if len(group) > 1]
            for group in collisions:
                if any(info.is_dir() or not info.filename.endswith('.class') for _, info in group):
                    raise ValueError('non-class case-collision is not allowed')
            all_classes = [(i, info) for i, info in enumerate(infos) if not info.is_dir() and info.filename.endswith('.class')]
            counts, examples, hashes, errors = Counter(), defaultdict(list), {}, []
            attempted = scanned = byte_total = skipped = 0
            for index, info in all_classes:
                if attempted >= MAX_CLASSES or info.file_size > jar_audit.MAX_CLASS or byte_total + info.file_size > MAX_BYTES:
                    skipped += 1
                    continue
                attempted += 1
                byte_total += info.file_size
                try:
                    data = jar_audit.read_limited(archive, info, jar_audit.MAX_CLASS)
                    hashes[index] = hashlib.sha256(data).hexdigest()
                    values = jar_audit.class_utf8(data)
                    scanned += 1
                    for category, prefixes in jar_audit.SIGNALS.items():
                        matches = sorted({value[:240] for value in values if any(prefix in value for prefix in prefixes)})
                        if matches:
                            counts[category] += 1
                            if len(examples[category]) < MAX_EXAMPLES:
                                examples[category].append({'member_index': index, 'path': info.filename, 'references': matches[:5]})
                except (ValueError, OSError, zipfile.BadZipFile) as exc:
                    errors.append({'member_index': index, 'path': info.filename, 'error': str(exc)})
            groups = [[{'member_index': i, 'path': x.filename, 'sha256': hashes.get(i)} for i, x in group] for group in collisions]
            nested = [x.filename for x in infos if not x.is_dir() and x.filename.endswith('.jar')]
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('artifact changed during inspection')
    return {'schema': 'eog-case-collision-class-probe/v1', 'record_id': RECORD_ID,
            'sha256': digest, 'entries': len(infos), 'expanded_bytes': expanded,
            'class_count': len(all_classes), 'attempted': attempted, 'scanned': scanned,
            'skipped': skipped, 'class_bytes': byte_total, 'errors': errors,
            'class_reference_counts': dict(sorted(counts.items())),
            'class_reference_examples': dict(sorted(examples.items())), 'collision_groups': groups,
            'nested_jars_uninspected': nested,
            'limits': {'classes': MAX_CLASSES, 'class_bytes': MAX_BYTES, 'per_class_bytes': jar_audit.MAX_CLASS,
                       'examples_per_category': MAX_EXAMPLES},
            'limitations': ['Only class constant-pool UTF-8 references were inspected; code was not loaded, decompiled or executed.',
                            'Archive members are read by ZipInfo object, never extracted; case collisions remain unsafe for ambiguous extraction.',
                            'Signals do not prove reachability or compatibility; loader behavior and runtime are unverified.',
                            'Nested archives and non-class resources are not inspected.']}


def main():
    try:
        print(json.dumps(inspect(DEFAULT_JAR, EXPECTED_SHA256), ensure_ascii=True, sort_keys=True, separators=(',', ':')))
        return 0
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
