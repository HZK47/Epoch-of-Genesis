import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "pack"))
import side_audit as sa  # noqa: E402


class SideAuditTests(unittest.TestCase):
    def test_findings(self):
        pins = {"A": {"name": "A", "side": "client"}, "B": {"name": "B", "side": "both"},
                "C": {"name": "C", "side": "both"}, "L": {"name": "Lib", "side": "client"}}
        projects = {"A": {"server_side": "required"}, "B": {"client_side": "required"},
                    "C": {"client_side": "unsupported"}, "L": {}}
        versions = [{"project_id": "B", "dependencies": [{"project_id": "L", "dependency_type": "required"},
                                                         {"project_id": "A", "dependency_type": "optional"}]},
                    {"project_id": "A", "dependencies": [{"project_id": "L", "dependency_type": "required"}]}]
        result = sa.analyse(pins, projects, versions)
        self.assertEqual(result["server_required_but_client_only"], ["A"])
        self.assertEqual(result["client_only_dependency"], [{"mod": "B", "requires_client_only": "Lib"}])
        self.assertEqual(result["info_client_unsupported_but_installed_on_client"], ["C"])


if __name__ == "__main__":
    unittest.main()
