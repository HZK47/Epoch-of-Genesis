"""Boundary checks for the exact-candidate static probe."""
import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
import warnings
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import jar_audit
import particle_modelgap_static_probe as probe


class ProbeBoundaries(unittest.TestCase):
    def test_read_checked_rejects_wrong_digest_and_overlarge_input(self):
        directory = ROOT / ".tmp"
        directory.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=directory) as td:
            path = Path(td) / "candidate.jar"
            path.write_bytes(b"test archive bytes")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                probe.read_checked(path, "0" * 64, 100)
            with self.assertRaisesRegex(ValueError, "size limit"):
                probe.read_checked(path, hashlib.sha256(path.read_bytes()).hexdigest(), 1)

    def test_nested_duplicate_member_is_rejected_even_when_hash_matches(self):
        data = io.BytesIO()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(data, "w") as archive:
                archive.writestr("fabric.mod.json", "{}")
                archive.writestr("fabric.mod.json", "{}")
        blob = data.getvalue()
        with self.assertRaises(ValueError):
            probe.inspect_nested(blob, hashlib.sha256(blob).hexdigest(), jar_audit.validate_entries, jar_audit.read_limited)

    def test_nested_digest_is_checked_before_zip_parsing(self):
        with self.assertRaisesRegex(ValueError, "nested SHA-256 mismatch"):
            probe.inspect_nested(b"not a zip", "0" * 64, jar_audit.validate_entries, jar_audit.read_limited)


if __name__ == "__main__":
    unittest.main()
