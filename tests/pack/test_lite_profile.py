"""PERF-002: the Lite selector drops only unprotected client-only cosmetic mods."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('eog_lite_profile', ROOT / 'tools/pack/lite_profile.py')
lite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lite)

PURPOSE = 'Purpose and role in the pack'


def row(side='Client only', area='QoL & UI', decision='Include', purpose='Better footstep sounds'):
    return {'Mod': 'x', 'Side': side, 'Area': area, 'Decision': decision, PURPOSE: purpose}


class LiteProfileTest(unittest.TestCase):
    def test_reviewed_keep_list_is_never_excluded(self):
        names = lite.lite_exclusions()
        for kept in lite.KEEP:
            self.assertNotIn(kept, names)
        self.assertEqual(39, len(names))

    def test_a_client_only_sound_mod_is_dropped(self):
        self.assertTrue(lite.is_lite_exclusion(row()))

    def test_content_mods_that_both_sides_need_stay(self):
        self.assertFalse(lite.is_lite_exclusion(row(side='Both')))

    def test_performance_library_and_core_mods_stay(self):
        self.assertFalse(lite.is_lite_exclusion(row(area='Performance')))
        self.assertFalse(lite.is_lite_exclusion(row(area='Library')))
        self.assertFalse(lite.is_lite_exclusion(row(decision='Core')))

    def test_a_client_only_utility_without_a_cosmetic_purpose_stays(self):
        self.assertFalse(lite.is_lite_exclusion(row(purpose='Recipe viewer with bookmarks')))

    def test_the_real_manifest_gives_a_nonempty_reviewable_list(self):
        names = lite.lite_exclusions()
        self.assertTrue(10 < len(names) < 150, len(names))


if __name__ == '__main__':
    unittest.main()
