import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "pack"))
import rights_matrix as rm  # noqa: E402


class RightsMatrixTests(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(rm.classify("MIT", False)[0], "ok")
        self.assertEqual(rm.classify("LGPL-3.0-only", False)[0], "ok")
        self.assertEqual(rm.classify("MIT", True)[0], "hold")
        self.assertEqual(rm.classify("LicenseRef-All-Rights-Reserved", False)[0], "review")
        self.assertEqual(rm.classify("LicenseRef-Custom", False)[0], "review")
        self.assertEqual(rm.classify("CC-BY-NC-4.0", False)[0], "review")
        self.assertEqual(rm.classify("", False)[0], "review")
        self.assertEqual(rm.classify("Weird-1.0", False)[0], "review")

    def test_rows_flag_missing_metadata_and_holds(self):
        pins = [{"name": "A", "side": "both", "project_id": "p1", "version_id": "v1"},
                {"name": "B", "side": "client", "project_id": "p2", "version_id": "v2"},
                {"name": "C", "side": "both", "project_id": "p3", "version_id": "v3"}]
        projects = {"p1": {"slug": "a", "license": {"id": "MIT", "name": "MIT", "url": None}},
                    "p2": {"slug": "b", "license": {"id": "MIT", "name": "MIT", "url": None}}}
        rows = rm.build_rows(pins, projects, {"B"})
        self.assertEqual([r["review"] for r in rows], ["ok", "hold", "review"])
        self.assertEqual(rows[0]["project_url"], "https://modrinth.com/mod/a")
        self.assertEqual(rows[2]["review_reason"], "project metadata unavailable")


if __name__ == "__main__":
    unittest.main()
