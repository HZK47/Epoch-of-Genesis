import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import mega_cutoff_probe as probe

TEXT = """  gripe._90.megacells.item.cell.BulkCellInventory(net.minecraft.world.item.ItemStack, appeng.api.storage.cells.ISaveProvider);
    Code:
      1: ifnonnull 12
      2: getstatic #1 // Field BULK_CELL_COMPRESSION_CUTOFF
      3: invokevirtual #2 // Method ItemStack.remove:
      4: getstatic #1 // Field BULK_CELL_COMPRESSION_CUTOFF
      5: invokevirtual #3 // Method ItemStack.getOrDefault:
  public void persist();
    Code:
      1: getstatic #1 // Field BULK_CELL_ITEM
      2: getstatic #2 // Field BULK_CELL_UNIT_COUNT
      3: getstatic #3 // Field BULK_CELL_UNIT_FACTOR
      4: invokevirtual #4 // Method ItemStack.remove:
      5: invokevirtual #5 // Method ItemStack.set:
  public void switchCompressionCutoff(boolean);
    Code:
      1: getstatic #1 // Field BULK_CELL_COMPRESSION_CUTOFF
      2: invokevirtual #2 // Method ItemStack.set:
  public void other();
    Code:
      1: return
"""

class CutoffProbeTests(unittest.TestCase):
    def test_expected_anchor_combination(self):
        self.assertTrue(probe.verify(TEXT)["cycle_writes_cutoff_component"])
    def test_cutoff_access_in_persist_rejected(self):
        changed = TEXT.replace("Field BULK_CELL_UNIT_FACTOR", "Field BULK_CELL_COMPRESSION_CUTOFF")
        with self.assertRaises(ValueError):
            probe.verify(changed)
    def test_missing_conditional_removal_rejected(self):
        with self.assertRaises(ValueError):
            probe.verify(TEXT.replace("ifnonnull", "nop"))
    def test_missing_or_duplicate_method_rejected(self):
        with self.assertRaises(ValueError):
            probe.verify(TEXT.replace("switchCompressionCutoff(boolean)", "otherMethod(boolean)"))
        with self.assertRaises(ValueError):
            probe.method(TEXT + TEXT, "persist()")

if __name__ == "__main__":
    unittest.main()
