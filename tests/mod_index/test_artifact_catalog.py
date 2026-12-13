"""Check artifact catalog identities and evidence links without network or cache."""
import json
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]


class ArtifactCatalogTests(unittest.TestCase):
    def test_artifact_provenance_is_linked_to_research(self):
        def load(path):
            return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        catalog = load(ROOT / "docs/research/artifact-catalog.jsonl")
        index = {r["record_id"]: r for r in load(ROOT / "docs/research/mod-index.jsonl")}
        self.assertTrue(catalog)
        self.assertEqual(len(catalog), len({(r["record_id"], r["sha256"]) for r in catalog}))
        for artifact in catalog:
            with self.subTest(record=artifact["record_id"], digest=artifact["sha256"]):
                self.assertRegex(artifact["sha256"], r"^[a-f0-9]{64}$")
                self.assertEqual("https", urlsplit(artifact["source_url"]).scheme)
                self.assertTrue(artifact["path"].startswith(".cache/mod-research/artifacts/"))
                self.assertEqual("eog-static-jar-audit/v1", artifact["inspection_schema"])
                self.assertIsInstance(artifact["declared_dependencies"], dict)
                self.assertIsInstance(artifact["declared_mod_versions"], dict)
                self.assertTrue(artifact["dependency_metadata_source"].strip())
                findings = index[artifact["record_id"]]["fresh_research"]["findings"]
                matching = [f for f in findings if f["field"] in ("artifact_candidate", "alternative_candidate") and
                            f["source_url"] == artifact["source_url"] and artifact["sha256"] in f["summary"]]
                self.assertTrue(matching)
                if all(f["field"] == "alternative_candidate" for f in matching):
                    self.assertIn("alternative", artifact.get("scope", "").lower())
                    self.assertTrue(any("alternative" in f.get("scope", "").lower() for f in matching))


if __name__ == "__main__":
    unittest.main()
