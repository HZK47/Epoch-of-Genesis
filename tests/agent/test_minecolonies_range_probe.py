import hashlib, json, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import minecolonies_range_probe as probe

class MineColoniesRangeProbeTests(unittest.TestCase):
    def setUp(self):
        temp=ROOT/'.tmp';temp.mkdir(exist_ok=True)
        self.t=tempfile.TemporaryDirectory(prefix='colony-range-test-',dir=temp);self.addCleanup(self.t.cleanup);self.base=Path(self.t.name)
    def jar(self,meta,manifest=None,extra=()):
        path=self.base/'candidate.jar'
        with zipfile.ZipFile(path,'w') as z:
            z.writestr('META-INF/neoforge.mods.toml',meta)
            if manifest is not None:z.writestr('META-INF/MANIFEST.MF',manifest)
            for name,data in extra:z.writestr(name,data)
        return path
    def test_effective_manifest_version_and_dependency(self):
        meta='[[mods]]\nmodId="test"\nversion="${file.jarVersion}"\n[[dependencies.test]]\nmodId="base"\ntype="required"\nversionRange="[1,)"\n'
        p=self.jar(meta,'Manifest-Version: 1.0\r\nImplementation-Version: 1.0.\r\n 223-snapshot\r\n\r\n')
        data=probe.extract_metadata(p,'test');self.assertEqual(data['comparison_version'],'1.0.223-snapshot');self.assertEqual(probe.select_dependency(data,'base')['versionRange'],'[1,)')
    def test_invalid_and_duplicate_manifest_attributes(self):
        for raw in (b' continuation\n',b'Implementation-Version: 1\nimplementation-version: 2\n'):
            with self.assertRaises(ValueError):probe.main_manifest_version(raw)
    def test_unsafe_archive_and_duplicate_mod_id_rejected(self):
        meta='[[mods]]\nmodId="test"\nversion="1"\n'
        p=self.jar(meta,extra=[('../escape',b'x')])
        with self.assertRaisesRegex(ValueError,'Unsafe archive'):probe.extract_metadata(p,'test')
        p=self.jar(meta+meta)
        with self.assertRaisesRegex(ValueError,'ambiguous'):probe.extract_metadata(p,'test')
    def test_dependency_must_be_unique_required_and_versioned(self):
        valid={'modId':'base','type':'required','versionRange':'[1,)'}
        self.assertEqual(probe.select_dependency({'dependencies':[valid]},'base'),valid)
        for deps in ([],[valid,valid],[{'modId':'base','type':'optional','versionRange':'[1,)'}],[{'modId':'base','type':'required'}]):
            with self.assertRaises(ValueError):probe.select_dependency({'dependencies':deps},'base')
    def test_checked_hash_and_path_confinement(self):
        p=self.base/'input';p.write_bytes(b'abc');digest=hashlib.sha256(b'abc').hexdigest()
        self.assertEqual(probe.checked(self.base,'input',digest),p.resolve())
        with self.assertRaisesRegex(ValueError,'SHA-256 mismatch'):probe.checked(self.base,'input','0'*64)
        with tempfile.NamedTemporaryFile(prefix='outside-colony-',dir=self.base.parent) as outside:
            with self.assertRaisesRegex(ValueError,'outside project'):probe.checked(self.base,outside.name,'0'*64)
    def test_evidence_has_exact_controls_and_caveats(self):
        data=json.loads(probe.OUTPUT.read_text(encoding='utf-8'));cases={c['case']:c for c in data['comparisons']}
        for old,new in [('old_vs_trade','new_vs_trade'),('old_vs_voyager','new_vs_voyager')]:
            self.assertFalse(cases[old]['range_contains_target']);self.assertTrue(cases[new]['range_contains_target'])
        self.assertEqual(set(cases),{x[0] for x in probe.CASES})
        self.assertIn('not complete dependency closure',data['limitations'][0])

if __name__=='__main__':unittest.main()
