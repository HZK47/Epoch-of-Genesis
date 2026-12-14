import sys, unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools/agent'))
import jei_alternative_api_probe as probe

class AlternativeApiTests(unittest.TestCase):
    def test_each_variant_is_checked_and_original_provider_restored(self):
        seen=[]; original=probe.base.JARS['jei']
        def fake(root):
            seen.append(probe.base.JARS['jei'])
            return {'candidate':probe.base.JARS['jei'][1]}
        with patch.object(probe.base,'inspect',side_effect=fake):
            result=probe.inspect(Path('fixture'))
        self.assertEqual([x[1] for x in seen],list(probe.ALTERNATIVES.values()))
        self.assertEqual(set(result['alternatives']),set(probe.ALTERNATIVES))
        self.assertEqual(probe.base.JARS['jei'],original)

    def test_provider_restored_if_check_fails(self):
        original=probe.base.JARS['jei']
        with patch.object(probe.base,'inspect',side_effect=ValueError('held')):
            with self.assertRaisesRegex(ValueError,'held'):probe.inspect(Path('fixture'))
        self.assertEqual(probe.base.JARS['jei'],original)

if __name__=='__main__':unittest.main()
