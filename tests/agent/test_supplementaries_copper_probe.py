import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("supplementaries_copper_probe", Path(__file__).resolve().parents[2] / "tools/agent/supplementaries_copper_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

class GuardTests(unittest.TestCase):
    def test_exact_item_exists_condition(self):
        self.assertTrue(probe.item_guard({"neoforge:conditions": [{"type": "neoforge:item_exists", "item": "minecraft:copper_torch"}]}))

    def test_mod_loaded_is_not_an_item_guard(self):
        self.assertFalse(probe.item_guard({"neoforge:conditions": [{"type": "neoforge:mod_loaded", "modid": "vanillabackport"}]}))

    def test_other_item_does_not_count(self):
        self.assertFalse(probe.item_guard({"neoforge:conditions": [{"type": "neoforge:item_exists", "item": "minecraft:torch"}]}))

if __name__ == "__main__":
    unittest.main()
