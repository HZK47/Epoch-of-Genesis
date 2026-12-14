"""Safety and scope tests for the historical Insignis data probe."""
import importlib.util,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('insignis_probe',ROOT/'tools/agent/insignis_legacy_data_probe.py');probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)
class InsignisProbeTests(unittest.TestCase):
 def test_held_record_rejected_before_artifact_path_access(self):
  pol={'record_ids':frozenset({probe.HIST[0]}),'sha256':frozenset()}
  with patch.object(Path,'resolve',side_effect=AssertionError('artifact accessed')):
   with self.assertRaises(probe.artifact_rights.RightsHoldError):probe.checked(ROOT,probe.HIST,pol)
 def test_hash_mismatch_rejected_before_archive_parsing(self):
  (ROOT/'.tmp').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as td:
   root=Path(td).resolve();p=root/'fixture.jar';p.write_bytes(b'not the candidate');row=('manifest:000591','0'*64,'fixture.jar');pol={'record_ids':frozenset(),'sha256':frozenset()}
   with patch.object(probe.zipfile,'ZipFile',side_effect=AssertionError('archive opened')):
    with self.assertRaisesRegex(ValueError,'SHA-256'):probe.checked(root,row,pol)
 def test_summary_keeps_numeric_effects_but_drops_display_descriptions(self):
  doc={'weight':10,'unique':True,'bonuses':[{'type':'apotheosis:attribute','attribute':'example:test','values':{'rare':2},'desc':'do not copy'}]}
  got=probe.summarize(doc);self.assertEqual(got['bonuses'][0]['values'],{'rare':2});self.assertNotIn('desc',got['bonuses'][0])
if __name__=='__main__':unittest.main()
