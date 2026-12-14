import hashlib, importlib.util, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
spec = importlib.util.spec_from_file_location('loading_backgrounds_probe', ROOT / 'tools/agent/loading_backgrounds_collision_probe.py')
probe = importlib.util.module_from_spec(spec); spec.loader.exec_module(probe)

def tiny_class(value):
    value = value.encode('utf-8')
    return b'\xca\xfe\xba\xbe\x00\x00\x00\x3d\x00\x02\x01' + len(value).to_bytes(2, 'big') + value

class LoadingBackgroundsProbeTests(unittest.TestCase):
    def setUp(self):
        (ROOT / '.tmp').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / '.tmp'); self.jar = Path(self.temp.name) / 'fixture.jar'
    def tearDown(self): self.temp.cleanup()
    def make(self, entries):
        with zipfile.ZipFile(self.jar, 'w') as z:
            for name, data in entries: z.writestr(name, data)
        return hashlib.sha256(self.jar.read_bytes()).hexdigest()
    def test_wrapper_passes_fixed_identity_and_labels_reserve_scope(self):
        with patch.object(probe.base, 'inspect', return_value={'limitations': []}) as method:
            result = probe.inspect()
        method.assert_called_once_with(probe.DEFAULT_JAR, probe.EXPECTED_SHA256)
        self.assertEqual(result['record_id'], 'reserve:000088')
        self.assertIn('Reserve, unselected', result['scope'])
        self.assertTrue(result['source_url'].startswith('https://'))
    def test_wrapper_rejects_different_artifact(self):
        self.make([('x/A.class', tiny_class('safe'))])
        with patch.object(probe, 'DEFAULT_JAR', self.jar), self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
            probe.inspect()
    def test_class_collisions_are_read_by_identity_without_extraction(self):
        sha = self.make([('x/A.class', tiny_class('java/io/File')), ('x/a.class', tiny_class('net/minecraft/client/Foo'))])
        with patch.object(probe, 'DEFAULT_JAR', self.jar), patch.object(probe, 'EXPECTED_SHA256', sha), patch.object(zipfile.ZipFile, 'extract', side_effect=AssertionError('extracted')), patch.object(zipfile.ZipFile, 'extractall', side_effect=AssertionError('extracted')):
            result = probe.inspect()
        self.assertEqual((result['scanned'], result['skipped'], len(result['errors'])), (2, 0, 0))
        self.assertNotEqual(result['collision_groups'][0][0]['sha256'], result['collision_groups'][0][1]['sha256'])
        with self.assertRaisesRegex(ValueError, 'case-colliding'): probe.base.jar_audit.inspect(self.jar)
    def test_nonclass_collision_remains_rejected(self):
        sha = self.make([('meta/A.json', b'one'), ('meta/a.json', b'two')])
        with patch.object(probe, 'DEFAULT_JAR', self.jar), patch.object(probe, 'EXPECTED_SHA256', sha), self.assertRaisesRegex(ValueError, 'non-class case-collision'):
            probe.inspect()

if __name__ == '__main__': unittest.main()
