import hashlib, importlib.util, io, sys, tempfile, unittest, warnings, zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
spec = importlib.util.spec_from_file_location('collision_probe', ROOT / 'tools/agent/nolijium_collision_probe.py')
probe = importlib.util.module_from_spec(spec); spec.loader.exec_module(probe)


def tiny_class(value):
    text=value.encode('utf-8')
    return b'\xca\xfe\xba\xbe\x00\x00\x00\x3d\x00\x02\x01'+len(text).to_bytes(2,'big')+text


class CollisionProbeTests(unittest.TestCase):
    def setUp(self):
        (ROOT / '.tmp').mkdir(exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=ROOT / '.tmp')
        self.jar=Path(self.temp.name) / 'fixture.jar'
    def tearDown(self): self.temp.cleanup()
    def make(self, entries):
        with warnings.catch_warnings():
            warnings.simplefilter('ignore', UserWarning)
            with zipfile.ZipFile(self.jar,'w') as z:
                for name, data in entries: z.writestr(name,data)
        return hashlib.sha256(self.jar.read_bytes()).hexdigest()
    def test_reads_case_colliding_class_entries_by_identity(self):
        sha=self.make([('x/A.class',tiny_class('java/io/File')),('x/a.class',tiny_class('net/minecraft/client/Foo'))])
        with patch.object(zipfile.ZipFile,'extract',side_effect=AssertionError('extracted')):
            r=probe.inspect(self.jar,sha)
        self.assertEqual(r['scanned'],2); self.assertEqual(r['skipped'],0)
        self.assertEqual(r['class_reference_counts']['filesystem_references'],1)
        self.assertEqual(r['class_reference_counts']['client_references'],1)
        members=r['collision_groups'][0]
        self.assertNotEqual(members[0]['sha256'],members[1]['sha256'])
        self.assertNotEqual(members[0]['member_index'],members[1]['member_index'])
        with self.assertRaisesRegex(ValueError, 'case-colliding'):
            probe.jar_audit.inspect(self.jar)
    def test_rejects_exact_duplicates_and_nonclass_collisions(self):
        for entries in [[('x/A.class',b'1'),('x/A.class',b'2')],[('META-INF/A.json',b'1'),('META-INF/a.json',b'2')]]:
            sha=self.make(entries)
            with self.assertRaises(ValueError):probe.inspect(self.jar,sha)
    def test_hash_and_unsafe_path_rejected(self):
        sha=self.make([('../x.class',tiny_class('safe'))])
        with self.assertRaisesRegex(ValueError,'SHA-256'):probe.inspect(self.jar,'0'*64)
        with self.assertRaisesRegex(ValueError,'Unsafe'):probe.inspect(self.jar,sha)
    def test_errors_and_read_limits_remain_visible(self):
        sha=self.make([('x/A.class',b'bad'),('x/a.class',tiny_class('safe'))])
        r=probe.inspect(self.jar,sha)
        self.assertEqual((r['attempted'],r['scanned'],len(r['errors'])),(2,1,1))
        with patch.object(probe,'MAX_CLASSES',1):r=probe.inspect(self.jar,sha)
        self.assertEqual(r['skipped'],1)

if __name__=='__main__':unittest.main()
