"""Guard the evidence parser against ambiguous or out-of-scope bytecode."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('sable_probe', ROOT / 'tools/agent/sable_attachment_probe.py')
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class SableAttachmentProbeTests(unittest.TestCase):
    def test_local_variable_must_cover_the_call_and_match_slot_and_type(self):
        block = ('LocalVariableTable:\n'
                 '      Start  Length  Slot  Name   Signature\n'
                 '         10      15     9 chunkTag   Lnet/minecraft/nbt/CompoundTag;\n'
                 '         25      20     9 chunkTag   Ljava/lang/String;\n')
        self.assertTrue(probe.local_at(block, 9, 'chunkTag', 24))
        self.assertFalse(probe.local_at(block, 9, 'chunkTag', 25))
        self.assertFalse(probe.local_at(block, 1, 'chunkTag', 24))
        self.assertFalse(probe.local_at(block, 9, 'tag', 24))

    def test_call_must_be_unique_and_prefix_does_not_cross_the_call(self):
        block = ('  0: getstatic #1 // Field platform\n'
                 '  3: aload_1\n  4: aload_2\n  5: invokevirtual #2 // Method registry\n'
                 '  8: aload 8\n  10: invokeinterface #3 // InterfaceMethod writeChunkAttachments:\n'
                 '  15: aload_0\n')
        offset, prefix = probe.call_prefix(block, 'writeChunkAttachments:')
        self.assertEqual(offset, 10)
        self.assertEqual(len(prefix), 5)
        self.assertTrue(prefix[1].endswith('aload_1'))
        with self.assertRaises(ValueError):
            probe.call_prefix(block + '  16: invokeinterface #3 // InterfaceMethod writeChunkAttachments:\n', 'writeChunkAttachments:')
        with self.assertRaises(ValueError):
            probe.call_prefix(block, 'readChunkAttachments:')

    def test_method_lookup_rejects_ambiguous_signatures(self):
        block = '  public void save();\n    Code:\n       0: return\n'
        self.assertIn('return', probe.method(block, 'public void save();'))
        with self.assertRaises(ValueError):
            probe.method(block + block, 'public void save();')
        with self.assertRaises(ValueError):
            probe.method(block, 'public void load();')


if __name__ == '__main__':
    unittest.main()
