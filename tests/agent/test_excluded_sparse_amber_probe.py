import copy,sys,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import excluded_sparse_amber_probe as p

def image():
    info=zipfile.ZipInfo("sparsestructures.png")
    info.file_size=8403342;info.compress_size=95995
    return info

class GuardTests(unittest.TestCase):
    def test_exact_image_metadata_passes_without_weakening_generic_guard(self):
        infos=[image(),zipfile.ZipInfo("META-INF/neoforge.mods.toml")]
        with self.assertRaisesRegex(ValueError,"Archive member exceeds"):p.jar_audit.validate_entries(infos)
        self.assertFalse(p.sparse_guard(infos)["content_read"])
        with self.assertRaisesRegex(ValueError,"Archive member exceeds"):p.jar_audit.validate_entries(infos)

    def test_changed_or_duplicate_image_rejected(self):
        item=image();item.file_size+=1
        with self.assertRaisesRegex(ValueError,"metadata differs"):p.sparse_guard([item])
        with self.assertRaisesRegex(ValueError,"metadata differs"):p.sparse_guard([image(),image()])

    def test_unsafe_unrelated_entry_rejected(self):
        with self.assertRaises(ValueError):p.sparse_guard([image(),zipfile.ZipInfo("../escape")])

    def test_image_never_read_through_allowlist(self):
        with self.assertRaisesRegex(ValueError,"disallowed"):p.read_entry(type("Z",(),{"infolist":lambda self:[image()]})(),"sparsestructures.png")

    def test_default_config_anchor_not_satisfied_by_comment(self):
        with self.assertRaises(ValueError):p.default_values(b'// "spreadFactor": 2,\n"idBasedSalt": true,')
        self.assertEqual({"spreadFactor":2,"idBasedSalt":True},p.default_values(b'"spreadFactor": 2,\n"idBasedSalt": true,'))

    def test_rights_hold_precedes_archive_open(self):
        exists=Path.exists
        with patch.object(Path,"exists",autospec=True,side_effect=lambda q:q.name==".git" or exists(q)),patch.object(p.artifact_rights,"load_current_policy",return_value={}),patch.object(p.artifact_rights,"assert_allowed",side_effect=p.artifact_rights.RightsHoldError("held")),patch.object(p.zipfile,"ZipFile") as opened:
            with self.assertRaises(p.artifact_rights.RightsHoldError):p.examine(ROOT)
            opened.assert_not_called()

if __name__=="__main__":unittest.main()
