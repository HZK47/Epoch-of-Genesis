import hashlib, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import research_variant_pairs_probe as probe

class PairProbeTests(unittest.TestCase):
    def setUp(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        self.tmp=tempfile.TemporaryDirectory(prefix='variant-pair-test-',dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'candidate.jar'
        self.policy={'record_ids':frozenset(),'sha256':frozenset(),'reason':'test'}
    def archive(self,extra=()):
        with zipfile.ZipFile(self.path,'w') as jar:
            jar.writestr('META-INF/neoforge.mods.toml','modLoader="javafml"\nloaderVersion="[1,)"\nlicense="test"\n[[mods]]\nmodId="x"\nversion="1"\n')
            for name,data in extra:jar.writestr(name,data)
        return hashlib.sha256(self.path.read_bytes()).hexdigest()
    def test_compare_separates_changes_and_categories(self):
        got=probe.compare({'a.class':'1','data/x/recipe/a.json':'2','only-a':'3'}, {'a.class':'4','data/x/recipe/a.json':'2','only-b':'5'})
        self.assertEqual(got['changed_shared_paths'],['a.class']);self.assertEqual(got['changed_by_category'],{'class':1})
        self.assertEqual(got['unchanged_shared_count'],1);self.assertEqual(got['first_only_paths'],['only-a']);self.assertEqual(got['second_only_paths'],['only-b'])
    def test_verified_archive_and_class_version(self):
        digest=self.archive([('x.class',b'\xca\xfe\xba\xbe\x00\x00\x00\x41')])
        entries,meta=probe.scan(self.path,'manifest:000001',digest,self.policy)
        self.assertIn('x.class',entries);self.assertEqual(meta['classfile_major_minor_counts'],{'65.0':1});self.assertEqual(meta['declared_mod_versions'],{'x':'1'})
        with self.assertRaisesRegex(ValueError,'hash mismatch'):probe.scan(self.path,'manifest:000001','0'*64,self.policy)
    def test_rights_hold_rejected_before_open(self):
        policy={'record_ids':frozenset({'manifest:000001'}),'sha256':frozenset(),'reason':'test'}
        with patch.object(probe.jar_audit,'local_path',side_effect=AssertionError('opened')):
            with self.assertRaises(probe.artifact_rights.RightsHoldError):probe.scan(self.path,'manifest:000001','0'*64,policy)
    def test_unsafe_archive_and_invalid_class_rejected(self):
        digest=self.archive([('../escape','x')])
        with self.assertRaisesRegex(ValueError,'Unsafe archive'):probe.scan(self.path,'manifest:000001',digest,self.policy)
        digest=self.archive([('x.class',b'broken')])
        with self.assertRaisesRegex(ValueError,'Invalid class'):probe.scan(self.path,'manifest:000001',digest,self.policy)
    def test_scan_limit_fails_closed(self):
        digest=self.archive([('x','x')])
        with patch.object(probe,'MAX_FILES',1):
            with self.assertRaisesRegex(ValueError,'limit exceeded'):probe.scan(self.path,'manifest:000001',digest,self.policy)

if __name__=='__main__':unittest.main()
