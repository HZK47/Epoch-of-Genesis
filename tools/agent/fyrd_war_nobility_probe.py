"""Compare exact unselected Fyrd, War N Taxes and Nobility metadata.

The reference artifact is not selected or cataloged. This probe inspects
hash-pinned bytes and loader bytecode only; it never loads or runs mod code.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights
import minecolonies_range_probe as base
import biomancy_nerb_loader_probe as loader_probe

OUT = ROOT / 'docs/research/fyrd-war-nobility-evidence.json'
REFERENCE = '.cache/mod-research/reference/fyrd-1.0.1--8be9c4d522193ef487077cdab2277ead63ac8bd8b3b5b390c7691be8e34a659f.jar'
CANDIDATES = {
    'fyrd': ('research:fyrd-reference-1.0.1', '8be9c4d522193ef487077cdab2277ead63ac8bd8b3b5b390c7691be8e34a659f', 'fyrdnfealty'),
    'war': ('manifest:000332', '535f388ffe91111a09fd29338c702583155aea7fe4ba21c2cf7e7eaaf20710a2', 'minecolonytax'),
    'nobility_new': ('manifest:000342', 'a1a232629ae8f8d76a9adcf8c579c6136640dee6a92b478b4cf6cfb71cdd5630', 'warnnobility'),
    'nobility_old': ('manifest:000342', '8383c8ef081cc9fb35eb64dd4dbccbefa29d54601235a3c17e3983a84ad1f131', 'warnnobility'),
}


def only_dependency(meta, modid, dep_type):
    found = [d for d in meta['dependencies'] if d.get('modId') == modid and d.get('type') == dep_type]
    if len(found) != 1:
        raise ValueError('Missing or ambiguous dependency: ' + modid)
    return found[0]


def inspect(input_root):
    root = input_root.resolve(strict=True)
    if not (root == ROOT or (ROOT.is_relative_to(root) and (root / '.git').is_dir())):
        raise ValueError('Input root must be project root or containing checkout')
    artifact_rights.POLICY_PATH = root / 'docs/research/artifact-rights-hold.json'
    rows = []
    for name in ('artifact-catalog.jsonl', 'artifact-acquisition-backlog.jsonl'):
        rows.extend(json.loads(line) for line in (root / 'docs/research' / name).read_text(encoding='utf-8').splitlines() if line)
    policy = artifact_rights.load_policy(rows)
    metadata = {}
    summary = {}
    paths = {}
    for label, (rid, sha, modid) in CANDIDATES.items():
        artifact_rights.assert_allowed({'record_id': rid, 'sha256': sha}, policy)
        if label == 'fyrd':
            path = base.checked(ROOT, REFERENCE, sha)
        else:
            if not any(r.get('record_id') == rid and r.get('sha256') == sha for r in rows):
                raise ValueError('Candidate absent from catalog/backlog: ' + label)
            path = base.checked(root, '.cache/mod-research/artifacts/' + rid.replace(':', '-') + '--' + sha + '.jar', sha)
        paths[label] = path
        metadata[label] = base.extract_metadata(path, modid)
        summary[label] = {'record_id': rid, 'sha256': sha, 'mod_id': modid,
                          'declared_version': metadata[label]['declared_version'],
                          'comparison_version': metadata[label]['comparison_version']}
    conflict = only_dependency(metadata['fyrd'], 'minecolonytax', 'incompatible')
    if conflict.get('versionRange') != '[0,)' or conflict.get('side') != 'BOTH':
        raise ValueError('Unexpected Fyrd incompatibility declaration')
    new_dep = only_dependency(metadata['nobility_new'], 'fyrdnfealty', 'required')
    old_dep = only_dependency(metadata['nobility_old'], 'minecolonytax', 'required')
    if any(d.get('modId') == 'minecolonytax' and d.get('type') == 'required' for d in metadata['nobility_new']['dependencies']):
        raise ValueError('Unexpected new Nobility required WNT dependency')
    if any(d.get('modId') == 'fyrdnfealty' and d.get('type') == 'required' for d in metadata['nobility_old']['dependencies']):
        raise ValueError('Unexpected old Nobility required Fyrd dependency')
    tools = {p: base.checked(root, p, h) for p, h in {**base.TOOL_HASHES, loader_probe.LOADER: loader_probe.LOADER_SHA}.items()}
    if not base.pom_has(tools[base.NEO_POM], 'net.neoforged.fancymodloader', 'loader', '4.0.45') or not base.pom_has(tools[base.LOADER_POM], 'org.apache.maven', 'maven-artifact', '3.8.5'):
        raise ValueError('Pinned POM binding differs')
    outputs = []
    for cls in ('net.neoforged.fml.loading.ModSorter', 'net.neoforged.fml.loading.ModSorter$DependencyResolutionResult'):
        result = subprocess.run(['javap', '-c', '-p', '-classpath', str(tools[loader_probe.LOADER]), cls], capture_output=True, text=True, encoding='utf-8', timeout=30)
        if result.returncode or len(result.stdout) > 2 * 1024 * 1024:
            raise ValueError('Pinned loader javap failed or exceeded limit')
        outputs.append(result.stdout)
    sorter, resolution = outputs
    if sorter.count('  public static net.neoforged.fml.loading.LoadingModList sort(') != 1:
        raise ValueError('Missing static sort overload')
    sorting = sorter.split('  public static net.neoforged.fml.loading.LoadingModList sort(', 1)[1].split('\n  private static <T> java.util.List<T> concat(', 1)[0]
    loader_probe.require(sorting, 'verifyDependencyVersions', 'DependencyResolutionResult.incompatibilities', 'Collection.isEmpty', 'buildErrorMessages', 'Method sort:')
    if not (sorting.index('verifyDependencyVersions') < sorting.index('DependencyResolutionResult.incompatibilities') < sorting.index('buildErrorMessages') < sorting.index('Method sort:')):
        raise ValueError('Unexpected sort branch order')
    loader_probe.require(loader_probe.method(sorter, 'lambda$verifyDependencyVersions$22'), 'DependencyType.INCOMPATIBLE')
    loader_probe.require(loader_probe.method(sorter, 'lambda$verifyDependencyVersions$23'), 'Map.containsKey', 'modVersionNotContained')
    loader_probe.require(loader_probe.method(sorter, 'modVersionNotContained'), 'VersionSupportMatrix.testVersionSupportMatrix')
    loader_probe.require(loader_probe.method(sorter, 'lambda$modVersionNotContained$32'), 'Map.containsKey', 'VersionRange.containsVersion')
    loader_probe.require(loader_probe.method(resolution, 'lambda$buildErrorMessages$2'), 'fml.modloadingissue.incompatiblemod', 'getReason', 'ModLoadingIssue.error')
    tmpbase = ROOT / '.tmp'
    tmpbase.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='fyrd-range-', dir=tmpbase) as tmp:
        env = os.environ.copy()
        env['TEMP'] = env['TMP'] = tmp
        cp = os.pathsep.join((str(tools[base.MAVEN]), str(tools[base.COMMONS])))
        compiled = subprocess.run(['javac', '-proc:none', '-encoding', 'UTF-8', '-cp', cp, '-d', tmp, str(ROOT / 'tools/agent/MineColoniesRangeProbe.java')], capture_output=True, text=True, encoding='utf-8', timeout=30, env=env)
        if compiled.returncode:
            raise ValueError('Maven probe compilation failed')
        version = metadata['war']['comparison_version']
        triples = ['actual', version, conflict['versionRange'], 'negative_control', version, '[6,)', 'positive_control', '999', conflict['versionRange']]
        result = subprocess.run(['java', '-Xmx128m', '-cp', tmp + os.pathsep + cp, 'MineColoniesRangeProbe', *triples], capture_output=True, text=True, encoding='utf-8', timeout=30, env=env)
        if result.returncode or len(result.stdout) > 1024:
            raise ValueError('Maven range check failed')
        comparisons = result.stdout.replace('\r\n', '\n').splitlines()
    if comparisons != ['actual\ttrue', 'negative_control\tfalse', 'positive_control\ttrue']:
        raise ValueError('Unexpected range comparisons: ' + repr(comparisons))
    for label, (_, sha, _) in CANDIDATES.items():
        path = paths[label]
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != sha:
                raise ValueError('Candidate changed during inspection: ' + label)
    return {'schema': 'eog-fyrd-war-nobility/v1', 'candidates': summary,
            'fyrd_incompatible_declaration': conflict, 'nobility_new_required_fyrd': new_dep,
            'nobility_old_required_war': old_dep, 'maven_range_checks': comparisons,
            'loader': {'neoforge_pom_version': '21.1.268', 'fml_version': '4.0.45', 'sha256': loader_probe.LOADER_SHA, 'maven_version': '3.8.5'},
            'probe_sha256_lf': hashlib.sha256(Path(__file__).read_bytes().replace(b'\r\n', b'\n')).hexdigest(),
            'scope': 'Exact hashed unselected candidates and Fyrd reference; static metadata, pinned loader bytecode and isolated Maven comparisons only. No Minecraft or mod classes loaded or executed.',
            'limitations': ['Fyrd is an unselected reference, not a manifest record or a chosen dependency; the two Nobility versions are alternatives.',
                            'Conflict assumes these exact candidates are discovered together on an applicable side without an override removing the declaration.',
                            'No loader startup, runtime, gameplay or saved-world migration was performed.']}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-root', type=Path, default=ROOT)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--write', action='store_true')
    group.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        result = inspect(args.input_root)
        if args.write:
            OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8', newline='\n')
            print('Wrote Fyrd, War and Nobility static evidence.')
        elif json.loads(OUT.read_text(encoding='utf-8')) == result:
            print('Fyrd, War and Nobility static evidence reproduced.')
        else:
            raise ValueError('Recorded evidence differs')
        return 0
    except (ValueError, OSError, KeyError, TypeError, zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
        print('ERROR:', str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
