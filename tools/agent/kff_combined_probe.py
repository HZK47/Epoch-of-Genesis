"""Reproduce bounded static evidence for one unselected Kotlin for Forge release.

No archive is extracted or loaded as code. Outer and nested content hashes are
checked against the project rights policy before their archive contents are read.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import io
import json
from pathlib import Path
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
    'META-INF/jarjar/thedarkcolour.kfflang-5.13.0.jar': '50437e4a4f83b2723e46adcfa1beb99a67207bf053099a728376886b40365d80',
    'META-INF/jarjar/thedarkcolour.kfflib-5.13.0.jar': '446936d38f43d4ef9e35630a9430e537ba1a4f5d352f6148dc8f1a232aae2276',
    'META-INF/jarjar/thedarkcolour.kffmod-5.13.0.jar': '8b92f4926d7015d47ed7a0ac15551ee18b82e7866b8f5998d7bb2bafe97809c2',
}
MAX_OUTER = 128 * 1024 * 1024
MAX_NESTED = 1024 * 1024
MAX_META = 128 * 1024
MAX_CLASS = 2 * 1024 * 1024
MAX_CLASSES = 2000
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
              'scope': 'Only the exact unselected outer wrapper and three creator components are inspected. Eight other nested libraries, loader behavior, selection and runtime remain unverified.'}
    with zipfile.ZipFile(path) as outer:
        infos = outer.infolist(); jar_audit.validate_entries(infos)
        report['outer_entries'] = len(infos)
        report['outer_has_neoforge_metadata'] = 'META-INF/neoforge.mods.toml' in outer.namelist()
        report['outer_manifest'] = jar_audit.read_limited(outer, outer.getinfo('META-INF/MANIFEST.MF'), MAX_META).decode('utf-8')
        meta = json.loads(jar_audit.read_limited(outer, outer.getinfo('META-INF/jarjar/metadata.json'), MAX_META))
        paths = [x['path'] for x in meta['jars']]
        if len(paths) != len(set(paths)) or not set(COMPONENTS).issubset(paths):
            raise ValueError('unexpected nested declarations')
        report['declared_nested_count'] = len(paths)
        for name, digest in sorted(COMPONENTS.items()):
            raw = jar_audit.read_limited(outer, outer.getinfo(name), MAX_NESTED)
            actual = hashlib.sha256(raw).hexdigest()
            if actual != digest: raise ValueError('nested SHA-256 mismatch')
            artifact_rights.assert_allowed({'record_id': RECORD_ID, 'sha256': actual}, policy)
            with zipfile.ZipFile(io.BytesIO(raw)) as nested:
                nested_infos = nested.infolist(); jar_audit.validate_entries(nested_infos)
                classes = sorted((i for i in nested_infos if i.filename.endswith('.class')), key=lambda i: i.filename)
                if len(classes) > MAX_CLASSES: raise ValueError('nested class count exceeds limit')
                counts = Counter()
                for info in classes:
                    data = jar_audit.read_limited(nested, info, MAX_CLASS)
                    entries = jar_audit.class_utf8(data)
                    for label, needle in SIGNALS.items():
                        if any(needle in entry for entry in entries): counts[label] += 1
                component = {'path': name, 'sha256': actual, 'zip_entries': len(nested_infos),
                             'classes_scanned': len(classes), 'constant_pool_signal_class_counts': dict(sorted(counts.items()))}
                if 'META-INF/MANIFEST.MF' in nested.namelist():
                    component['manifest'] = jar_audit.read_limited(nested, nested.getinfo('META-INF/MANIFEST.MF'), MAX_META).decode('utf-8')
                if 'META-INF/neoforge.mods.toml' in nested.namelist():
                    data = jar_audit.read_limited(nested, nested.getinfo('META-INF/neoforge.mods.toml'), MAX_META)
                    component['neoforge_metadata'] = tomllib.loads(data.decode('utf-8'))
                report['components'].append(component)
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
