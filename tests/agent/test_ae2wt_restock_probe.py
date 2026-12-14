import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("ae2wt_restock_probe", Path(__file__).resolve().parents[2] / "tools/agent/ae2wt_restock_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

VALID = """  public static void restock(net.minecraft.world.item.ItemStack, net.minecraft.world.item.ItemStack);
    Code:
       115: aload_2
       116: invokevirtual #19 // Method net/minecraft/world/item/ItemStack.isEmpty:()Z
       119: ifne 131
       122: aload_1
       123: aload_2
       124: invokestatic #77 // Method net/minecraft/world/item/ItemStack.isSameItemSameComponents:()Z
       127: ifne 131
       130: return
       131: nop
       169: invokeinterface #104 // InterfaceMethod appeng/api/storage/MEStorage.extract
       213: invokeinterface #110 // InterfaceMethod appeng/api/storage/MEStorage.insert
  public static void next();
    Code:
       0: return
}
"""

class RestockGuardTests(unittest.TestCase):
    def test_guard_and_storage_order(self):
        self.assertTrue(probe.parse_restock(VALID)["guard_precedes_observed_extract_and_insert"])

    def test_wrong_branch_is_rejected(self):
        with self.assertRaises(ValueError):
            probe.parse_restock(VALID.replace("127: ifne 131", "127: ifeq 131"))

    def test_storage_before_guard_is_rejected(self):
        with self.assertRaises(ValueError):
            probe.parse_restock(VALID.replace("115: aload_2", "100: invokeinterface #1 // MEStorage.extract\n       115: aload_2"))

    def test_other_method_does_not_satisfy_guard(self):
        with self.assertRaises(ValueError):
            probe.parse_restock(VALID.replace("isSameItemSameComponents", "sameItem"))

if __name__ == "__main__":
    unittest.main()
