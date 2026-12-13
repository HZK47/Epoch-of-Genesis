import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('jar_audit', ROOT / 'tools/agent/jar_audit.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def fake_class(*strings):
    entries = b''.join(b'\x01' + struct.pack('>H', len(x.encode())) + x.encode() for x in strings)
    return b'\xca\xfe\xba\xbe' + struct.pack('>HHH', 0, 65, len(strings) + 1) + entries


class JarAuditTests(unittest.TestCase):
    def setUp(self):
        (ROOT / '.tmp').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / '.tmp')
        self.addCleanup(self.temp.cleanup)
        self.jar = Path(self.temp.name) / 'fixture.jar'

    def create(self, entries):
        with zipfile.ZipFile(self.jar, 'w', zipfile.ZIP_DEFLATED) as out:
            for name, data in entries:
                out.writestr(name, data)

    def test_metadata_dependencies_signals_and_hash(self):
        self.create([
            ('META-INF/neoforge.mods.toml', '''modLoader="javafml"
loaderVersion="[4,)"
[[mods]]
modId="example"
version="1.2.0"
[[dependencies.example]]
modId="neoforge"
type="required"
versionRange="[21.1,)"
'''),
            ('example.mixins.json', json.dumps({'required': True, 'package': 'example.mixin', 'mixins': ['A']})),
            ('META-INF/services/example.Service', 'example.Provider'),
            ('META-INF/accesstransformer.cfg', 'public x y'),
            ('assets/example/textures/item/a.png', b'not an actual texture'),
            ('data/example/recipe/a.json', '{}'),
            ('example/Test.class', fake_class('net/minecraft/world/entity/Entity', 'net/minecraft/network/protocol/Packet')),
            ('META-INF/jarjar/nested.jar', b'nested placeholder'),
        ])
        out = m.inspect(self.jar, 'https://example.org/test.jar', 'manifest:000001')
        self.assertEqual(out['artifact']['sha256'], hashlib.sha256(self.jar.read_bytes()).hexdigest())
        self.assertEqual(out['loader_metadata']['META-INF/neoforge.mods.toml']['dependencies']['example'][0]['type'], 'required')
        self.assertEqual(out['counts']['data_category:recipe'], 1)
        self.assertEqual(out['counts']['bytecode_classes:entities'], 1)
        self.assertEqual(out['counts']['bytecode_classes:networking'], 1)
        self.assertEqual(out['indicators']['mixin_configs'][0]['config']['mixins'], ['A'])
        self.assertEqual(out['indicators']['services'], ['META-INF/services/example.Service'])
        self.assertEqual(out['indicators']['access_transformers_or_wideners'], ['META-INF/accesstransformer.cfg'])
        self.assertEqual(out['indicators']['nested_archives'], ['META-INF/jarjar/nested.jar'])
        self.assertTrue(any('not verified' in x for x in out['limitations']))

    def test_unsafe_paths_and_duplicate_names_are_rejected(self):
        for name in ('../escape', '/absolute', 'C:/drive'):
            with self.subTest(name=name):
                self.create([(name, b'a')])
                with self.assertRaisesRegex(ValueError, 'Unsafe'): m.inspect(self.jar)
        entry = zipfile.ZipInfo('safe')
        entry.filename = 'foo\\bar'
        with self.assertRaisesRegex(ValueError, 'Unsafe'): m.validate_entries([entry])
        self.create([('x/Thing.class', b'a'), ('x/thing.class', b'b')])
        with self.assertRaisesRegex(ValueError, 'colliding'): m.inspect(self.jar)

    def test_malformed_class_is_reported_not_executed(self):
        self.create([('META-INF/mods.toml', b'not valid = [toml'), ('Bad.class', b'not a class')])
        result = m.inspect(self.jar)
        self.assertEqual(len(result['errors']), 2)
        self.assertEqual(result['class_scan']['scanned'], 0)
        self.assertEqual(result['counts']['class_files'], 1)

    def test_class_limit_is_explicit_and_deterministic(self):
        previous = m.MAX_CLASSES
        self.addCleanup(setattr, m, 'MAX_CLASSES', previous)
        m.MAX_CLASSES = 1
        self.create([('z.class', fake_class('z')), ('a.class', fake_class('a'))])
        result = m.inspect(self.jar)
        self.assertEqual(result['class_scan']['scanned'], 1)
        self.assertEqual(result['class_scan']['skipped_due_to_limits'], 1)

    def test_invalid_classes_also_consume_scan_budget(self):
        previous = m.MAX_CLASSES
        self.addCleanup(setattr, m, 'MAX_CLASSES', previous)
        m.MAX_CLASSES = 1
        self.create([('a.class', b'invalid'), ('b.class', b'invalid')])
        result = m.inspect(self.jar)
        self.assertEqual(result['class_scan']['attempted'], 1)
        self.assertEqual(result['class_scan']['skipped_due_to_limits'], 1)
        self.assertEqual(len(result['errors']), 1)

    def test_provenance_and_input_containment(self):
        self.create([])
        with self.assertRaises(ValueError): m.inspect(self.jar, 'file:///bad')
        with self.assertRaises(ValueError): m.inspect(self.jar, 'https://user:secret@example.org/')
        with self.assertRaises(ValueError): m.inspect(ROOT.parent / 'outside.jar')

    def test_decompression_and_mixin_limits(self):
        info = zipfile.ZipInfo('huge')
        info.file_size = 3 * 1024 * 1024
        info.compress_size = 1
        with self.assertRaisesRegex(ValueError, 'ratio'): m.validate_entries([info])
        old = m.MAX_MIXIN_CONFIGS
        self.addCleanup(setattr, m, 'MAX_MIXIN_CONFIGS', old)
        m.MAX_MIXIN_CONFIGS = 1
        self.create([('a.mixins.json', '{}'), ('b.mixins.json', '{}')])
        result = m.inspect(self.jar)
        self.assertEqual(result['counts']['mixin_configs_skipped_due_to_limits'], 1)


if __name__ == '__main__':
    unittest.main()
