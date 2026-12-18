"""PERF-003: the flag set follows the heap size."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('eog_jvm_presets', ROOT / 'tools/pack/jvm_presets.py')
presets = importlib.util.module_from_spec(spec)
spec.loader.exec_module(presets)


class JvmPresetTest(unittest.TestCase):
    def test_small_heaps_use_g1_with_string_deduplication(self):
        for name in ('potato', 'low', 'medium', 'high'):
            args = presets.flags(name)
            self.assertIn('-XX:+UseG1GC', args)
            self.assertIn('-XX:+UseStringDeduplication', args)
            self.assertNotIn('-XX:+UseZGC', args)

    def test_ultra_uses_generational_zgc(self):
        args = presets.flags('ultra')
        self.assertIn('-XX:+UseZGC', args)
        self.assertIn('-XX:+ZGenerational', args)
        self.assertNotIn('-XX:+UseG1GC', args)

    def test_heap_boundaries(self):
        self.assertIn('-XX:+UseG1GC', presets.flags('x', 16))
        self.assertIn('-XX:+UseZGC', presets.flags('x', 24))
        with self.assertRaises(ValueError):
            presets.flags('x', 20)

    def test_unknown_preset_is_an_error(self):
        with self.assertRaises(ValueError):
            presets.flags('nope')

    def test_heap_matches_the_spec_table(self):
        self.assertEqual(['-Xms5G', '-Xmx5G'], presets.flags('potato')[:2])
        self.assertEqual(['-Xms14G', '-Xmx14G'], presets.flags('high')[:2])


if __name__ == '__main__':
    unittest.main()
