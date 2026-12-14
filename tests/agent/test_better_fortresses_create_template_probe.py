import gzip, json, sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import better_fortresses_create_template_probe as probe

def fixture_nbt():
    return b"\x0a\x00\x00" + b"\x09\x00\x06blocks\x0a\x00\x00\x00\x00" + b"\x09\x00\x07palette\x0a\x00\x00\x00\x00" + b"\x00"

def pool():
    return {"elements":[{"weight":1,"element":{"location":"betterfortresses:mod_integration/keep_create","condition":{"type":"yungsapi:mod_loaded","modid":"create"},"is_priority":True,"element_type":"yungsapi:yung_single_element"}}]}

class TemplateProbeTests(unittest.TestCase):
    def test_valid_bounded_nbt(self):
        result=probe.decode_template(gzip.compress(fixture_nbt()))
        self.assertEqual(result["blocks"],0);self.assertEqual(result["palette"],0)
    def test_truncated_gzip_is_rejected(self):
        with self.assertRaises((EOFError,OSError)):probe.decode_template(gzip.compress(fixture_nbt())[:-4])
    def test_trailing_nbt_bytes_rejected(self):
        with self.assertRaisesRegex(ValueError,"trailing bytes"):probe.decode_template(gzip.compress(fixture_nbt()+b"x"))
    def test_pool_condition_and_duplicate_rejected(self):
        sample=pool();self.assertEqual(probe.pool_selection(json.dumps(sample).encode())["condition"]["modid"],"create")
        sample["elements"][0]["element"]["condition"]["modid"]="other"
        with self.assertRaises(ValueError):probe.pool_selection(json.dumps(sample).encode())
        with self.assertRaisesRegex(ValueError,"duplicate JSON key"):probe.pool_selection(b"{\"elements\":[],\"elements\":[]}")
    def test_held_rejected_before_candidate_open(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as d:
            root=Path(d);(root/".git").mkdir();child=root/"checkout";child.mkdir()
            saved=(probe.artifact_rights.POLICY_PATH,probe.artifact_rights.CATALOG_PATH,probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe,"ROOT",child),patch.object(probe.artifact_rights,"load_current_policy",return_value={}),patch.object(probe.artifact_rights,"assert_allowed",side_effect=ValueError("held")),patch.object(probe.zipfile,"ZipFile") as archive:
                    with self.assertRaisesRegex(ValueError,"held"):probe.inspect(root)
                    archive.assert_not_called()
            finally:
                probe.artifact_rights.POLICY_PATH,probe.artifact_rights.CATALOG_PATH,probe.artifact_rights.BACKLOG_PATH=saved
    def test_wrong_digest_rejected_before_zip_read(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as d:
            root=Path(d);(root/".git").mkdir();child=root/"checkout";child.mkdir()
            p=root/".cache/mod-research/artifacts"/("manifest-000187--"+probe.SHA+".jar");p.parent.mkdir(parents=True);p.write_bytes(b"wrong")
            saved=(probe.artifact_rights.POLICY_PATH,probe.artifact_rights.CATALOG_PATH,probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe,"ROOT",child),patch.object(probe.artifact_rights,"load_current_policy",return_value={}),patch.object(probe.artifact_rights,"assert_allowed"),patch.object(probe.zipfile,"ZipFile") as archive:
                    with self.assertRaisesRegex(ValueError,"SHA-256 mismatch"):probe.inspect(root)
                    archive.assert_not_called()
            finally:
                probe.artifact_rights.POLICY_PATH,probe.artifact_rights.CATALOG_PATH,probe.artifact_rights.BACKLOG_PATH=saved
if __name__=="__main__":unittest.main()
