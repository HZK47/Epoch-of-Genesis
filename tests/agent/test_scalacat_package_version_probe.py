import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import scalacat_package_version_probe as p


class PackageProbeTests(unittest.TestCase):
    def test_exact_output_and_controls_are_required(self):
        good="\n".join(key+"\t"+value for key,value in p.EXPECTED.items())
        self.assertEqual(p.EXPECTED,p.parse_output(good))
        with self.assertRaises(ValueError):p.parse_output(good.replace("actual_helper\t3.7.1-build-11","actual_helper\t<null>"))
        with self.assertRaises(ValueError):p.parse_output(good+"\nactual_main\twrong")
        with self.assertRaises(ValueError):p.parse_output(good+"\nmalformed")

    def test_rights_hold_prevents_open_or_fixture_execution(self):
        original_exists=Path.exists
        with patch.object(Path,"exists",autospec=True,side_effect=lambda path: path.name==".git" or original_exists(path)), \
             patch.object(p.artifact_rights,"load_current_policy",return_value={}), \
             patch.object(p.artifact_rights,"assert_allowed",side_effect=p.artifact_rights.RightsHoldError("held")), \
             patch.object(p,"checked") as checked, patch.object(p.zipfile,"ZipFile") as archive, \
             patch.object(p.subprocess,"run") as process:
            with self.assertRaises(p.artifact_rights.RightsHoldError):p.inspect(ROOT)
            checked.assert_not_called();archive.assert_not_called();process.assert_not_called()

    def test_hash_mismatch_stops_before_zip_or_subprocess(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as directory:
            root=Path(directory).resolve()
            (root/"candidate.jar").write_bytes(b"fixture")
            with patch.object(p.zipfile,"ZipFile") as archive,patch.object(p.subprocess,"run") as process:
                with self.assertRaisesRegex(ValueError,"SHA-256 mismatch"):
                    p.checked(root,"candidate.jar","0"*64)
                archive.assert_not_called();process.assert_not_called()

    def test_outside_root_is_rejected(self):
        (ROOT/".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/".tmp") as directory:
            root=Path(directory).resolve()
            with self.assertRaises((ValueError,OSError)):p.checked(root,"../outside.jar","0"*64)


if __name__=="__main__":unittest.main()
