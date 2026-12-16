import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "pack"))
import verify_downloads as vd  # noqa: E402


class VerifyDownloadsTests(unittest.TestCase):
    def test_load_pins_reads_download_table(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "a.pw.toml").write_text(
                'name = "A"\nfilename = "a.jar"\nside = "both"\n\n[download]\n'
                'url = "https://cdn.modrinth.com/a.jar"\nhash-format = "sha512"\nhash = "ab"\n', encoding="utf-8")
            pins = vd.load_pins(Path(folder))
        self.assertEqual(pins, [{"file": "a.pw.toml", "url": "https://cdn.modrinth.com/a.jar",
                                 "hash": "ab", "hash_format": "sha512"}])

    def test_allowed_prefix_is_modrinth_cdn_only(self):
        self.assertTrue("https://cdn.modrinth.com/data/x.jar".startswith(vd.ALLOWED_PREFIX))
        self.assertFalse("https://cdn.modrinth.com.evil.example/x.jar".startswith(vd.ALLOWED_PREFIX))


if __name__ == "__main__":
    unittest.main()
