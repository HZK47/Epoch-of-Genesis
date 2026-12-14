import copy, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import woodland_loot_probe as m

class WoodlandLootTests(unittest.TestCase):
    def setUp(self):
        self.data={
            "manifest:000651":{"resource_sha256":"a", "table":{"pools":[{"rolls":{"min":0,"max":1},"entries":[{"name":"benssharks:mutated_egg"},{"name":"benssharks:shark_fin"}]}]}},
            "manifest:001135":{"resource_sha256":"b", "table":{"pools":[{"entries":[{"name":"minecraft:trial_key","functions":[{"function":"set_name","target":"item_name","name":[{"text":"Mansion Key"}]}]}]}]}}
        }
    def test_expected_structures_are_accepted(self):
        m.check(self.data)
    def test_unrelated_text_cannot_masquerade_as_key_name(self):
        data=copy.deepcopy(self.data)
        data["manifest:001135"]["table"]["pools"][0]["entries"][0]["functions"]=[{"function":"set_lore","text":"Mansion Key"}]
        with self.assertRaisesRegex(ValueError,"key function"):
            m.check(data)
    def test_identical_resources_are_not_reported_as_collision(self):
        data=copy.deepcopy(self.data)
        data["manifest:001135"]["resource_sha256"]="a"
        with self.assertRaisesRegex(ValueError,"identical"):
            m.check(data)

if __name__=="__main__":
    unittest.main()
