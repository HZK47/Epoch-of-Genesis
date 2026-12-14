"""Bounded read-only inventory of declared Mixin classes and shared target names.

Only explicitly declared top-level configurations and class-level annotations
are inspected. No archive is extracted, loaded as code, or executed.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import lzma
import re
from pathlib import Path, PurePosixPath
import struct
import sys
import tomllib
import zipfile
import zlib

import jar_audit
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
OUTPUT = ROOT / 'docs/research/artifact-mixin-targets.jsonl'
MAX_CATALOG_BYTES = 32 * 1024 * 1024
MAX_CATALOG_ARTIFACTS = 10_000
MAX_INDEXED_ENTRIES = 2_200_000
MAX_TOTAL_ARCHIVE_BYTES = 8 * 1024 * 1024 * 1024
MAX_DECLARED_CONFIGS_PER_ARTIFACT = 512
MAX_DECLARATIONS_PER_CONFIG = 32
MAX_CLASS_OCCURRENCES_PER_ARTIFACT = 10_000
MAX_TOTAL_CLASS_OCCURRENCES = 100_000
MAX_CONFIG_BYTES = 4 * 1024 * 1024
MAX_CLASS_BYTES = 2 * 1024 * 1024
MAX_TOTAL_READ_BYTES = 256 * 1024 * 1024
MAX_ANNOTATION_VALUES = 100_000
MAX_TARGETS_PER_CLASS = 4096
MAX_TOTAL_TARGETS = 200_000
MAX_ANNOTATION_DEPTH = 32
MAX_ERROR_DETAILS = 100
ARCHIVE_ERRORS = (ValueError, OSError, zipfile.BadZipFile, NotImplementedError, RuntimeError,
                  EOFError, zlib.error, lzma.LZMAError, KeyError, UnicodeError, RecursionError)
MIXIN_DESC = 'Lorg/spongepowered/asm/mixin/Mixin;'


class Reader:
    def __init__(self, data):
        self.data, self.offset = data, 0
        self.annotation_values = 0

    def take(self, count):
        if count < 0 or self.offset + count > len(self.data):
            raise ValueError('truncated class file or annotation')
        out = self.data[self.offset:self.offset + count]
        self.offset += count
        return out

    def u1(self): return self.take(1)[0]
    def u2(self): return struct.unpack('>H', self.take(2))[0]
    def u4(self): return struct.unpack('>I', self.take(4))[0]


def decode_modified_utf8(value):
    # Java constant-pool strings use modified UTF-8, including the overlong NUL
    # and UTF-16 surrogate pairs for supplementary characters.
    if any(byte >= 0xF0 for byte in value): raise ValueError('invalid modified UTF-8 sequence')
    text = value.replace(b'\xc0\x80', b'\x00').decode('utf-8', 'surrogatepass')
    if any(0xD800 <= ord(char) <= 0xDFFF for char in text):
        text = text.encode('utf-16-le', 'surrogatepass').decode('utf-16-le')
    return text


def class_targets(data):
    """Parse class-level @Mixin values without importing or executing the class."""
    r = Reader(data)
    if r.take(4) != b'\xca\xfe\xba\xbe': raise ValueError('invalid Java class magic')
    r.u2(); r.u2()
    count = r.u2()
    if count < 1: raise ValueError('invalid constant pool count')
    cp = [None] * count
    i = 1
    while i < count:
        tag = r.u1()
        if tag == 1:
            cp[i] = ('utf8', r.take(r.u2()))
        elif tag == 7:
            cp[i] = ('class', r.u2())
        elif tag in (3, 4):
            r.take(4)
        elif tag in (5, 6):
            r.take(8)
            i += 1
            if i >= count: raise ValueError('invalid wide constant-pool entry')
        elif tag in (8, 16, 19, 20):
            r.take(2)
        elif tag in (9, 10, 11, 12, 17, 18):
            r.take(4)
        elif tag == 15:
            r.take(3)
        else:
            raise ValueError('unsupported constant-pool tag ' + str(tag))
        i += 1

    def utf(index):
        if not 0 < index < len(cp) or cp[index] is None or cp[index][0] != 'utf8':
            raise ValueError('invalid constant-pool UTF-8 reference')
        return decode_modified_utf8(cp[index][1])

    r.u2()
    this_index = r.u2()
    if not 0 < this_index < len(cp) or cp[this_index] is None or cp[this_index][0] != 'class':
        raise ValueError('invalid this_class reference')
    this_name = utf(cp[this_index][1])
    r.u2()
    r.take(r.u2() * 2)

    def skip_members():
        for _ in range(r.u2()):
            r.take(6)
            for _ in range(r.u2()):
                r.u2(); r.take(r.u4())

    skip_members()
    skip_members()
    annotations = []

    def parse_annotation(ar, depth):
        if depth > MAX_ANNOTATION_DEPTH: raise ValueError('annotation nesting limit exceeded')
        desc = utf(ar.u2())
        pairs = []
        for _ in range(ar.u2()):
            key = utf(ar.u2())
            pairs.append((key, parse_value(ar, depth + 1)))
        return desc, pairs

    def parse_value(ar, depth):
        ar.annotation_values += 1
        if ar.annotation_values > MAX_ANNOTATION_VALUES: raise ValueError('annotation value limit exceeded')
        if depth > MAX_ANNOTATION_DEPTH: raise ValueError('annotation nesting limit exceeded')
        tag = chr(ar.u1())
        if tag in 'BCDFIJSZ':
            ar.u2(); return (tag, None)
        if tag in 'sc':
            return (tag, utf(ar.u2()))
        if tag == 'e':
            ar.u2(); ar.u2(); return (tag, None)
        if tag == '@': return (tag, parse_annotation(ar, depth + 1))
        if tag == '[': return (tag, [parse_value(ar, depth + 1) for _ in range(ar.u2())])
        raise ValueError('unsupported annotation value tag ' + repr(tag))

    for _ in range(r.u2()):
        attr_name, length = utf(r.u2()), r.u4()
        content = r.take(length)
        if attr_name not in ('RuntimeVisibleAnnotations', 'RuntimeInvisibleAnnotations'):
            continue
        ar = Reader(content)
        for _ in range(ar.u2()):
            annotation = parse_annotation(ar, 0)
            if annotation[0] == MIXIN_DESC:
                annotations.append({'attribute': attr_name, 'pairs': annotation[1]})
        if ar.offset != len(content): raise ValueError('annotation attribute has trailing bytes')
    if r.offset != len(data): raise ValueError('class file has trailing bytes')

    targets = []
    for annotation in annotations:
        for key, value in annotation['pairs']:
            if key not in ('value', 'targets'):
                continue
            if value[0] != '[': raise ValueError('Mixin target element is not an array')
            wanted = 'c' if key == 'value' else 's'
            for kind, raw in value[1]:
                if kind != wanted: raise ValueError('unexpected Mixin target element type')
                if not isinstance(raw, str) or not raw or '\x00' in raw:
                    raise ValueError('empty or invalid Mixin target')
                if kind == 'c':
                    if not raw.startswith('L') or not raw.endswith(';') or len(raw) < 3:
                        raise ValueError('Mixin class target is not an object descriptor')
                    symbol = raw[1:-1].replace('/', '.')
                else:
                    symbol = raw.replace('/', '.')
                if len(targets) >= MAX_TARGETS_PER_CLASS: raise ValueError('per-class target limit exceeded')
                targets.append({'kind': 'class_literal' if kind == 'c' else 'string_target',
                                'raw': raw, 'symbol': symbol})
    return {'this_class': this_name, 'mixin_annotations': len(annotations), 'targets': targets}


def reject_duplicate_pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result: raise ValueError('duplicate JSON object key: ' + key)
        result[key] = value
    return result


def reject_nonfinite_constant(value):
    raise ValueError('non-finite JSON number: ' + value)


def valid_zip_name(value):
    if not isinstance(value, str) or not value or '\\' in value or '\x00' in value:
        return False
    path = PurePosixPath(value)
    return not path.is_absolute() and ':' not in value and all(part not in ('', '.', '..') for part in value.split('/'))


def manifest_headers(data):
    # JAR manifest headers can be folded using a space-prefixed continuation.
    lines = data.decode('utf-8-sig').replace('\r\n', '\n').replace('\r', '\n').split('\n')
    unfolded = []
    for line in lines:
        if not line: break  # main section only
        if line.startswith(' '):
            if not unfolded: raise ValueError('orphan manifest continuation')
            unfolded[-1] += line[1:]
        else:
            unfolded.append(line)
    result = []
    for line in unfolded:
        if ':' not in line: raise ValueError('invalid manifest header')
        key, value = line.split(':', 1)
        if key.strip().casefold() == 'mixinconfigs':
            result.extend(item.strip() for item in value.split(',') if item.strip())
    return result


def build(rows):
    policy = artifact_rights.load_policy_with_backlog(rows)
    if len(rows) > MAX_CATALOG_ARTIFACTS:
        raise ValueError('catalog artifact count exceeds limit')
    result = []
    totals = Counter()
    budget = {'read_bytes': 0, 'archive_bytes': 0, 'zip_entries': 0, 'class_occurrences': 0, 'target_references': 0}
    target_members = defaultdict(list)
    ordered = sorted(rows, key=lambda x: (x.get('record_id', ''), x.get('sha256', ''), x.get('path', '')))

    for row in ordered:
        ref = {'record_id': row.get('record_id'), 'sha256': row.get('sha256'),
               'source_url': row.get('source_url'), 'name': row.get('name')}
        artifact = {'type': 'artifact_scan', 'artifact': ref, 'configs_declared': 0,
                    'classes_declared': 0, 'classes_parsed': 0, 'classes_skipped_due_to_limits': 0,
                    'config_declarations_skipped_due_to_limits': 0, 'target_references': 0,
                    'unavailable_or_errors': [], 'error_count': 0, 'error_counts_by_kind': {}, 'errors_truncated': False,
                    'heuristic_undeclared_configs': [], 'heuristic_undeclared_configs_count': 0,
                    'heuristic_undeclared_configs_truncated': False,
                    'dynamic_plugins': 0, 'nested_jars_uninspected': 0, 'scan_incomplete': False}
        configs = []
        observations = []
        declarations = defaultdict(list)

        def issue(kind, detail, name=None):
            artifact['error_count'] += 1
            counts = artifact['error_counts_by_kind']
            counts[kind] = counts.get(kind, 0) + 1
            artifact['scan_incomplete'] = True
            if len(artifact['unavailable_or_errors']) < MAX_ERROR_DETAILS:
                item = {'kind': kind, 'detail': str(detail)}
                if name is not None: item['entry'] = name
                artifact['unavailable_or_errors'].append(item)
            else:
                artifact['errors_truncated'] = True

        def read_budgeted(archive, info, limit):
            if info.file_size > limit or budget['read_bytes'] + info.file_size > MAX_TOTAL_READ_BYTES:
                raise ValueError('per-entry or total read-byte limit exceeded')
            budget['read_bytes'] += info.file_size
            return jar_audit.read_limited(archive, info, limit)

        def declare(config, source, environment=None):
            if not valid_zip_name(config):
                issue('invalid_config_declaration', 'unsafe or non-string configuration path', source)
                return
            if config not in declarations and len(declarations) >= MAX_DECLARED_CONFIGS_PER_ARTIFACT:
                artifact['config_declarations_skipped_due_to_limits'] += 1
                issue('config_count_limit', 'config limit exceeded', source)
                return
            if len(declarations[config]) >= MAX_DECLARATIONS_PER_CONFIG:
                artifact['config_declarations_skipped_due_to_limits'] += 1
                issue('config_declaration_limit', 'declarations per config limit exceeded', source)
                return
            declarations[config].append({'source': source, 'environment': environment})

        try:
            artifact_rights.assert_allowed(row, policy)
            path = jar_audit.local_path(row['path'])
            jar_audit.validate_url(row.get('source_url'))
            before = path.stat()
            if budget['archive_bytes'] + before.st_size > MAX_TOTAL_ARCHIVE_BYTES:
                raise ValueError('aggregate compressed archive byte limit exceeded')
            budget['archive_bytes'] += before.st_size
            with path.open('rb') as handle:
                digest = hashlib.file_digest(handle, 'sha256').hexdigest()
                if digest != row['sha256']: raise ValueError('cached JAR digest differs from catalog')
                handle.seek(0)
                with zipfile.ZipFile(handle) as archive:
                    infos = archive.infolist()
                    jar_audit.validate_entries(infos)
                    if budget['zip_entries'] + len(infos) > MAX_INDEXED_ENTRIES:
                        raise ValueError('aggregate ZIP entry limit exceeded')
                    budget['zip_entries'] += len(infos)
                    names = {info.filename: info for info in infos if not info.is_dir()}
                    artifact['nested_jars_uninspected'] = sum(name.endswith('.jar') for name in names)
                    if artifact['nested_jars_uninspected']:
                        artifact['scan_incomplete'] = True

                    for metadata in ('META-INF/neoforge.mods.toml', 'META-INF/mods.toml'):
                        if metadata not in names: continue
                        try:
                            obj = tomllib.loads(read_budgeted(archive, names[metadata], MAX_CONFIG_BYTES).decode('utf-8-sig'))
                            items = obj.get('mixins', [])
                            if not isinstance(items, list): raise ValueError('mixins declaration is not an array')
                            for item in items:
                                if not isinstance(item, dict): raise ValueError('mixin declaration is not a table')
                                declare(item.get('config'), metadata)
                        except ARCHIVE_ERRORS as exc: issue('metadata_parse_error', exc, metadata)

                    manifest = 'META-INF/MANIFEST.MF'
                    if manifest in names:
                        try:
                            for config in manifest_headers(read_budgeted(archive, names[manifest], MAX_CONFIG_BYTES)):
                                declare(config, manifest)
                        except ARCHIVE_ERRORS as exc: issue('metadata_parse_error', exc, manifest)

                    fabric = 'fabric.mod.json'
                    if fabric in names:
                        try:
                            obj = json.loads(read_budgeted(archive, names[fabric], MAX_CONFIG_BYTES).decode('utf-8-sig'),
                                             object_pairs_hook=reject_duplicate_pairs, parse_constant=reject_nonfinite_constant)
                            if not isinstance(obj, dict): raise ValueError('Fabric metadata root is not an object')
                            items = obj.get('mixins', [])
                            if not isinstance(items, list): raise ValueError('Fabric mixins declaration is not an array')
                            for item in items:
                                if isinstance(item, str): declare(item, fabric)
                                elif isinstance(item, dict): declare(item.get('config'), fabric, item.get('environment'))
                                else: issue('metadata_parse_error', 'invalid Fabric mixin declaration', fabric)
                        except ARCHIVE_ERRORS as exc: issue('metadata_parse_error', exc, fabric)
                    if 'quilt.mod.json' in names:
                        issue('unsupported_metadata', 'Quilt metadata is not interpreted; declarations may be missing.', 'quilt.mod.json')
                    heuristic = sorted(name for name in names if 'mixin' in name.casefold() and name.endswith('.json') and name not in declarations)
                    artifact['heuristic_undeclared_configs_count'] = len(heuristic)
                    artifact['heuristic_undeclared_configs'] = heuristic[:MAX_ERROR_DETAILS]
                    artifact['heuristic_undeclared_configs_truncated'] = len(heuristic) > MAX_ERROR_DETAILS
                    if heuristic: artifact['scan_incomplete'] = True
                    artifact['configs_declared'] = len(declarations)
                    artifact_occurrences = 0
                    for config_index, (config_name, sources) in enumerate(sorted(declarations.items())):
                        config = {'type': 'mixin_config', 'artifact': ref, 'path': config_name,
                                  'declarations': sources, 'status': 'not_inspected', 'package': None,
                                  'plugin': None, 'refmap': None, 'class_counts': {}}
                        configs.append(config)
                        if config_index >= MAX_DECLARED_CONFIGS_PER_ARTIFACT:
                            config['status'] = 'config_count_limit'; issue('config_count_limit', 'config limit exceeded', config_name); continue
                        if config_name not in names:
                            config['status'] = 'missing_config'; issue('missing_config', 'declared configuration absent', config_name); continue
                        try:
                            obj = json.loads(read_budgeted(archive, names[config_name], MAX_CONFIG_BYTES).decode('utf-8-sig'),
                                             object_pairs_hook=reject_duplicate_pairs, parse_constant=reject_nonfinite_constant)
                            if not isinstance(obj, dict): raise ValueError('configuration root is not an object')
                            package = obj.get('package', '')
                            if not isinstance(package, str) or (package and (package.startswith('.') or package.endswith('.') or '..' in package or '/' in package or '\\' in package)):
                                raise ValueError('invalid mixin package')
                            config.update(status='parsed', package=package, plugin=obj.get('plugin'), refmap=obj.get('refmap'))
                            if config['plugin'] is not None and not isinstance(config['plugin'], str):
                                raise ValueError('plugin is not a class-name string')
                            if config['plugin']:
                                artifact['dynamic_plugins'] += 1
                                artifact['scan_incomplete'] = True
                            for field, side in (('mixins', 'common'), ('client', 'client'), ('server', 'server')):
                                values = obj.get(field, [])
                                if not isinstance(values, list):
                                    issue('config_shape_error', field + ' must be an array', config_name); continue
                                config['class_counts'][field] = len(values)
                                for class_part in values:
                                    artifact['classes_declared'] += 1
                                    if (not isinstance(class_part, str) or not class_part or '\\' in class_part
                                            or any(not part for part in re.split(r'[./]', class_part))):
                                        issue('invalid_class_declaration', 'unsafe or unsupported mixin class path', config_name); continue
                                    slash_encoded = '/' in class_part
                                    if slash_encoded:
                                        issue('nonstandard_class_declaration', 'Slash-separated declaration resolved as an archive path only; loader interpretation is unverified', config_name)
                                    fqcn = (package + '.' if package else '') + class_part.replace('/', '.')
                                    member = fqcn.replace('.', '/') + '.class'
                                    if not valid_zip_name(member):
                                        issue('invalid_class_declaration', 'unsafe mixin class path', config_name); continue
                                    artifact_occurrences += 1
                                    if artifact_occurrences > MAX_CLASS_OCCURRENCES_PER_ARTIFACT or budget['class_occurrences'] >= MAX_TOTAL_CLASS_OCCURRENCES:
                                        artifact['classes_skipped_due_to_limits'] += 1
                                        issue('class_count_limit', 'class occurrence limit exceeded', member); continue
                                    obs = {'type': 'mixin_class', 'artifact': ref, 'config': config_name,
                                           'class': fqcn, 'side': side, 'declaration_field': field,
                                           'config_declarations': sources, 'plugin': config['plugin'],
                                           'status': 'not_inspected', 'targets': []}
                                    if slash_encoded: obs['raw_class_declaration'] = class_part
                                    observations.append(obs)
                                    budget['class_occurrences'] += 1
                                    if member not in names:
                                        obs['status'] = 'missing_class'; issue('missing_class', 'declared mixin class absent', member); continue
                                    try:
                                        parsed = class_targets(read_budgeted(archive, names[member], MAX_CLASS_BYTES))
                                        if parsed['this_class'] != member[:-6]:
                                            raise ValueError('class binary name does not match declared path')
                                        if budget['target_references'] + len(parsed['targets']) > MAX_TOTAL_TARGETS:
                                            raise ValueError('aggregate target-reference limit exceeded')
                                        budget['target_references'] += len(parsed['targets'])
                                        obs['status'] = 'parsed' if parsed['mixin_annotations'] else 'no_class_level_mixin_annotation'
                                        obs['annotation_count'] = parsed['mixin_annotations']
                                        obs['targets'] = parsed['targets']
                                        artifact['classes_parsed'] += 1
                                        artifact['target_references'] += len(obs['targets'])
                                        if obs['status'] != 'parsed' or not obs['targets']:
                                            issue('annotation_unresolved', 'no class-level Mixin annotation or no explicit targets', member)
                                    except ARCHIVE_ERRORS as exc:
                                        obs['status'] = 'parse_error'; issue('class_parse_error', exc, member)
                        except ARCHIVE_ERRORS as exc:
                            config['status'] = 'parse_error'; issue('config_parse_error', exc, config_name)
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
                raise ValueError('JAR changed during inspection')
        except ARCHIVE_ERRORS as exc:
            # Discard partial observations and counts if the archive cannot be trusted.
            issue('archive_unavailable', exc)
            discarded_keys = ('configs_declared', 'classes_declared', 'classes_parsed',
                'classes_skipped_due_to_limits', 'config_declarations_skipped_due_to_limits',
                'target_references', 'dynamic_plugins', 'heuristic_undeclared_configs_count',
                'nested_jars_uninspected')
            artifact['discarded_partial_counts'] = {key: artifact[key] for key in discarded_keys}
            for key in discarded_keys:
                artifact[key] = 0
            artifact['heuristic_undeclared_configs'] = []
            artifact['heuristic_undeclared_configs_truncated'] = False
            configs, observations = [], []
        totals['errors'] += artifact['error_count']
        totals['dynamic_plugins'] += artifact['dynamic_plugins']
        totals['heuristic_undeclared_configs'] += artifact['heuristic_undeclared_configs_count']
        totals['nested_jars_uninspected'] += artifact['nested_jars_uninspected']
        totals['classes_skipped_due_to_limits'] += artifact['classes_skipped_due_to_limits']
        totals['config_declarations_skipped_due_to_limits'] += artifact['config_declarations_skipped_due_to_limits']
        totals['artifacts_incomplete'] += int(artifact['scan_incomplete'])
        totals['configs_declared'] += artifact['configs_declared']
        totals['classes_declared'] += artifact['classes_declared']
        totals['classes_parsed'] += artifact['classes_parsed']
        totals['target_references'] += artifact['target_references']
        result.append(artifact)
        result.extend(configs)
        result.extend(observations)
        for obs in observations:
            for target in obs['targets']:
                target_members[target['symbol']].append({
                    'artifact': ref, 'config': obs['config'], 'class': obs['class'],
                    'side': obs['side'], 'plugin': obs['plugin'], 'target_kind': target['kind'],
                    'raw_target': target['raw'], 'config_declarations': obs['config_declarations'],
                })

    overlaps = []
    for target, members in sorted(target_members.items()):
        distinct = {(member['artifact']['record_id'], member['artifact']['sha256']) for member in members}
        if len(distinct) < 2: continue
        overlaps.append({'type': 'possible_target_overlap', 'target_symbol': target, 'participants': members,
                         'interpretation': 'Same normalized literal target only; mapping namespace, side, runtime selection, plugin decisions, injection points and compatibility are not resolved. This is not proof of a conflict.'})
    summary = {'type': 'scan_summary', 'schema': 'eog-mixin-target-inventory/v1',
               'catalog_artifacts': len(rows), 'totals': dict(sorted(totals.items())),
               'possible_overlap_targets': len(overlaps), 'scan_incomplete': bool(totals['artifacts_incomplete']),
               'budget_used': budget, 'limits': {'catalog_artifacts': MAX_CATALOG_ARTIFACTS,
                   'indexed_entries': MAX_INDEXED_ENTRIES, 'total_archive_bytes': MAX_TOTAL_ARCHIVE_BYTES,
                   'configs_per_artifact': MAX_DECLARED_CONFIGS_PER_ARTIFACT, 'declarations_per_config': MAX_DECLARATIONS_PER_CONFIG,
                   'class_occurrences_per_artifact': MAX_CLASS_OCCURRENCES_PER_ARTIFACT,
                   'total_class_occurrences': MAX_TOTAL_CLASS_OCCURRENCES, 'config_bytes': MAX_CONFIG_BYTES,
                   'class_bytes': MAX_CLASS_BYTES, 'total_read_bytes': MAX_TOTAL_READ_BYTES,
                   'annotation_values': MAX_ANNOTATION_VALUES, 'annotation_depth': MAX_ANNOTATION_DEPTH,
                   'targets_per_class': MAX_TARGETS_PER_CLASS, 'total_targets': MAX_TOTAL_TARGETS,
                   'error_details_per_artifact': MAX_ERROR_DETAILS},
               'limitations': ['No code execution or archive extraction; only declared top-level mixin configs are parsed.',
                   'Dynamic plugin decisions, conditional applications, refmaps, mapping namespaces, inheritance and injection methods are not resolved.',
                   'Client/server/common entries and source-loader declarations are evidence, not proof a mixin applies in any environment.',
                   'Nested archives, unsupported metadata, unlisted/generated mixins, missing inputs and classes, and limit-skipped data can hide targets.',
                   'Same symbol after slash-to-dot normalization is a possible overlap, not proof of a conflict or compatible mapping.',
                   'Candidate artifacts are not established as selected, installed, compatible or runtime tested.']}
    summary['rights_hold_skipped'] = artifact_rights.held_refs(rows, policy)
    return [summary] + result + overlaps


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument('--write', action='store_true', help='Write the deterministic project research report')
    actions.add_argument('--check', action='store_true', help='Compare the report without writing')
    args = parser.parse_args(argv)
    try:
        if CATALOG.stat().st_size > MAX_CATALOG_BYTES: raise ValueError('catalog exceeds size limit')
        raw = CATALOG.read_bytes()
        if len(raw) > MAX_CATALOG_BYTES: raise ValueError('catalog exceeds size limit')
        canonical = raw.replace(b'\r\n', b'\n')
        rows = []
        for line in canonical.decode('utf-8-sig').splitlines():
            if line.strip():
                row = json.loads(line, object_pairs_hook=reject_duplicate_pairs, parse_constant=reject_nonfinite_constant)
                if not isinstance(row, dict): raise ValueError('catalog entry must be an object')
                if not all(isinstance(row.get(key), str) and row[key] for key in ('record_id', 'path', 'sha256')):
                    raise ValueError('catalog entry is missing a string record_id, path, or sha256')
                if row.get('source_url') is not None and not isinstance(row['source_url'], str):
                    raise ValueError('catalog source_url must be a string or null')
                if row.get('name') is not None and not isinstance(row['name'], str):
                    raise ValueError('catalog name must be a string or null')
                rows.append(row)
                if len(rows) > MAX_CATALOG_ARTIFACTS: raise ValueError('catalog artifact count exceeds limit')
        records = build(rows)
        records[0]['catalog_sha256_lf_canonical'] = hashlib.sha256(canonical).hexdigest()
        text = ''.join(json.dumps(record, ensure_ascii=True, sort_keys=True, separators=(',', ':')) + '\n'
                       for record in records)
        if args.write:
            temporary = OUTPUT.with_name(OUTPUT.name + '.tmp')
            with temporary.open('x', encoding='utf-8', newline='\n') as handle:
                handle.write(text)
            temporary.replace(OUTPUT)
            print('Wrote Mixin inventory for', len(rows), 'catalog candidates; possible overlap targets:', records[0]['possible_overlap_targets'])
            return 0
        if args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n', '\n') != text:
                print('Mixin report is missing or stale, or catalog/local artifacts changed.', file=sys.stderr)
                return 1
            print('Mixin inventory matches catalog and locally available JARs.')
            return 0
        print(text, end='')
        return 0
    except ARCHIVE_ERRORS + (TypeError,) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
