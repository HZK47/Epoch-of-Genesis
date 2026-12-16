import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "pack"))
import pin_modrinth as pin  # noqa: E402


class PinModrinthTests(unittest.TestCase):
    def test_ids_from_source(self):
        url = "https://api.modrinth.com/maven/maven/modrinth/hFUzfDsn/snhDYBxP/hFUzfDsn-snhDYBxP.jar"
        self.assertEqual(pin.ids_from_source(url), ("hFUzfDsn", "snhDYBxP"))
        self.assertIsNone(pin.ids_from_source("https://example.com/a.jar"))
        self.assertIsNone(pin.ids_from_source(None))

    def test_side_mapping_follows_pkg004(self):
        self.assertEqual(pin.pack_side("Both"), "both")
        self.assertEqual(pin.pack_side("Client only"), "client")
        self.assertEqual(pin.pack_side("Server only"), "both")
        with self.assertRaises(ValueError):
            pin.pack_side("Nowhere")

    def test_slug(self):
        self.assertEqual(pin.slug("Bosses of Mass Destruction Forge"), "bosses-of-mass-destruction-forge")
        self.assertEqual(pin.slug("!!!"), "mod")

    def base(self):
        return {
            "id": "v1", "project_id": "p1", "loaders": ["neoforge"], "game_versions": ["1.21.1"],
            "files": [{"size": 5, "hashes": {"sha512": "ab"}, "url": "https://cdn.modrinth.com/x.jar"}],
        }

    def test_verify_accepts_exact_match(self):
        entry, reason = pin.verify_version(self.base(), "v1", "p1", 5, "ab")
        self.assertEqual(reason, "")
        self.assertIsNotNone(entry)

    def test_verify_rejects_mismatches(self):
        cases = [
            (lambda d: d.update(id="other"), "api_identity_mismatch"),
            (lambda d: d.update(loaders=["forge"]), "not_neoforge"),
            (lambda d: d.update(game_versions=["1.20.1"]), "not_minecraft_1_21_1"),
            (lambda d: d["files"][0]["hashes"].update(sha512="zz"), "no_file_matches_local_candidate"),
            (lambda d: d["files"][0].update(size=6), "no_file_matches_local_candidate"),
            (lambda d: d["files"][0].update(url="https://evil.example/x.jar"), "unexpected_download_host"),
        ]
        for mutate, expected in cases:
            data = self.base()
            mutate(data)
            entry, reason = pin.verify_version(data, "v1", "p1", 5, "ab")
            self.assertIsNone(entry)
            self.assertEqual(reason, expected)

    def test_render_escapes_and_has_required_keys(self):
        text = pin.render_pw('A "Mod"', "a.jar", "both", "https://cdn.modrinth.com/a.jar", "ab", "p1", "v1")
        self.assertIn('name = "A \\"Mod\\""', text)
        self.assertIn('hash-format = "sha512"', text)
        self.assertIn("[update.modrinth]", text)

    def test_non_bmp_names_produce_valid_toml(self):
        import tomllib
        text = pin.render_pw("Fire \U0001F525 Mod", "a.jar", "both", "https://cdn.modrinth.com/a.jar", "ab", "p1", "v1")
        self.assertEqual(tomllib.loads(text)["name"], "Fire \U0001F525 Mod")


if __name__ == "__main__":
    unittest.main()
