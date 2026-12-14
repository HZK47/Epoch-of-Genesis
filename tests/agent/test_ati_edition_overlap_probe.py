import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "agent"))
import ati_edition_overlap_probe as probe


def fixture():
    found = {}
    for rid, values, rolls, names in [
        ("manifest:001103", ((80, 70, 88), (150, 125, 34562347)), (1, 3),
         ("minecraft:redstone", "minecraft:flint")),
        ("manifest:001104", ((70, 69, 93), (111, 99, 34562347)), (0, 1),
         ("minecraft:gold_ingot", "minecraft:emerald")),
    ]:
        resources = {}
        for name, (spacing, separation, salt) in zip(("large", "rare"), values):
            resources[name] = {
                "placement": {"type": "minecraft:random_spread", "spacing": spacing,
                              "separation": separation, "salt": salt},
                "structures": [{"structure": "ati_structures:example", "weight": 1}],
            }
        resources["armory"] = {"pools": [{"rolls": {"min": rolls[0], "max": rolls[1]},
                                           "entries": [{"name": n} for n in names]}]}
        found[rid] = {"json": resources}
    return found, {"chest_loot_different": 20, "structure_template_different": 47,
                   "structure_set_different": 6}


class ProbeTests(unittest.TestCase):
    def test_observations_are_accepted(self):
        found, counts = fixture()
        probe.verify(found, counts)

    def test_structure_set_change_is_rejected(self):
        found, counts = fixture()
        found["manifest:001104"]["json"]["rare"]["placement"]["salt"] += 1
        with self.assertRaises(ValueError):
            probe.verify(found, counts)

    def test_loot_entry_change_is_rejected(self):
        found, counts = fixture()
        found["manifest:001104"]["json"]["armory"]["pools"][0]["entries"] = []
        with self.assertRaises(ValueError):
            probe.verify(found, counts)

    def test_different_structure_members_are_rejected(self):
        found, counts = fixture()
        found["manifest:001103"]["json"]["large"]["structures"] = []
        with self.assertRaises(ValueError):
            probe.verify(found, counts)


if __name__ == "__main__":
    unittest.main()
