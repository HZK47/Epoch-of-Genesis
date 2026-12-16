import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "pack"))
import dep_audit  # noqa: E402


def version(project, *deps):
    return {"project_id": project, "dependencies": [{"project_id": p, "dependency_type": t} for p, t in deps]}


class DepAuditTests(unittest.TestCase):
    def test_missing_required_and_conflicts(self):
        versions = [
            version("A", ("L", "required"), ("B", "required"), ("X", "optional")),
            version("B", ("L", "required"), ("A", "incompatible")),
        ]
        missing, conflicts = dep_audit.analyse(versions, {"A", "B"})
        self.assertEqual(sorted(missing), ["L"])
        self.assertEqual(sorted(missing["L"]), ["A", "B"])
        self.assertEqual(dict(conflicts), {"A": ["B"]})

    def test_satisfied_and_unnamed_dependencies_ignored(self):
        versions = [version("A", ("B", "required"), (None, "required"), ("Z", "incompatible"))]
        missing, conflicts = dep_audit.analyse(versions, {"A", "B"})
        self.assertEqual(dict(missing), {})
        self.assertEqual(dict(conflicts), {})


if __name__ == "__main__":
    unittest.main()
