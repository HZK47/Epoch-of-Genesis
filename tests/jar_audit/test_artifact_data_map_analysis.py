import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_data_map_analysis as audit


class DataMapAnalysisTests(unittest.TestCase):
    def setUp(self):
        (ROOT / '.tmp').mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / '.tmp', prefix='data-map-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = 'data/neoforge/data_maps/item/compostables.json'

    def candidate(self, rid, data):
        out = io.BytesIO()
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr(self.path, data)
        raw = out.getvalue()
        path = self.root / (rid + '.jar')
        path.write_bytes(raw)
        return {'record_id': rid, 'path': str(path), 'sha256': hashlib.sha256(raw).hexdigest(),
                'source_url': 'https://example.org/' + rid + '.jar'}

    def compare(self, *rows):
        participants = [{k: r[k] for k in ('record_id', 'sha256', 'source_url')} for r in rows]
        return audit.build([{'path': self.path, 'participants': participants}], list(rows))[0]

    def test_distinct_values_same_keys_and_controls_are_conditional(self):
        a = self.candidate('a', json.dumps({'replace': True, 'values': {'mod:x': {'chance': 0.3}, 'mod:y': 1}}))
        b = self.candidate('b', json.dumps({'neoforge:conditions': [], 'values': {'mod:x': {'chance': 0.4}, 'mod:y': 1}}))
        r = self.compare(b, a)
        self.assertEqual((r['shared_literal_key_count'], r['shared_keys_with_distinct_literal_values']), (2, 1))
        self.assertEqual(r['different_value_examples'][0]['key'], 'mod:x')
        self.assertTrue(r['participants'][0]['replace'])
        self.assertTrue(r['participants'][1]['conditions_present'])
        self.assertIn('custom mergers', r['scope'])
        self.assertEqual(r, self.compare(a, b))

    def test_duplicate_keys_and_invalid_shapes_are_incomplete(self):
        a = self.candidate('a', '{"values":{"mod:x":1}}')
        b = self.candidate('b', '{"values":{"mod:x":1,"mod:x":2}}')
        r = self.compare(a, b)
        self.assertTrue(r['scan_incomplete'])
        self.assertIn('Duplicate JSON', r['participants'][1]['error'])
        self.assertEqual(r['shared_literal_key_count'], 0)

    def test_altered_bytes_do_not_produce_false_comparison(self):
        a = self.candidate('a', '{"values":{"mod:x":1}}')
        b = self.candidate('b', '{"values":{"mod:x":2}}')
        Path(b['path']).write_bytes(b'changed')
        r = self.compare(a, b)
        self.assertTrue(r['scan_incomplete'])
        self.assertIn('hash mismatch', r['participants'][1]['error'])
        self.assertEqual(r['shared_keys_with_distinct_literal_values'], 0)


if __name__ == '__main__':
    unittest.main()
