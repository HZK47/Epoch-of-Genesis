import json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import ars_elemental_version_probe as probe

class ArsElementalVersionProbeTests(unittest.TestCase):
    def test_exact_observed_candidate_and_version(self):
        report=json.loads(probe.OUTPUT.read_text(encoding='utf-8'))
        self.assertEqual(report['elemental']['sha256'],probe.ELEMENTAL[1])
        self.assertEqual(report['nouveau']['sha256'],probe.NOUVEAU[1])
        self.assertEqual(report['nouveau']['declared_version'],'${file.jarVersion}')
        self.assertEqual(report['nouveau']['comparison_version'],'5.14.0')
        self.assertEqual(report['elemental']['declared_dependency']['versionRange'],'[1.21.1-5.14,)')

    def test_synthetic_controls_are_distinguished_from_real_candidate(self):
        report=json.loads(probe.OUTPUT.read_text(encoding='utf-8'));cases={x['case']:x for x in report['comparisons']}
        self.assertTrue(cases['actual_candidate']['range_contains_version'])
        self.assertFalse(cases['actual_candidate']['synthetic_control'])
        self.assertTrue(cases['synthetic_unqualified_older']['range_contains_version'])
        self.assertTrue(cases['synthetic_unqualified_older']['synthetic_control'])
        self.assertFalse(cases['synthetic_qualified_older']['range_contains_version'])
        self.assertTrue(cases['synthetic_exact_lower']['range_contains_version'])
        self.assertTrue(cases['starbuncle_actual_candidate']['range_contains_version'])
        self.assertEqual(cases['starbuncle_actual_candidate']['declared_range'],'[3.17.0,)')
        self.assertIn('Synthetic versions are controls',report['limitations'][0])

    def test_external_input_path_is_rejected(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='ars-range-unrelated-',dir=ROOT/'.tmp') as other:
            with self.assertRaisesRegex(ValueError,'parent checkout'):probe.inspect(Path(other))

    def test_rights_check_precedes_candidate_open(self):
        with patch.object(probe.artifact_rights,'assert_allowed',side_effect=ValueError('held')), \
             patch.object(probe.helpers,'checked',side_effect=AssertionError('opened held content')):
            with self.assertRaisesRegex(ValueError,'held'):probe.inspect(ROOT)

if __name__=='__main__':unittest.main()
