"""Targeted guards for railway loot-table static analysis."""
import sys, unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import railway_track_loot_probe as p

class RailwayTrackLootTests(unittest.TestCase):
    def test_root_data_conditions_are_distinct_from_nested_loot_conditions(self):
        obj={'pools':[{'conditions':[{'condition':'minecraft:survives_explosion'}]}]}
        result=p.classify(p.PREFIX+'blue_skies_bluebright.json',obj)
        self.assertFalse(result['root_conditions']);self.assertFalse(result['root_neoforge_conditions'])
        self.assertEqual('blue_skies',result['group'])
    def test_legacy_root_shape_and_reported_modids(self):
        result=p.classify(p.PREFIX+'byg_aspen.json',{'conditions':[{'condition':'neoforge:mod_loaded','modid':'byg'}]})
        self.assertEqual(['byg'],result['modids']);self.assertTrue(result['root_conditions'])
        self.assertFalse(result['root_neoforge_conditions'])
    def test_neoforge_root_key_is_not_misclassified_as_legacy(self):
        result=p.classify(p.PREFIX+'byg_aspen.json',{'neoforge:conditions':[{'type':'neoforge:mod_loaded','modid':'byg'}]})
        self.assertTrue(result['root_neoforge_conditions']);self.assertFalse(result['root_conditions'])
    def test_duplicate_keys_and_nonfinite_numbers_rejected(self):
        for raw in (b'{"conditions":[],"conditions":[]}',b'{"value":NaN}',b'[]'):
            with self.subTest(raw=raw),self.assertRaises(ValueError):p.strict_json(raw)
    def test_unexpected_root_condition_shape_is_rejected(self):
        for obj in ({'conditions':{}},{'conditions':[{'type':'neoforge:mod_loaded'}]}):
            with self.subTest(obj=obj),self.assertRaises(ValueError):p.classify(p.PREFIX+'foo.json',obj)
    def test_held_candidate_rejected_before_archive_open(self):
        exists=Path.exists
        with patch.object(Path,'exists',autospec=True,side_effect=lambda x:x.name=='.git' or exists(x)), \
             patch.object(p.artifact_rights,'load_current_policy',return_value={}), \
             patch.object(p.artifact_rights,'assert_allowed',side_effect=p.artifact_rights.RightsHoldError('held')), \
             patch.object(p.zipfile,'ZipFile') as archive:
            with self.assertRaises(p.artifact_rights.RightsHoldError):p.inspect(ROOT)
            archive.assert_not_called()

if __name__=='__main__':unittest.main()
