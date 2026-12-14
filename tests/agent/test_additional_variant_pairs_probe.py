import hashlib,io,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import additional_variant_pairs_probe as probe
import artifact_rights

class AdditionalVariantTests(unittest.TestCase):
 def setUp(self):
  base=ROOT/'.tmp';base.mkdir(exist_ok=True);self.tmp=tempfile.TemporaryDirectory(prefix='variant-test-',dir=base);self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name)
 def make(self,unsafe=False,outer_meta=False):
  buf=io.BytesIO()
  with zipfile.ZipFile(buf,'w') as z:
   z.writestr('META-INF/neoforge.mods.toml','license="All Rights Reserved"\n[[mods]]\nmodId="lightload"\nversion="1.0.1"\n')
   if unsafe:z.writestr('../escape','x')
  p=self.base/'sample.jar'
  with zipfile.ZipFile(p,'w') as z:
   z.writestr('META-INF/MANIFEST.MF','Manifest-Version: 1.0\n')
   z.writestr('META-INF/services/net.neoforged.neoforgespi.locating.IModFileCandidateLocator','example.Locator\n')
   z.writestr('META-INF/lightload/lightload-game.jar',buf.getvalue())
   if outer_meta:z.writestr('META-INF/neoforge.mods.toml','x=1')
  return p,hashlib.sha256(p.read_bytes()).hexdigest()
 def test_nested_metadata_is_recorded_without_extraction(self):
  p,h=self.make();entries,metadata=probe.scan_bootstrap(p,'manifest:000001',h,artifact_rights.load_policy())
  self.assertEqual(metadata['nested_mods'][0]['modId'],'lightload');self.assertEqual(metadata['nested_license'],'All Rights Reserved')
  self.assertFalse(metadata['outer_metadata_present']);self.assertEqual(metadata['locator_service'],'example.Locator')
  self.assertIn(metadata['nested_path'],entries)
 def test_changed_hash_and_unexpected_outer_metadata_rejected(self):
  p,h=self.make()
  with self.assertRaisesRegex(ValueError,'hash mismatch'):probe.scan_bootstrap(p,'manifest:000001','0'*64,artifact_rights.load_policy())
  p,h=self.make(outer_meta=True)
  with self.assertRaisesRegex(ValueError,'bootstrap-only'):probe.scan_bootstrap(p,'manifest:000001',h,artifact_rights.load_policy())
 def test_unsafe_nested_member_rejected(self):
  p,h=self.make(unsafe=True)
  with self.assertRaisesRegex(ValueError,'Unsafe archive'):probe.scan_bootstrap(p,'manifest:000001',h,artifact_rights.load_policy())
 def test_rights_hold_precedes_opening_candidate(self):
  with patch.object(probe.artifact_rights,'assert_allowed',side_effect=ValueError('held')),patch.object(probe.jar_audit,'local_path',side_effect=AssertionError('opened held')):
   with self.assertRaisesRegex(ValueError,'held'):probe.scan_bootstrap(self.base/'absent.jar','manifest:000001','0'*64,{})
 def test_recorded_five_pairs_preserve_packaging_scope(self):
  data=json.loads(probe.OUT.read_text(encoding='utf-8'));self.assertEqual({x['record_id'] for x in data['pairs']},set(probe.CASES))
  light=next(x for x in data['pairs'] if x['record_id']=='manifest:001219')
  self.assertTrue(all(not x['metadata']['outer_metadata_present'] for x in light['variants']))
  self.assertTrue(all(x['metadata']['nested_license']=='All Rights Reserved' for x in light['variants']))
  self.assertIn('not established',data['limitations'][-1])

if __name__=='__main__':unittest.main()
