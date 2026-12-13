"""Validate compatibility leads against the source-backed research index."""
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]


class WatchlistEvidenceTests(unittest.TestCase):
    def test_watchlist_links_to_actual_record_and_finding(self):
        load = lambda path: [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        index = {row["record_id"]: row for row in load(ROOT / "docs/research/mod-index.jsonl")}
        evidence = {row["record_id"]: row for row in load(ROOT / "docs/research/research-findings.jsonl")}
        entries = load(ROOT / "docs/research/compatibility-watchlist.jsonl")
        self.assertTrue(entries)
        self.assertEqual(len(entries), len({row["id"] for row in entries}))
        for row in entries:
            with self.subTest(lead=row["id"]):
                self.assertEqual("source_reported_unverified", row["status"])
                self.assertTrue(row["next_action"].strip())
                self.assertTrue(row["affected_record_ids"])
                self.assertTrue(all(record_id in index for record_id in row["affected_record_ids"]))
                findings = evidence[row["evidence_record_id"]]["findings"]
                self.assertTrue(any(f["field"] == row["evidence_field"]
                                    and f["source_url"] == row["evidence_source_url"]
                                    and f["summary"] == row["source_claim"] for f in findings))


if __name__ == "__main__":
    unittest.main()
