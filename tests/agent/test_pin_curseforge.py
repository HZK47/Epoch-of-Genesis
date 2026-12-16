import sys
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "pack"))
import pin_curseforge as cf  # noqa: E402


class PinCurseForgeTests(unittest.TestCase):
    def test_parse_source(self):
        self.assertEqual(cf.parse_source("https://www.curseforge.com/api/v1/mods/260262/files/8309722/download"),
                         ("260262", "8309722"))
        self.assertIsNone(cf.parse_source("https://www.curseforge.com/api/v1/mods/1/files/2/download?x=1"))
        self.assertIsNone(cf.parse_source("https://evil.example/api/v1/mods/1/files/2/download"))
        self.assertIsNone(cf.parse_source(None))

    def test_host_allowed(self):
        self.assertTrue(cf.host_allowed("https://mediafilez.forgecdn.net/files/1/2/a.jar"))
        self.assertFalse(cf.host_allowed("https://forgecdn.net.evil.example/a.jar"))
        self.assertFalse(cf.host_allowed("http://mediafilez.forgecdn.net/a.jar"))

    def test_filename_from_url(self):
        self.assertEqual(cf.filename_from_url("https://x.forgecdn.net/f/Tool%20Belt-1.jar"), "Tool Belt-1.jar")
        self.assertEqual(cf.filename_from_url("https://x.forgecdn.net/f/readme.txt"), "")

    def test_render_is_valid_toml_with_curseforge_ids(self):
        text = cf.render_pw("Tool Belt", "ToolBelt.jar", "both", "https://www.curseforge.com/api/v1/mods/1/files/2/download",
                            "ab", "1", "2")
        data = tomllib.loads(text)
        self.assertEqual(data["update"]["curseforge"], {"file-id": 2, "project-id": 1})
        self.assertEqual(data["download"]["hash-format"], "sha256")


if __name__ == "__main__":
    unittest.main()
