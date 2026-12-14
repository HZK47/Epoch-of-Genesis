"""Reproduce bounded static evidence for one unselected Kotlin for Forge release.

No archive is extracted or loaded as code. Outer and nested content hashes are
checked against the project rights policy before their archive contents are read.
"""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import sys
import tomllib
import zipfile
import artifact_rights
import jar_audit

ROOT = Path(__file__).resolve().parents[2]
RECORD_ID = 'manifest:001306'
OUTER_SHA = '1aa52c3e992d8ee4d1b9e9bdb0c62bf7ad03845195136d63f312ade6f30809de'
SOURCE = 'https://api.modrinth.com/maven/maven/modrinth/ordsPcFz/9ZlVvei8/ordsPcFz-9ZlVvei8.jar'
JAR = '.cache/mod-research/artifacts/manifest-001306--' + OUTER_SHA + '.jar'
EVIDENCE = ROOT / 'docs/research/inspections/kff-combined-static-evidence-20261214.json'
COMPONENTS = {
    'META-INF/jarjar/kotlin-reflect-2.4.21.jar': '7c9e8bda3cafa85b65692065acd22578b2843292b4e4baa8361bdc9175746e88',
    'META-INF/jarjar/kotlin-stdlib-2.4.21.jar': 'bd8250210584cb659847dce9cda660f8e9906e5def7fbebcea93dc6dcb6a88a3',
    'META-INF/jarjar/kotlin-stdlib-jdk7-2.4.21.jar': '6fce867d4c24c92a8b64c966317d3ac1d4b787a00e1aa6d2b76b1cedd3a0c082',
    'META-INF/jarjar/kotlin-stdlib-jdk8-2.4.21.jar': 'eb83cbc07ee68fcd5f229b2ed1d66c7a0175c56ac1dca1457cce4b1702004259',
    'META-INF/jarjar/kotlinx-coroutines-core-jvm-1.11.0.jar': 'd1d75aa01dffbb4d1c520e67e4c4e7f5f6174718e7cb4632412503f2f0e604fa',
    'META-INF/jarjar/kotlinx-coroutines-jdk8-1.11.0.jar': '1238f179da55360725ec49b887225317f31ae89bd29b652cbe139ff59f5d45cb',
    'META-INF/jarjar/kotlinx-serialization-core-jvm-1.13.0.jar': 'db2eb98f585a408970ce726af9dfbaccbdfe5df498ccd9dba9918d208974302d',
    'META-INF/jarjar/kotlinx-serialization-json-jvm-1.13.0.jar': '389b0dd9b4b952db889c160a2478b1cbe54680804f5315756108389dbe9df251',
    'META-INF/jarjar/thedarkcolour.kfflang-5.13.0.jar': '50437e4a4f83b2723e46adcfa1beb99a67207bf053099a728376886b40365d80',
    'META-INF/jarjar/thedarkcolour.kfflib-5.13.0.jar': '446936d38f43d4ef9e35630a9430e537ba1a4f5d352f6148dc8f1a232aae2276',
    'META-INF/jarjar/thedarkcolour.kffmod-5.13.0.jar': '8b92f4926d7015d47ed7a0ac15551ee18b82e7866b8f5998d7bb2bafe97809c2',
}
MAX_OUTER = 128 * 1024 * 1024
MAX_NESTED = 8 * 1024 * 1024
MAX_TOTAL_NESTED = 16 * 1024 * 1024
MAX_TOTAL_CLASS_BYTES = 64 * 1024 * 1024
MAX_TOTAL_CLASSES = 10000
MAX_META = 128 * 1024
MAX_CLASS = 2 * 1024 * 1024
MAX_CLASSES = 5000
SIGNALS = {'neoforge': 'net/neoforged', 'forge': 'net/minecraftforge',
           'kotlin': 'kotlin/', 'loader': 'ModFile', 'service': 'ServiceLoader',
           'minecraft': 'net/minecraft/'}


def inspect(path, policy):
    artifact_rights.assert_allowed({'record_id': RECORD_ID, 'sha256': OUTER_SHA}, policy)
    if not path.is_file() or path.stat().st_size > MAX_OUTER:
        raise ValueError('outer candidate unavailable or exceeds size limit')
    with path.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != OUTER_SHA:
            raise ValueError('outer SHA-256 mismatch')
    report = {'schema': 'eog-kff-combined-static/v1', 'record_id': RECORD_ID,
              'source_url': SOURCE, 'outer_sha256': OUTER_SHA, 'components': [],
              'scope': 'Exact unselected outer wrapper and all 11 pinned direct nested components; static bytecode signals and class-file versions only. Dependency selection, multi-release loading, loader behavior and runtime remain unverified.'}
    class_paths = defaultdict(list)
    nested_bytes = class_bytes = total_classes = 0
    with zipfile.ZipFile(path) as outer:
        infos = outer.infolist(); jar_audit.validate_entries(infos)
        report['outer_entries'] = len(infos)
        report['outer_has_neoforge_metadata'] = 'META-INF/neoforge.mods.toml' in outer.namelist()
        report['outer_manifest'] = jar_audit.read_limited(outer, outer.getinfo('META-INF/MANIFEST.MF'), MAX_META).decode('utf-8')
        meta = json.loads(jar_audit.read_limited(outer, outer.getinfo('META-INF/jarjar/metadata.json'), MAX_META))
        declarations = meta['jars']
        paths = [x['path'] for x in declarations]
        if len(paths) != len(set(paths)) or set(COMPONENTS) != set(paths):
            raise ValueError('unexpected nested declarations')
        by_path = {x['path']: x for x in declarations}
        report['declared_nested_count'] = len(paths)
        for name, digest in sorted(COMPONENTS.items()):
            info = outer.getinfo(name)
            nested_bytes += info.file_size
            if nested_bytes > MAX_TOTAL_NESTED: raise ValueError('aggregate nested byte limit exceeded')
            raw = jar_audit.read_limited(outer, info, MAX_NESTED)
            actual = hashlib.sha256(raw).hexdigest()
            if actual != digest: raise ValueError('nested SHA-256 mismatch')
            artifact_rights.assert_allowed({'record_id': RECORD_ID, 'sha256': actual}, policy)
            with zipfile.ZipFile(io.BytesIO(raw)) as nested:
                nested_infos = nested.infolist(); jar_audit.validate_entries(nested_infos)
                classes = sorted((i for i in nested_infos if i.filename.endswith('.class') and not i.is_dir()), key=lambda i: i.filename)
                if len(classes) > MAX_CLASSES: raise ValueError('nested class count exceeds limit')
                total_classes += len(classes)
                if total_classes > MAX_TOTAL_CLASSES: raise ValueError('aggregate class count exceeds limit')
                counts, majors = Counter(), Counter()
                for class_info in classes:
                    class_bytes += class_info.file_size
                    if class_bytes > MAX_TOTAL_CLASS_BYTES: raise ValueError('aggregate class byte limit exceeded')
                    data = jar_audit.read_limited(nested, class_info, MAX_CLASS)
                    entries = jar_audit.class_utf8(data)
                    release = re.match(r'META-INF/versions/(\d+)/', class_info.filename)
                    key = (release.group(1) if release else 'base', struct.unpack_from('>H', data, 6)[0])
                    majors[key] += 1
                    class_paths[class_info.filename].append(name)
                    for label, needle in SIGNALS.items():
                        if any(needle in entry for entry in entries): counts[label] += 1
                component = {'path': name, 'sha256': actual, 'zip_entries': len(nested_infos),
                             'classes_scanned': len(classes), 'constant_pool_signal_class_counts': dict(sorted(counts.items())),
                             'class_major_versions': [{'version_directory': k[0], 'major': k[1], 'classes': v} for k, v in sorted(majors.items())]}
                declaration = by_path[name]
                for field in ('identifier', 'version'):
                    if field in declaration: component['declared_' + field] = declaration[field]
                if 'META-INF/MANIFEST.MF' in nested.namelist():
                    manifest = jar_audit.read_limited(nested, nested.getinfo('META-INF/MANIFEST.MF'), MAX_META).decode('utf-8')
                    component['manifest'] = manifest
                    component['multi_release_declared'] = bool(re.search(r'^Multi-Release:\s*true\s*$', manifest, re.IGNORECASE | re.MULTILINE))
                if 'META-INF/neoforge.mods.toml' in nested.namelist():
                    data = jar_audit.read_limited(nested, nested.getinfo('META-INF/neoforge.mods.toml'), MAX_META)
                    component['neoforge_metadata'] = tomllib.loads(data.decode('utf-8'))
                report['components'].append(component)
    report['totals'] = {'nested_bytes': nested_bytes, 'classes_scanned': total_classes, 'class_bytes': class_bytes}
    report['duplicate_class_paths'] = [{'path': name, 'components': sorted(owners)} for name, owners in sorted(class_paths.items()) if len(owners) > 1]
    report['duplicate_path_scope'] = 'Exact archive-path coincidence only; per-JAR module descriptors and multi-release paths are not established classpath conflicts.'
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--write', action='store_true'); group.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        rows = []
        for name in ('artifact-catalog.jsonl', 'artifact-acquisition-backlog.jsonl'):
            with (ROOT / 'docs/research' / name).open(encoding='utf-8') as f:
                rows.extend(json.loads(line) for line in f if line.strip())
        policy = artifact_rights.load_policy(rows)
        report = inspect(jar_audit.local_path(JAR), policy)
        text = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True) + '\n'
        if args.write:
            EVIDENCE.write_text(text, encoding='utf-8', newline='\n'); print('Wrote bounded KFF static evidence')
        elif EVIDENCE.read_text(encoding='utf-8') != text:
            raise ValueError('stored static evidence differs')
        else:
            print('PASS: bounded KFF static evidence reproduced')
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, artifact_rights.RightsHoldError) as exc:
        print('KFF static probe incomplete: ' + str(exc), file=sys.stderr); return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
