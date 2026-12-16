import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "pack"))
import pin_dependency as pd  # noqa: E402

PROJECT = {"id": "AbC123", "slug": "demo-lib", "title": "Demo Lib", "client_side": "required",
           "server_side": "required", "license": {"id": "MIT"}}


def version(number="1.0", loaders=("neoforge",), games=("1.21.1",), files=None):
    files = files if files is not None else [{"primary": True, "filename": "demo-1.0.jar",
                                              "url": "https://cdn.modrinth.com/data/AbC123/versions/v1/demo-1.0.jar",
                                              "hashes": {"sha512": "ab" * 64}}]
    return {"id": "v1", "version_number": number, "loaders": list(loaders), "game_versions": list(games), "files": files}


class PinDependencyTest(unittest.TestCase):
    def test_side_follows_modrinth_support_flags(self):
        self.assertEqual(pd.choose_side(PROJECT), "both")
        self.assertEqual(pd.choose_side({**PROJECT, "server_side": "unsupported"}), "client")
        self.assertEqual(pd.choose_side({**PROJECT, "client_side": "unsupported"}), "server")

    def test_exactly_one_matching_version_is_required(self):
        self.assertEqual(pd.select_version([version("1.0"), version("2.0")], "2.0")["version_number"], "2.0")
        with self.assertRaises(SystemExit):
            pd.select_version([version("1.0")], "9.9")
        with self.assertRaises(SystemExit):
            pd.select_version([version("1.0", loaders=("fabric",))], "1.0")
        with self.assertRaises(SystemExit):
            pd.select_version([version("1.0", games=("1.20.1",))], "1.0")
        with self.assertRaises(SystemExit):
            pd.select_version([version("1.0"), version("1.0")], "1.0")

    def test_render_writes_hash_url_and_update_block(self):
        text, file = pd.render(PROJECT, version(), "both")
        self.assertIn('hash-format = "sha512"', text)
        self.assertIn('hash = "' + "ab" * 64 + '"', text)
        self.assertIn('mod-id = "AbC123"', text)
        self.assertEqual(file["filename"], "demo-1.0.jar")

    def test_render_rejects_a_version_without_a_single_jar(self):
        with self.assertRaises(SystemExit):
            pd.render(PROJECT, version(files=[]), "both")
        zip_file = [{"primary": True, "filename": "pack.zip", "url": "https://x/pack.zip", "hashes": {"sha512": "00"}}]
        with self.assertRaises(SystemExit):
            pd.render(PROJECT, version(files=zip_file), "both")


if __name__ == "__main__":
    unittest.main()
