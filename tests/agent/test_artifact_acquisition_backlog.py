import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[2]


class AcquisitionBacklogTests(unittest.TestCase):
    def test_candidates_have_unique_source_backed_identity_and_visible_audit_status(self):
        load = lambda path: [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x]
        rows = load(ROOT / 'docs/research/artifact-acquisition-backlog.jsonl')
        findings = {r['record_id']: r for r in load(ROOT / 'docs/research/research-findings.jsonl')}
        catalog = {(r['record_id'], r['sha256']) for r in load(ROOT / 'docs/research/artifact-catalog.jsonl')}
        self.assertTrue(rows)
        self.assertEqual(len(rows), len({(r['record_id'], r['sha256']) for r in rows}))
        for row in rows:
            with self.subTest(record_id=row['record_id']):
                self.assertEqual(row['name'], findings[row['record_id']]['name'])
                self.assertTrue(re.fullmatch('[0-9a-f]{64}', row['sha256']))
                self.assertEqual('sha512', row['upstream_checksum_algorithm'])
                self.assertTrue(re.fullmatch('[0-9a-f]{128}', row['upstream_checksum']))
                self.assertGreater(row['size_bytes'], 0)
                self.assertTrue(row['path'].startswith('.cache/mod-research/artifacts/'))
                self.assertTrue(row['receipt_path'].startswith('.cache/mod-research/artifacts/'))
                self.assertNotIn((row['record_id'], row['sha256']), catalog)
                matches = [f for f in findings[row['record_id']]['findings']
                           if f['field'] in ('artifact_candidate', 'alternative_candidate')
                           and f['source_url'] == row['source_url'] and row['sha256'] in f['summary']]
                self.assertTrue(matches)
                if all(f['field'] == 'alternative_candidate' for f in matches):
                    self.assertRegex(row['scope'].lower(), r'alternat(?:ive|e)')
                    self.assertTrue(any(re.search(r'alternat(?:ive|e)', f['scope'].lower()) for f in matches))
                if row['outer_audit_errors']:
                    self.assertEqual('verified_candidate_needs_audit_review', row['status'])
                    self.assertTrue(row['outer_audit_limits'])
                elif row['status'] == 'verified_candidate_packaging_review':
                    self.assertTrue(row['packaging_review_reason'])
                    self.assertTrue(any(f['field'] in ('loader_packaging_mismatch', 'metadata_structure_risk')
                                        and f['source_url'] == row['source_url']
                                        for f in findings[row['record_id']]['findings']))
                else:
                    self.assertEqual('verified_candidate_pending_catalog', row['status'])


if __name__ == '__main__':
    unittest.main()
