"""Safety tests for the Scala provider/consumer static evidence probe."""
import importlib.util, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('scala_quarry_probe',ROOT/'tools/agent/scalacat_quarry_loader_probe.py');probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)

class ScalaQuarryProbeTests(unittest.TestCase):
 def test_held_identity_is_rejected_before_path_access(self):
  policy={'record_ids':frozenset({probe.PROVIDER[0]}),'sha256':frozenset()}
  with patch.object(Path,'resolve',side_effect=AssertionError('artifact opened')):
   with self.assertRaises(probe.artifact_rights.RightsHoldError): probe.checked_candidate(ROOT,probe.PROVIDER,policy)
 def test_wrong_hash_is_rejected(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as td:
   root=Path(td).resolve();p=root/'.cache/mod-research/artifacts'/('manifest-001344--'+'0'*64+'.jar');p.parent.mkdir(parents=True);p.write_bytes(b'wrong bytes')
   with self.assertRaisesRegex(ValueError,'SHA-256'): probe.checked_candidate(root,('manifest:001344','0'*64),{'record_ids':frozenset(),'sha256':frozenset()})
 def test_provider_sequence_rejects_reordered_or_missing_calls(self):
  probe.require_sequence('getClass;Class.getPackage;Package.getImplementationVersion;areturn',('getClass','Class.getPackage','Package.getImplementationVersion','areturn'))
  for s in ('getClass;areturn','Class.getPackage;getClass;Package.getImplementationVersion;areturn'):
   with self.subTest(s=s),self.assertRaises(ValueError): probe.require_sequence(s,('getClass','Class.getPackage','Package.getImplementationVersion','areturn'))

if __name__=='__main__': unittest.main()
