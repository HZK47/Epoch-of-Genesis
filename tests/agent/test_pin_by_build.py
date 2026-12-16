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

    def test_recorded_date_breaks_exact_ties_only(self):
        a = {"version_number": "1.0", "date_published": "2026-01-02T00:00:00Z", "id": "a"}
        b = {"version_number": "1.0", "date_published": "2026-03-04T00:00:00Z", "id": "b"}
        self.assertEqual(pbb.select_version([a, b], "1.0", "2026-03-04")[0], b)
        self.assertEqual(pbb.select_version([a, b], "1.0", "2027-01-01")[1], "ambiguous_exact")
        same = dict(b, id="c")
        self.assertEqual(pbb.select_version([a, b, same], "1.0", "2026-03-04")[1], "ambiguous_same_date")
        self.assertEqual(pbb.build_date("1.0 (2026-03-04)"), "2026-03-04")
        self.assertEqual(pbb.build_date("1.0"), "")


if __name__ == "__main__":
    unittest.main()
