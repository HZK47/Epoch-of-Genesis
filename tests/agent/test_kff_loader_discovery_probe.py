"""Boundary tests for the KFF loader-discovery evidence probe."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'tools' / 'agent'))
import artifact_rights
import kff_loader_discovery_probe as probe


def sha(data):
    return hashlib.sha256(data).hexdigest()


def archive(entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return out.getvalue()


class DiscoveryProbeBoundaryTests(unittest.TestCase):
    def setUp(self):
        (PROJECT / '.tmp').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix='kff-probe-test-', dir=PROJECT / '.tmp')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        (self.root / '.git').mkdir()
        self.lang = archive({
            'META-INF/MANIFEST.MF': 'Manifest-Version: 1.0\nFMLModType: LIBRARY\n',
            'META-INF/services/net.neoforged.neoforgespi.language.IModLanguageLoader':
                'thedarkcolour.kotlinforforge.neoforge.KotlinLanguageLoader\n',
        })
        self.mod = archive({
            'META-INF/neoforge.mods.toml':
                'modLoader="kotlinforforge"\nloaderVersion="[5,)"\n'
                '[[mods]]\nmodId="kotlinforforge"\nversion="5.13.0"\n',
        })
        declarations = [probe.LANG, probe.MOD] + ['META-INF/jarjar/fixture%d.jar' % i for i in range(9)]
        self.wrapper = archive({
            'META-INF/MANIFEST.MF': 'Manifest-Version: 1.0\nFMLModType: LIBRARY\n',
            'META-INF/jarjar/metadata.json': json.dumps({'jars': [{'path': x} for x in declarations]}),
            probe.LANG: self.lang,
            probe.MOD: self.mod,
        })
        self.loader = b'local hash-pinned fake loader for parser-only tests'
        self.sources = {
            'reader': 'contents.findFile(MODS_TOML).isPresent() else if (type != null) '
                      'JarModsDotTomlModFileReader::manifestParser IModFile.Type.valueOf(typeString)',
            'unique': 'loadedList.addAll(uniqueModList) loadedList.addAll(uniqueLibListWithVersion) '
                      'new UniqueModListData(loadedList, uniqueModFilesByFirstId)',
            'discover': 'loadedFiles = uniqueModsData.modFiles() '
                        'locator.scanMods(List.copyOf(loadedFiles), pipeline)',
            'locator': 'JarSelector.detectAndSelect( loadedMods, this::loadResourceFromModFile '
                       'pipeline.addModFile(modFile)',
            'modfile': 'FMLModType',
        }
        self.outer_path = self.root / 'fixture-wrapper.jar'
        self.loader_path = self.root / 'fixture-loader.jar'
        self.source_path = self.root / 'fixture-sources.jar'
        self.outer_path.write_bytes(self.wrapper)
        self.loader_path.write_bytes(self.loader)
        self.source_bytes = self.make_sources()
        self.source_path.write_bytes(self.source_bytes)
        # Exercise the real bounds, hashing and ZIP parsing with in-project fixtures.
        self.patches = [
            patch.object(probe, 'ROOT', self.root),
            patch.object(probe, 'LOADER', self.loader_path.name),
            patch.object(probe, 'LOADER_SHA', sha(self.loader)),
            patch.object(probe, 'SOURCE_SHA', sha(self.source_bytes)),
            patch.object(probe.kff, 'JAR', self.outer_path.name),
            patch.object(probe.kff, 'OUTER_SHA', sha(self.wrapper)),
            patch.object(probe.kff, 'COMPONENTS', {probe.LANG: sha(self.lang), probe.MOD: sha(self.mod)}),
            patch.object(artifact_rights, 'POLICY_PATH', self.root / 'policy.json'),
            patch.object(artifact_rights, 'CATALOG_PATH', self.root / 'catalog.jsonl'),
            patch.object(artifact_rights, 'BACKLOG_PATH', self.root / 'backlog.jsonl'),
            patch.object(artifact_rights, 'load_current_policy', return_value={'fixture': True}),
        ]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)

    def make_sources(self):
        return archive({name + '.java': self.sources[key] for key, name in probe.NAMES.items()})

    def inspect(self):
        return probe.inspect(self.root, self.source_path)

    def test_rights_hold_fails_before_hash_archive_and_javap(self):
        with patch.object(artifact_rights, 'assert_allowed', side_effect=artifact_rights.RightsHoldError('held')), \
             patch.object(probe, 'digest') as digest, \
             patch.object(probe.zipfile, 'ZipFile') as archive_open, \
             patch.object(probe.subprocess, 'run') as run:
            with self.assertRaises(artifact_rights.RightsHoldError):
                self.inspect()
            digest.assert_not_called()
            archive_open.assert_not_called()
            run.assert_not_called()

    def test_altered_source_hash_fails_before_archive_and_javap(self):
        self.source_path.write_bytes(self.source_bytes + b'altered')
        with patch.object(artifact_rights, 'assert_allowed') as rights, \
             patch.object(probe.zipfile, 'ZipFile') as archive_open, \
             patch.object(probe.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'Input hash mismatch'):
                self.inspect()
            rights.assert_called_once()
            archive_open.assert_not_called()
            run.assert_not_called()

    def test_missing_control_flow_anchor_fails_before_javap(self):
        self.sources['discover'] = 'loadedFiles = uniqueModsData.modFiles()'
        data = self.make_sources()
        self.source_path.write_bytes(data)
        with patch.object(probe, 'SOURCE_SHA', sha(data)), \
             patch.object(artifact_rights, 'assert_allowed'), \
             patch.object(probe.subprocess, 'run') as run:
            with self.assertRaisesRegex(ValueError, 'Missing control-flow anchors'):
                self.inspect()
            run.assert_not_called()

    def test_valid_fixture_reports_conditional_evidence(self):
        output = {
            'reader': 'META-INF/neoforge.mods.toml Type.valueOf META-INF/MANIFEST.MF',
            'unique': 'UniqueModListData List.addAll',
            'discover': 'UniqueModListBuilder.buildUniqueList List.copyOf IDependencyLocator.scanMods',
            'locator': 'JarSelector.detectAndSelect IDiscoveryPipeline.addModFile IDiscoveryPipeline.readModFile',
            'modfile': 'String FMLModType',
        }
        classes = {name.replace('/', '.'): key for key, name in probe.NAMES.items()}
        def javap(args, **kwargs):
            return SimpleNamespace(returncode=0, stdout=output[classes[args[-1]]])
        with patch.object(artifact_rights, 'assert_allowed') as rights, \
             patch.object(probe.subprocess, 'run', side_effect=javap) as run:
            result = self.inspect()
        self.assertEqual(3, rights.call_count)  # outer plus the two exact nested hashes
        self.assertEqual(5, run.call_count)
        self.assertEqual('LIBRARY', result['outer_type'])
        self.assertEqual('kotlinforforge', result['nested']['mod']['mod_loader'])
        self.assertTrue(any('not proof' in item for item in result['scope']))


if __name__ == '__main__':
    unittest.main()
