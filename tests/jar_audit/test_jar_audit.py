import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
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
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', message='Duplicate name:.*', category=UserWarning)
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

    def test_duplicate_documentation_is_reported_without_accepting_ambiguous_code(self):
        self.create([('META-INF/LICENSE.txt', 'first'), ('META-INF/LICENSE.txt', 'second'),
                     ('META-INF/NOTICE.txt', 'notice'), ('META-INF/NOTICE.txt', 'other'),
                     ('example/Good.class', fake_class('java/lang/Object'))])
        result = m.inspect(self.jar)
        self.assertEqual(result['archive']['duplicate_documentation_entries'],
                         {'META-INF/LICENSE.txt': 2, 'META-INF/NOTICE.txt': 2})
        self.assertEqual(result['class_scan']['scanned'], 1)
        self.create([('META-INF/LICENSE.txt', 'a'), ('META-INF/license.txt', 'b')])
        with self.assertRaisesRegex(ValueError, 'colliding'): m.inspect(self.jar)
        self.create([('META-INF/neoforge.mods.toml', 'a'), ('META-INF/neoforge.mods.toml', 'b')])
        with self.assertRaisesRegex(ValueError, 'colliding'): m.inspect(self.jar)
        self.create([('x/Same.class', b'a'), ('x/Same.class', b'b')])
        with self.assertRaisesRegex(ValueError, 'colliding'): m.inspect(self.jar)

    def test_native_bundle_exception_is_narrow_and_uninspected(self):
        info = zipfile.ZipInfo('natives/library/package.zip.l4z')
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'other/package.zip.l4z'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        self.create([('natives/library/package.zip.l4z', b'not read')])
        result = m.inspect(self.jar)
        self.assertEqual(result['indicators']['uninspected_native_bundles'], ['natives/library/package.zip.l4z'])

    def test_known_ffmpeg_bundles_are_listed_without_reading(self):
        info = zipfile.ZipInfo('libs/ffmpeg-windows.zip')
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'libs/ffmpeg-unknown.zip'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        self.create([('libs/ffmpeg-windows.zip', b'not a ZIP and never read'),
                     ('good.class', fake_class('java/lang/Object'))])
        original_open = zipfile.ZipFile.open
        def guarded_open(archive, member, *args, **kwargs):
            name = member.filename if isinstance(member, zipfile.ZipInfo) else member
            if name == 'libs/ffmpeg-windows.zip':
                raise AssertionError('Native bundle was opened')
            return original_open(archive, member, *args, **kwargs)
        with patch.object(zipfile.ZipFile, 'open', new=guarded_open):
            result = m.inspect(self.jar)
        self.assertEqual(result['class_scan']['scanned'], 1)
        self.assertEqual(result['indicators']['uninspected_native_bundles'], ['libs/ffmpeg-windows.zip'])

    def test_known_ysm_native_binary_is_listed_without_reading(self):
        info = zipfile.ZipInfo('META-INF/native/ysm-core.dll')
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'META-INF/native/unlisted.dll'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        self.create([('META-INF/native/ysm-core.dll', b'not read')])
        with patch.object(zipfile.ZipFile, 'open', side_effect=AssertionError('Native code was opened')):
            result = m.inspect(self.jar)
        self.assertEqual(result['indicators']['uninspected_native_bundles'], ['META-INF/native/ysm-core.dll'])

    def test_known_wan_logo_is_listed_without_reading(self):
        info = zipfile.ZipInfo('wan_ancient_beasts_logo.png')
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'unknown_logo.png'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        self.create([('wan_ancient_beasts_logo.png', b'not read')])
        with patch.object(zipfile.ZipFile, 'open', side_effect=AssertionError('Bulk asset was opened')):
            result = m.inspect(self.jar)
        self.assertEqual(result['indicators']['uninspected_bulk_data'], ['wan_ancient_beasts_logo.png'])

    def test_known_pixelmon_natives_are_listed_without_reading(self):
        known = 'linux/x64/org/lwjgl/assimp/libassimp.so'
        info = zipfile.ZipInfo(known)
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'linux/x64/org/lwjgl/assimp/unlisted.so'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        self.create([(known, b'not read')])
        with patch.object(zipfile.ZipFile, 'open', side_effect=AssertionError('Native code was opened')):
            result = m.inspect(self.jar)
        self.assertEqual(result['indicators']['uninspected_native_bundles'], [known])

    def test_known_optical_source_art_is_listed_without_reading(self):
        info = zipfile.ZipInfo('cards.xcf')
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'other.xcf'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        self.create([('cards.xcf', b'not read')])
        with patch.object(zipfile.ZipFile, 'open', side_effect=AssertionError('Source art was opened')):
            result = m.inspect(self.jar)
        self.assertEqual(result['indicators']['uninspected_bulk_data'], ['cards.xcf'])

    def test_known_super_resolution_native_is_listed_without_reading(self):
        known = 'lib/libSuperResolution+linux64+release.so'
        info = zipfile.ZipInfo(known)
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'lib/unlisted.so'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        self.create([(known, b'not read')])
        with patch.object(zipfile.ZipFile, 'open', side_effect=AssertionError('Native code was opened')):
            result = m.inspect(self.jar)
        self.assertEqual(result['indicators']['uninspected_native_bundles'], [known])

    def test_known_entityjs_mapping_is_listed_without_reading(self):
        known = 'entityjs/parchment/parchment.json'
        info = zipfile.ZipInfo(known)
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'entityjs/parchment/other.json'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        self.create([(known, b'not read')])
        with patch.object(zipfile.ZipFile, 'open', side_effect=AssertionError('Mapping data was opened')):
            result = m.inspect(self.jar)
        self.assertEqual(result['indicators']['uninspected_bulk_data'], [known])

    def test_known_tsrg_mapping_is_listed_without_reading(self):
        info = zipfile.ZipInfo('mappings.tsrg')
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'other.tsrg'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        self.create([('mappings.tsrg', b'not read')])
        with patch.object(zipfile.ZipFile, 'open', side_effect=AssertionError('Mapping data was opened')):
            result = m.inspect(self.jar)
        self.assertEqual(result['indicators']['uninspected_bulk_data'], ['mappings.tsrg'])

    def test_known_broken_script_bulk_assets_are_listed_without_reading(self):
        known=['sites/clancraft_forums/file.bin','nostalgia/assets/minecraft/sounds/music/menu/menu3.ogg']
        for name in known:
            info=zipfile.ZipInfo(name);info.file_size=m.MAX_METADATA+1;info.compress_size=info.file_size
            self.assertEqual(m.validate_entries([info]),info.file_size)
        info.filename='sites/clancraft_forums/unlisted.bin'
        with self.assertRaisesRegex(ValueError,'safe inspection'):m.validate_entries([info])
        self.create([(name,b'not read') for name in known])
        with patch.object(zipfile.ZipFile,'open',side_effect=AssertionError('Bulk asset was opened')):
            result=m.inspect(self.jar)
        self.assertCountEqual(result['indicators']['uninspected_bulk_data'],known)

    def test_towntalk_sound_manifest_is_exact_uninspected_bulk(self):
        known = 'respack/assets/minecolonies/sounds.json'
        info = zipfile.ZipInfo(known)
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        for other in ('respack/assets/minecolonies/other.json',
                      'respack/assets/other/sounds.json',
                      'META-INF/neoforge.mods.toml'):
            info.filename = other
            with self.assertRaisesRegex(ValueError, 'safe inspection'):
                m.validate_entries([info])
        info.filename = known; info.compress_size = 1
        with self.assertRaisesRegex(ValueError, 'expansion-ratio'):
            m.validate_entries([info])
        info.compress_size = info.file_size; info.file_size = m.MAX_TOTAL_UNPACKED + 1
        with self.assertRaisesRegex(ValueError, 'total expanded-size'):
            m.validate_entries([info])
        self.create([(known, b'not read'),
                     ('META-INF/neoforge.mods.toml', '[[mods]]\nmodId="example"\nversion="1"\n'),
                     ('good.class', fake_class('java/lang/Object'))])
        original_open = zipfile.ZipFile.open
        def guarded_open(archive, member, *args, **kwargs):
            name = member.filename if isinstance(member, zipfile.ZipInfo) else member
            if name == known:
                raise AssertionError('Sound manifest was opened')
            return original_open(archive, member, *args, **kwargs)
        with patch.object(zipfile.ZipFile, 'open', new=guarded_open):
            result = m.inspect(self.jar)
        self.assertEqual(result['indicators']['uninspected_bulk_data'], [known])
        self.assertEqual(result['loader_metadata']['META-INF/neoforge.mods.toml']['mods'][0]['modId'], 'example')
        self.assertEqual(result['class_scan']['scanned'], 1)

    def test_known_mapping_table_is_listed_without_reading(self):
        info = zipfile.ZipInfo('mappings/mappings.tiny')
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'other/mappings.tiny'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        self.create([('mappings/mappings.tiny', b'not read'),
                     ('good.class', fake_class('java/lang/Object'))])
        original_open = zipfile.ZipFile.open
        def guarded_open(archive, member, *args, **kwargs):
            name = member.filename if isinstance(member, zipfile.ZipInfo) else member
            if name == 'mappings/mappings.tiny':
                raise AssertionError('Mapping table was opened')
            return original_open(archive, member, *args, **kwargs)
        with patch.object(zipfile.ZipFile, 'open', new=guarded_open):
            result = m.inspect(self.jar)
        self.assertEqual(result['class_scan']['scanned'], 1)
        self.assertEqual(result['indicators']['uninspected_bulk_data'], ['mappings/mappings.tiny'])

    def test_musicpack_audio_is_listed_without_reading(self):
        info = zipfile.ZipInfo('musicpack/music/example.mp3')
        info.file_size = m.MAX_METADATA + 1; info.compress_size = info.file_size
        self.assertEqual(m.validate_entries([info]), info.file_size)
        info.filename = 'other/example.mp3'
        with self.assertRaisesRegex(ValueError, 'safe inspection'): m.validate_entries([info])
        info.filename = 'musicpack/music/../bad.mp3'
        with self.assertRaisesRegex(ValueError, 'Unsafe'): m.validate_entries([info])
        self.create([('musicpack/music/example.mp3', b'not read')])
        with patch.object(zipfile.ZipFile, 'open', side_effect=AssertionError('Audio was opened')):
            result = m.inspect(self.jar)
        self.assertEqual(result['indicators']['uninspected_bulk_data'], ['musicpack/music/example.mp3'])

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

    def test_explicit_class_limit_and_invalid_class_budget(self):
        self.create([('a.class', b'invalid'), ('b.class', fake_class('b')),
                     ('c.class', fake_class('c'))])
        limited = m.inspect(self.jar, max_classes=2)
        self.assertEqual(limited['class_scan']['max_classes'], 2)
        self.assertEqual(limited['class_scan']['attempted'], 2)
        self.assertEqual(limited['class_scan']['scanned'], 1)
        self.assertEqual(limited['class_scan']['skipped_due_to_limits'], 1)
        deeper = m.inspect(self.jar, max_classes=3)
        self.assertEqual(deeper['class_scan']['attempted'], 3)
        self.assertEqual(deeper['class_scan']['scanned'], 2)
        self.assertEqual(deeper['class_scan']['skipped_due_to_limits'], 0)
        for invalid in (0, -1, m.HARD_MAX_CLASSES + 1, True, '2'):
            with self.subTest(limit=invalid), self.assertRaisesRegex(ValueError, 'Class scan limit'):
                m.inspect(self.jar, max_classes=invalid)

    def test_class_bytes_bound_even_with_higher_class_limit(self):
        old = m.MAX_CLASS_BYTES
        self.addCleanup(setattr, m, 'MAX_CLASS_BYTES', old)
        data = fake_class('same')
        m.MAX_CLASS_BYTES = len(data)
        self.create([('a.class', data), ('b.class', data)])
        result = m.inspect(self.jar, max_classes=100)
        self.assertEqual(result['class_scan']['attempted'], 1)
        self.assertEqual(result['class_scan']['class_bytes_attempted'], len(data))
        self.assertEqual(result['class_scan']['max_class_bytes'], len(data))
        self.assertEqual(result['class_scan']['skipped_due_to_limits'], 1)

    def test_cli_accepts_class_limit_and_rejects_excess(self):
        self.create([('a.class', fake_class('a')), ('b.class', fake_class('b'))])
        base = [sys.executable, str(ROOT / 'tools/agent/jar_audit.py'), str(self.jar), '--max-classes']
        run = subprocess.run(base + ['2'], capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout)['class_scan']['scanned'], 2)
        run = subprocess.run(base + [str(m.HARD_MAX_CLASSES + 1)], capture_output=True,
                             text=True, encoding='utf-8', timeout=30)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('Class scan limit', run.stderr)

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
