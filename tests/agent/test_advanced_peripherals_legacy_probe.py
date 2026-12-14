"""Exercise the exact-candidate probe's archive and rights boundaries."""
import hashlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("advanced_peripherals_legacy_probe", ROOT / "tools/agent/advanced_peripherals_legacy_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

UPPER = b'{"key": "same", "extra": "value"}'
LOWER = b'{"key": "same"}'
CLASS = b"bounded fake class"
METADATA = b'[[mods]]\nmodId="advancedperipherals"\nversion="0.7.61b"\n'


def fixture(extra=()):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("assets/advancedperipherals/lang/en_US.json", UPPER)
        archive.writestr("assets/advancedperipherals/lang/en_us.json", LOWER)
        archive.writestr(probe.CLASS, CLASS)
        archive.writestr(probe.META, METADATA)
        for name in extra:
            archive.writestr(name, b"additional")
    data.seek(0)
    return data


class LegacyProbeTests(unittest.TestCase):
    def inspect_fixture(self, extra=()):
        lang = dict(zip(probe.LANG, (hashlib.sha256(UPPER).hexdigest(), hashlib.sha256(LOWER).hexdigest())))
        with patch.object(probe, "LANG", lang), patch.object(probe, "CLASS_SHA", hashlib.sha256(CLASS).hexdigest()), zipfile.ZipFile(fixture(extra)) as archive:
            return probe.inspect_members(archive)

    def test_distinct_translation_keys_are_reported(self):
        result = self.inspect_fixture()
        self.assertEqual(result["translation_keys"]["upper_only"], ["extra"])
        self.assertEqual(result["translation_keys"]["different_values"], [])

    def test_additional_collision_is_rejected(self):
        for extra in (("x/Thing", "x/thing"), ("assets/advancedperipherals/lang/en_uS.json",)):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.inspect_fixture(extra)

    def test_held_candidate_fails_before_path_access(self):
        policy = {"record_ids": frozenset({probe.RECORD}), "sha256": frozenset()}
        with patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.jar_audit, "local_path", side_effect=AssertionError("path accessed")):
            with self.assertRaises(probe.artifact_rights.RightsHoldError):
                probe.inspect()

    def test_wrong_hash_fails_before_disassembly(self):
        policy = {"record_ids": frozenset(), "sha256": frozenset()}
        (ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".tmp") as directory:
            path = Path(directory) / "wrong.jar"
            path.write_bytes(b"wrong")
            with patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.subprocess, "run", side_effect=AssertionError("disassembler invoked")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    probe.inspect(path, javap="javap")


if __name__ == "__main__":
    unittest.main()
