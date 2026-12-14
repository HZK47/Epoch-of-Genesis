import importlib.util
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import world_host_mixin_probe as probe


class WorldHostProbeTests(unittest.TestCase):
    def test_rights_hold_stops_before_candidate_or_library_read(self):
        with patch.object(probe.artifact_rights,'load_policy',return_value={}), \
             patch.object(probe.artifact_rights,'assert_allowed',side_effect=ValueError('rights held')), \
             patch.object(probe,'checked',side_effect=AssertionError('content was opened')):
            with self.assertRaisesRegex(ValueError,'rights held'):
                probe.run()

    def test_expected_probe_output_records_null_without_runtime_claim(self):
        self.assertIn('client_null_entries=1',probe.EXPECTED)
        evidence=__import__('json').loads((ROOT/'docs/research/world-host-mixin-probe.json').read_text(encoding='utf-8'))
        self.assertIn('not full loader',evidence['scope'])
        self.assertIn('Annotation processing is disabled',evidence['restrictions'])
        self.assertEqual(evidence['candidate_sha256'],probe.SHA[probe.JAR])


if __name__=='__main__':
    unittest.main()
