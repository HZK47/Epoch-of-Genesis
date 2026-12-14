import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import maven_baseline_probe as m

class MavenBaselineSelectionTests(unittest.TestCase):
    def setUp(self):
        self.sha = "a" * 64
        self.catalog = [{"record_id": "manifest:000001", "sha256": self.sha, "mod_ids": ["example"]}]
        self.row = {"source_record_id": "manifest:000001", "source_sha256": self.sha,
                    "source_metadata": "META-INF/neoforge.mods.toml", "declaring_mod_id": "example",
                    "status": "range_unknown", "declared_range": "[21.0.0-beta,)",
                    "baseline_version": "21.1.268", "loader_fallback_version": "21.0.166"}
        self.policy = {"record_ids": set(), "sha256": set(), "reason": "fixture"}
    def test_includes_only_unresolved_owned_neoforge_declarations(self):
        orphan = dict(self.row, declaring_mod_id="someone_else")
        wrong = dict(self.row, source_metadata="META-INF/mods.toml")
        known = dict(self.row, status="within_baseline_range")
        result, skipped = m.candidates([self.row, orphan, wrong, known], self.catalog, self.policy)
        self.assertEqual([self.row], result)
        self.assertEqual(1, skipped["undeclared_or_unknown_owner"])
        self.assertEqual(1, skipped["non_neoforge_metadata"])
    def test_held_id_and_hash_alias_are_skipped(self):
        alias = dict(self.row, source_record_id="manifest:000002")
        policy = dict(self.policy, sha256={self.sha})
        result, skipped = m.candidates([self.row, alias], self.catalog, policy)
        self.assertEqual([], result)
        self.assertEqual(2, skipped["rights_hold"])
    def test_rejects_control_characters_and_oversized_expressions(self):
        bad = [dict(self.row, declared_range="a" + chr(10) + "b"), dict(self.row, declared_range="x"*257)]
        result, skipped = m.candidates(bad, self.catalog, self.policy)
        self.assertEqual([], result)
        self.assertEqual(2, skipped["unsupported_input"])

if __name__ == "__main__":
    unittest.main()
