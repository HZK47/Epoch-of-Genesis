import hashlib,io,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import two_parent_jar_selector as probe
import artifact_rights


def child_bytes(recursive=False):
 out=io.BytesIO()
 with zipfile.ZipFile(out,'w') as z:
  z.writestr('META-INF/neoforge.mods.toml','[[mods]]\nmodId="sample"\nversion="1"\n')
  if recursive:z.writestr('META-INF/jarjar/metadata.json','{"jars":[]}')
 return out.getvalue()


class SelectorInputGuards(unittest.TestCase):
 def setUp(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  self.tmp=tempfile.TemporaryDirectory(prefix='selector-fixture-',dir=ROOT/'.tmp');self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
  self.policy={'record_ids':frozenset(),'sha256':frozenset(),'reason':'fixture'}
 def fixture(self,child,declared_sha=None,duplicate=False):
  name='META-INF/jarjar/sample.jar';sha=hashlib.sha256(child).hexdigest();item={'path':name}
  metadata={'jars':[item,item] if duplicate else [item]}
  out=io.BytesIO()
  with zipfile.ZipFile(out,'w') as z:z.writestr(probe.META,json.dumps(metadata));z.writestr(name,child)
  data=out.getvalue();parent=hashlib.sha256(data).hexdigest();p=self.root/'.cache/mod-research/artifacts'/('manifest-000148--'+parent+'.jar');p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
  parents={'create':('manifest:000148',parent,{name:(declared_sha or sha,'sample')})}
  return metadata,parents,sha
 def test_source_fingerprint_normalizes_only_line_endings(self):
  first=self.root/'a.java';second=self.root/'b.java'
  first.write_bytes(b'alpha\nbeta\n');second.write_bytes(b'alpha\r\nbeta\r\n')
  self.assertEqual(probe.source_sha256_lf(first),probe.source_sha256_lf(second))
  second.write_bytes(b'alpha\r\nchanged\r\n')
  self.assertNotEqual(probe.source_sha256_lf(first),probe.source_sha256_lf(second))
 def test_matching_hash_and_identity_are_accepted(self):
  expected,parents,_=self.fixture(child_bytes())
  with patch.object(probe,'PARENTS',parents):self.assertEqual(probe.read_parent(self.root,'create',self.policy),expected)
 def test_held_nested_hash_is_not_opened(self):
  _,parents,sha=self.fixture(child_bytes());policy={**self.policy,'sha256':frozenset({sha})}
  with patch.object(probe,'PARENTS',parents),self.assertRaises(artifact_rights.RightsHoldError):probe.read_parent(self.root,'create',policy)
 def test_held_parent_is_rejected_before_open(self):
  _,parents,_=self.fixture(child_bytes());policy={**self.policy,'record_ids':frozenset({'manifest:000148'})}
  with patch.object(probe,'PARENTS',parents),patch.object(probe.base,'checked') as checked:
   with self.assertRaises(artifact_rights.RightsHoldError):probe.read_parent(self.root,'create',policy)
   checked.assert_not_called()
 def test_corrupt_nested_hash_and_recursive_metadata_fail_closed(self):
  _,parents,_=self.fixture(child_bytes(),declared_sha='0'*64)
  with patch.object(probe,'PARENTS',parents),self.assertRaisesRegex(ValueError,'Nested hash mismatch'):probe.read_parent(self.root,'create',self.policy)
  _,parents,_=self.fixture(child_bytes(recursive=True))
  with patch.object(probe,'PARENTS',parents),self.assertRaisesRegex(ValueError,'Recursive metadata'):probe.read_parent(self.root,'create',self.policy)
 def test_duplicate_declarations_are_rejected(self):
  _,parents,_=self.fixture(child_bytes(),duplicate=True)
  with patch.object(probe,'PARENTS',parents),self.assertRaisesRegex(ValueError,'Unexpected nested metadata'):probe.read_parent(self.root,'create',self.policy)

if __name__=='__main__':unittest.main()
