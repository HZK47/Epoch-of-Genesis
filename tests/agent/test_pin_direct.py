import sys
import tomllib
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "pack"))
import pin_direct as pd  # noqa: E402


def cand(url, version):
    return {"receipt_matches": True, "source_url": url, "version": version}


class PinDirectTests(unittest.TestCase):
    def test_source_allowlist(self):
        self.assertTrue(pd.source_allowed("https://maven.ftb.dev/releases/a/b.jar"))
        self.assertFalse(pd.source_allowed("http://maven.ftb.dev/a.jar"))
        self.assertFalse(pd.source_allowed("https://maven.ftb.dev.evil.example/a.jar"))
        self.assertFalse(pd.source_allowed("https://user@maven.ftb.dev/a.jar"))
        self.assertFalse(pd.source_allowed("https://maven.ftb.dev/a.jar?token=1"))
        self.assertFalse(pd.source_allowed(None))

    def test_redirect_allowlist(self):
        self.assertTrue(pd.redirect_allowed("https://release-assets.githubusercontent.com/x"))
        self.assertTrue(pd.redirect_allowed("https://storage.googleapis.com/art-ldtteam/x"))
        self.assertFalse(pd.redirect_allowed("https://githubusercontent.com.evil.example/x"))
        self.assertFalse(pd.redirect_allowed("https://evil.googleapis.com/x"))

    def test_choose_candidate_uses_version_to_disambiguate(self):
        a = cand("https://maven.ftb.dev/a-1.0.jar", "1.0")
        b = cand("https://maven.ftb.dev/a-2.0.jar", "2.0")
        self.assertEqual(pd.choose_candidate([a, b], "2.0")[0], b)
        self.assertEqual(pd.choose_candidate([a, b], "3.0")[1], "multiple_candidates_version_unmatched")
        self.assertEqual(pd.choose_candidate([a], "9")[0], a)
        self.assertEqual(pd.choose_candidate([cand("https://evil.example/a.jar", "1")], "1")[1], "no_allowed_candidate")

    def test_render_and_filename(self):
        text = pd.render_pw("A", "a.jar", "both", "https://maven.ftb.dev/a.jar", "ab")
        self.assertEqual(tomllib.loads(text)["download"]["hash-format"], "sha256")
        self.assertEqual(pd.jar_name("https://github.com/x/releases/download/v1/A%20b.jar"), "A b.jar")
        self.assertEqual(pd.jar_name("https://github.com/x/readme"), "")


if __name__ == "__main__":
    unittest.main()
