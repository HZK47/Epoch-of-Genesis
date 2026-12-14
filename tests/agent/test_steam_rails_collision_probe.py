import hashlib, importlib.util, sys, tempfile, unittest, warnings, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
spec = importlib.util.spec_from_file_location('steam_rails_probe', ROOT / 'tools/agent/steam_rails_collision_probe.py')
probe = importlib.util.module_from_spec(spec); spec.loader.exec_module(probe)
A = 'assets/railways/models/block/bogey/wide/scotch_yoke/Broad_Gauge_L_0-2-0.bbmodel'
B = 'assets/railways/models/block/bogey/wide/scotch_yoke/broad_gauge_l_0-2-0.bbmodel'

def tiny_class(value):
    text = value.encode('utf-8')
    return b'\xca\xfe\xba\xbe\x00\x00\x00\x3d\x00\x02\x01' + len(text).to_bytes(2, 'big') + text

class SteamRailsProbeTests(unittest.TestCase):
    def setUp(self):
        (ROOT / '.tmp').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / '.tmp'); self.jar = Path(self.temp.name) / 'fixture.jar'
    def tearDown(self): self.temp.cleanup()
    def make(self, extra):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with zipfile.ZipFile(self.jar, 'w') as z:
                for name, data in [(A, b'module one'), (B, b'module two')] + extra: z.writestr(name, data)
        return hashlib.sha256(self.jar.read_bytes()).hexdigest()
    def test_exact_collision_and_constant_pool_evidence(self):
        sha = self.make([('x/Example.class', tiny_class('java/io/File'))])
        with patch.object(zipfile.ZipFile, 'extract', side_effect=AssertionError('extracted')), patch.object(zipfile.ZipFile, 'extractall', side_effect=AssertionError('extracted')):
            result = probe.inspect(self.jar, sha)
        self.assertEqual((result['scanned'], result['skipped']), (1, 0))
        self.assertEqual(result['class_reference_counts']['filesystem_references'], 1)
        pair = result['collision_groups'][0]
        self.assertEqual({x['path'] for x in pair}, {A, B})
        self.assertNotEqual(pair[0]['sha256'], pair[1]['sha256'])
        with self.assertRaisesRegex(ValueError, 'case-colliding'): probe.jar_audit.inspect(self.jar)
    def test_rejects_extra_case_collisions_and_exact_duplicates(self):
        for entries in [[('x/A.class', b'a'), ('x/a.class', b'b')], [(A, b'again')], [('other.json', b'a'), ('OTHER.JSON', b'b')]]:
            sha = self.make(entries)
            with self.subTest(entries=entries), self.assertRaises(ValueError): probe.inspect(self.jar, sha)
    def test_hash_and_unsafe_path_rejected(self):
        sha = self.make([('../escape.class', tiny_class('safe'))])
        with self.assertRaisesRegex(ValueError, 'SHA-256'): probe.inspect(self.jar, '0' * 64)
        with self.assertRaisesRegex(ValueError, 'Unsafe'): probe.inspect(self.jar, sha)
    def test_scan_errors_and_budget_skips_are_visible(self):
        sha = self.make([('x/A.class', b'bad'), ('x/B.class', tiny_class('safe'))])
        result = probe.inspect(self.jar, sha)
        self.assertEqual((result['attempted'], result['scanned'], len(result['errors'])), (2, 1, 1))
        with patch.object(probe, 'MAX_CLASSES', 1): result = probe.inspect(self.jar, sha)
        self.assertEqual(result['skipped'], 1)

if __name__ == '__main__': unittest.main()
