import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "pack"))
import pin_by_build as pbb  # noqa: E402


def v(number):
    return {"version_number": number}


class PinByBuildTests(unittest.TestCase):
    def test_build_token(self):
        self.assertEqual(pbb.build_token("6.0.10+mc1.21.1 (2026-04-21)"), "6.0.10+mc1.21.1")
        self.assertEqual(pbb.build_token("1.3.3"), "1.3.3")

    def test_exact_match_preferred(self):
        chosen, reason = pbb.select_version([v("1.3.3"), v("1.3.30")], "1.3.3")
        self.assertEqual(chosen, v("1.3.3"))
        self.assertEqual(reason, "")

    def test_ambiguous_and_missing_are_rejected(self):
        self.assertEqual(pbb.select_version([v("2.0"), v("2.0")], "2.0")[1], "ambiguous_exact")
        self.assertEqual(pbb.select_version([v("1.0")], "9.9")[1], "no_match")
        self.assertEqual(pbb.select_version([v("1.0")], "")[1], "no_recorded_build")

    def test_loose_match_requires_uniqueness(self):
        self.assertEqual(pbb.select_version([v("neoforge-1.21.1-4.2.0")], "4.2.0")[0], v("neoforge-1.21.1-4.2.0"))
        self.assertEqual(pbb.select_version([v("a-4.2.0"), v("b-4.2.0")], "4.2.0")[1], "ambiguous_loose")


if __name__ == "__main__":
    unittest.main()
