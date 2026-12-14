import io
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import toms_inventory_probe as probe

NETWORK = '''  public void build(something);
        91: new #64 // class java/util/HashSet
        94: dup
        95: invokespecial #66 // Method java/util/HashSet."<init>":()V
        98: astore 5
       100: aload 4
       112: invokeinterface #91, 2 // InterfaceMethod java/util/stream/Stream.flatMap:
       117: aload 5
       119: invokedynamic #97, 0 // InvokeDynamic #1:test:(Ljava/util/Set;)Ljava/util/function/Predicate;
       124: invokeinterface #101, 2 // InterfaceMethod java/util/stream/Stream.filter:
       140: invokestatic #121 // Method java/util/stream/Collectors.groupingBy:
  private static boolean lambda$build$1(something);
       2: invokeinterface #213, 1 // InterfaceMethod com/tom/storagemod/inventory/IInventoryAccess.get:()Ljava/lang/Object;
       7: invokeinterface #76, 2 // InterfaceMethod java/util/Set.add:(Ljava/lang/Object;)Z
      12: ireturn
  private static void other();
BootstrapMethods:
  1: #302 REF_invokeStatic java/lang/invoke/LambdaMetafactory.metafactory:
    Method arguments:
      #292 REF_invokeStatic com/tom/storagemod/inventory/MultiInventoryAccess.lambda$build$1:(Ljava/util/Set;Lcom/tom/storagemod/inventory/IInventoryAccess;)Z
'''


class ProbeTests(unittest.TestCase):
    def test_filter_chain_and_callback(self):
        probe.check_network(NETWORK)
        for old, new in [('#1:test:', '#2:test:'), ('117: aload 5', '117: aload 4'), ('Set.add:', 'Set.remove:'), ('REF_invokeStatic com/tom', 'REF_invokeVirtual com/tom'), ('java/util/HashSet', 'java/util/IdentityHashMap')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                probe.check_network(NETWORK.replace(old, new))

    def test_bootstrap_must_match_its_own_entry(self):
        altered = NETWORK.replace('      #292 REF_invokeStatic com/tom', '  2: wrong target\n      #292 REF_invokeStatic com/tom')
        with self.assertRaisesRegex(ValueError, 'bootstrap'):
            probe.check_network(altered)

    def test_clearable_checks_interface_and_field_and_target(self):
        text = '''public class com.example.Terminal extends Object implements net.minecraft.world.Clearable {
  public void clearContent();
       1: getfield #42 // Field craftMatrix:LThing;
       4: invokeinterface #379, 1 // InterfaceMethod CraftingContainer.clearContent:()V
  public void another();
'''
        check = lambda s: probe.check_clearable(s, 'com.example.Terminal', r'Field craftMatrix:', r'CraftingContainer\.clearContent:\(\)V')
        check(text)
        for old, new in [('net.minecraft.world.Clearable', 'other.Interface'), ('craftMatrix', 'otherField'), ('CraftingContainer.clearContent', 'CraftingContainer.setChanged')]:
            with self.subTest(old=old), self.assertRaises(ValueError):
                check(text.replace(old, new))

    def test_held_candidate_blocked_before_archive_or_javap(self):
        original_exists = Path.exists
        with patch.object(Path, 'exists', autospec=True, side_effect=lambda p: p.name == '.git' or original_exists(p)), \
             patch.object(probe.artifact_rights, 'load_current_policy', return_value={}), \
             patch.object(probe.artifact_rights, 'assert_allowed', side_effect=probe.artifact_rights.RightsHoldError('held')), \
             patch.object(probe.zipfile, 'ZipFile') as archive, \
             patch.object(probe.subprocess, 'run') as javap:
            with self.assertRaises(probe.artifact_rights.RightsHoldError):
                probe.inspect(ROOT)
            archive.assert_not_called()
            javap.assert_not_called()

    def test_digest_mismatch_rejected_before_archive_or_javap(self):
        original_exists, original_stat = Path.exists, Path.stat
        def fake_stat(path, *args, **kwargs):
            return SimpleNamespace(st_size=1) if path.suffix == '.jar' else original_stat(path, *args, **kwargs)
        with patch.object(Path, 'exists', autospec=True, side_effect=lambda p: p.name == '.git' or original_exists(p)), \
             patch.object(Path, 'stat', autospec=True, side_effect=fake_stat), \
             patch.object(Path, 'open', return_value=io.BytesIO(b'wrong artifact')), \
             patch.object(probe.artifact_rights, 'load_current_policy', return_value={}), \
             patch.object(probe.artifact_rights, 'assert_allowed'), \
             patch.object(probe.zipfile, 'ZipFile') as archive, \
             patch.object(probe.subprocess, 'run') as javap:
            with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
                probe.inspect(ROOT)
            archive.assert_not_called()
            javap.assert_not_called()


if __name__ == '__main__':
    unittest.main()
