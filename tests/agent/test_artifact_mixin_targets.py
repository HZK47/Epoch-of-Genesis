"""Fixture tests for static Mixin target inventory; no fixture class is run."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_mixin_targets as inventory


@unittest.skipUnless(shutil.which('javac'), 'JDK compiler required for static class fixtures')
class MixinInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = ROOT / '.tmp'
        tmp.mkdir(exist_ok=True)
        cls.holder = tempfile.TemporaryDirectory(prefix='mixin-fixture-', dir=tmp)
        cls.addClassCleanup(cls.holder.cleanup)
        cls.base = Path(cls.holder.name).resolve()
        if not cls.base.is_relative_to(tmp.resolve()):
            raise RuntimeError('fixture path outside project temporary directory')
        cls.invisible = cls.compile_classes('invisible', 'CLASS')
        cls.visible = cls.compile_classes('visible', 'RUNTIME')
        cls.first = cls.jar_first()
        cls.second = cls.jar_second()

    @classmethod
    def compile_classes(cls, name, retention):
        source = cls.base / name / 'source'
        output = cls.base / name / 'classes'
        mixin = source / 'org/spongepowered/asm/mixin/Mixin.java'
        mixin.parent.mkdir(parents=True)
        mixin.write_text('''package org.spongepowered.asm.mixin;
import java.lang.annotation.*;
@Retention(RetentionPolicy.''' + retention + ''')
@Target({ElementType.TYPE, ElementType.FIELD})
public @interface Mixin { Class<?>[] value() default {}; String[] targets() default {}; }
''', encoding='utf-8')
        samples = {
            'A': '@Mixin(value={String.class}, targets={"net/minecraft/Shared"}) public class A {}',
            'B': '@Mixin(value={Integer.class}, targets={"net.minecraft.Shared"}) public class B {}',
            'Client': '@Mixin(targets={"client.Target"}) public class Client {}',
            'Server': '@Mixin(targets={"server.Target"}) public class Server {}',
            'FieldOnly': 'public class FieldOnly { @Mixin(targets={"not.AClassTarget"}) public int field; }',
        }
        paths = [str(mixin)]
        for name, declaration in samples.items():
            path = source / ('fixture/' + name + '.java')
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('package fixture; import org.spongepowered.asm.mixin.Mixin; ' + declaration, encoding='utf-8')
            paths.append(str(path))
        output.mkdir(parents=True)
        result = subprocess.run(['javac', '-encoding', 'UTF-8', '--release', '21', '-d', str(output), *paths],
                                cwd=cls.base, text=True, capture_output=True, timeout=30)
        if result.returncode:
            raise RuntimeError('fixture compilation failed: ' + result.stderr[:2000])
        return output

    @classmethod
    def jar_first(cls):
        path = cls.base / 'first.jar'
        config = {'package': 'fixture', 'plugin': 'fixture.DynamicPlugin',
                  'mixins': ['A', 'Missing', 'FieldOnly', 'Broken'],
                  'client': ['Client'], 'server': ['Server']}
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('META-INF/neoforge.mods.toml', '[[mixins]]\nconfig="first.mixins.json"\n')
            z.writestr('first.mixins.json', json.dumps(config))
            z.writestr('orphan.mixins.json', '{}')
            for name in ('A', 'FieldOnly', 'Client', 'Server'):
                z.write(cls.invisible / ('fixture/' + name + '.class'), 'fixture/' + name + '.class')
            z.writestr('fixture/Broken.class', b'\xca\xfe')
        return path

    @classmethod
    def jar_second(cls):
        path = cls.base / 'second.jar'
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('META-INF/MANIFEST.MF', b'Manifest-Version: 1.0\r\nMixinConfigs: custom.\r\n json\r\n\r\n')
            z.writestr('fabric.mod.json', json.dumps({'mixins': [{'config': 'custom.json', 'environment': 'server'}]}))
            z.writestr('custom.json', json.dumps({'package': 'fixture', 'mixins': ['B']}))
            z.write(cls.visible / 'fixture/B.class', 'fixture/B.class')
        return path

    @staticmethod
    def record(path, record_id):
        return {'record_id': record_id, 'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                'path': path.relative_to(ROOT).as_posix(), 'source_url': 'https://example.com/' + path.name,
                'name': record_id}

    def test_actual_invisible_and_visible_class_annotations(self):
        first = inventory.class_targets((self.invisible / 'fixture/A.class').read_bytes())
        second = inventory.class_targets((self.visible / 'fixture/B.class').read_bytes())
        self.assertEqual(first['mixin_annotations'], 1)
        self.assertEqual(first['this_class'], 'fixture/A')
        self.assertEqual({x['symbol'] for x in first['targets']}, {'java.lang.String', 'net.minecraft.Shared'})
        self.assertEqual({x['kind'] for x in first['targets']}, {'class_literal', 'string_target'})
        self.assertEqual({x['symbol'] for x in second['targets']}, {'java.lang.Integer', 'net.minecraft.Shared'})
        field = inventory.class_targets((self.invisible / 'fixture/FieldOnly.class').read_bytes())
        self.assertEqual(field['mixin_annotations'], 0)
        self.assertEqual(field['targets'], [])
        with self.assertRaises(ValueError): inventory.class_targets(b'\xca\xfe')
        self.assertEqual(inventory.decode_modified_utf8(b'a\xc0\x80b'), 'a\x00b')
        self.assertEqual(inventory.decode_modified_utf8(b'\xed\xa0\xbd\xed\xb4\x8d'), chr(0x1f50d))

    def test_declared_configs_sides_plugins_missing_and_shared_target(self):
        report = inventory.build([self.record(self.first, 'first'), self.record(self.second, 'second')])
        summary = report[0]
        self.assertEqual(summary['possible_overlap_targets'], 1)
        self.assertTrue(summary['scan_incomplete'])
        artifacts = {x['artifact']['record_id']: x for x in report if x['type'] == 'artifact_scan'}
        kinds = {x['kind'] for x in artifacts['first']['unavailable_or_errors']}
        self.assertTrue({'missing_class', 'class_parse_error', 'annotation_unresolved'} <= kinds)
        self.assertEqual(artifacts['first']['heuristic_undeclared_configs'], ['orphan.mixins.json'])
        classes = [x for x in report if x['type'] == 'mixin_class']
        self.assertEqual(next(x for x in classes if x['class'] == 'fixture.Client')['side'], 'client')
        self.assertEqual(next(x for x in classes if x['class'] == 'fixture.Server')['side'], 'server')
        self.assertEqual(next(x for x in classes if x['class'] == 'fixture.A')['plugin'], 'fixture.DynamicPlugin')
        config = next(x for x in report if x['type'] == 'mixin_config' and x['path'] == 'custom.json')
        self.assertEqual({x['source'] for x in config['declarations']}, {'META-INF/MANIFEST.MF', 'fabric.mod.json'})
        self.assertIn('server', [x['environment'] for x in config['declarations']])
        overlap = next(x for x in report if x['type'] == 'possible_target_overlap')
        self.assertEqual(overlap['target_symbol'], 'net.minecraft.Shared')
        self.assertEqual({x['artifact']['record_id'] for x in overlap['participants']}, {'first', 'second'})
        self.assertIn('not proof of a conflict', overlap['interpretation'])

    def test_slash_declaration_is_inspected_but_loader_interpretation_is_unknown(self):
        path = self.base / 'slash.jar'
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('META-INF/neoforge.mods.toml', '[[mixins]]\nconfig="slash.mixins.json"\n')
            z.writestr('slash.mixins.json', json.dumps({'mixins':['fixture/A','fixture//A','../escape']}))
            z.write(self.invisible / 'fixture/A.class', 'fixture/A.class')
        report=inventory.build([self.record(path,'slash')])
        artifact=next(x for x in report if x['type']=='artifact_scan')
        parsed=next(x for x in report if x['type']=='mixin_class')
        self.assertEqual(parsed['class'],'fixture.A')
        self.assertEqual(parsed['raw_class_declaration'],'fixture/A')
        self.assertEqual(parsed['status'],'parsed')
        self.assertTrue(artifact['scan_incomplete'])
        self.assertEqual(artifact['error_counts_by_kind']['nonstandard_class_declaration'],1)
        self.assertEqual(artifact['error_counts_by_kind']['invalid_class_declaration'],2)

    def test_limits_and_untrusted_archives_are_visible(self):
        with patch.object(inventory, 'MAX_TOTAL_CLASS_OCCURRENCES', 1):
            report = inventory.build([self.record(self.first, 'first')])
        artifact = next(x for x in report if x['type'] == 'artifact_scan')
        self.assertGreater(artifact['classes_skipped_due_to_limits'], 0)
        self.assertTrue(artifact['scan_incomplete'])
        with patch.object(inventory, 'MAX_TOTAL_ARCHIVE_BYTES', 1):
            report = inventory.build([self.record(self.first, 'first')])
        self.assertEqual(report[1]['unavailable_or_errors'][0]['kind'], 'archive_unavailable')
        self.assertIn('limit', report[1]['unavailable_or_errors'][0]['detail'])
        with patch.object(inventory, 'MAX_INDEXED_ENTRIES', 1):
            report = inventory.build([self.record(self.first, 'first')])
        self.assertTrue(report[1]['scan_incomplete'])
        self.assertIn('aggregate ZIP entry limit', report[1]['unavailable_or_errors'][0]['detail'])
        tampered = self.record(self.first, 'first'); tampered['sha256'] = '0' * 64
        report = inventory.build([tampered])
        self.assertIn('digest differs', report[1]['unavailable_or_errors'][0]['detail'])
        unsafe = self.base / 'unsafe.jar'
        with zipfile.ZipFile(unsafe, 'w') as z: z.writestr('../escape.class', b'bad')
        report = inventory.build([self.record(unsafe, 'unsafe')])
        self.assertEqual(report[1]['unavailable_or_errors'][0]['kind'], 'archive_unavailable')
        self.assertIn('Unsafe archive', report[1]['unavailable_or_errors'][0]['detail'])
        self.assertFalse((self.base.parent / 'escape.class').exists())


    def test_malformed_config_json_and_invalid_modified_utf8_are_reported(self):
        with self.assertRaises(ValueError):
            inventory.decode_modified_utf8(b'\xf0\x9f\x94\x8d')
        for number, content in enumerate((b'{"package":"fixture","value":NaN}',
                                           b'{"package":"fixture","package":"other"}')):
            path = self.base / ('bad-config-' + str(number) + '.jar')
            with zipfile.ZipFile(path, 'w') as z:
                z.writestr('META-INF/neoforge.mods.toml', '[[mixins]]\nconfig="config.json"\n')
                z.writestr('config.json', content)
            report = inventory.build([self.record(path, 'bad' + str(number))])
            artifact = next(x for x in report if x['type'] == 'artifact_scan')
            config = next(x for x in report if x['type'] == 'mixin_config')
            self.assertTrue(artifact['scan_incomplete'])
            self.assertEqual(config['status'], 'parse_error')
            self.assertEqual(artifact['error_counts_by_kind']['config_parse_error'], 1)


    def test_deterministic_report_write_check_and_stdout(self):
        catalog = self.base / 'fixture-catalog.jsonl'
        output = self.base / 'fixture-report.jsonl'
        records = [self.record(self.first, 'first'), self.record(self.second, 'second')]
        catalog.write_text(''.join(json.dumps(row) + '\n' for row in records), encoding='utf-8')
        with patch.object(inventory, 'CATALOG', catalog), patch.object(inventory, 'OUTPUT', output):
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(inventory.main(['--write']), 0)
            original = output.read_bytes()
            summary = json.loads(original.splitlines()[0])
            self.assertEqual(summary['possible_overlap_targets'], 1)
            self.assertEqual(summary['catalog_sha256_lf_canonical'], hashlib.sha256(catalog.read_bytes().replace(b'\r\n', b'\n')).hexdigest())
            output.write_bytes(original.replace(b'\n', b'\r\n'))
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(inventory.main(['--check']), 0)
            capture = io.StringIO()
            with contextlib.redirect_stdout(capture):
                self.assertEqual(inventory.main([]), 0)
            self.assertEqual(json.loads(capture.getvalue().splitlines()[0]), summary)
            output.write_bytes(original + b' ')
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(inventory.main(['--check']), 1)
            self.assertEqual(output.read_bytes(), original + b' ')



if __name__ == '__main__':
    unittest.main()
