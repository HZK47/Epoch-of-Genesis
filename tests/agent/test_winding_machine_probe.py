import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("winding_machine_probe", Path(__file__).resolve().parents[2] / "tools/agent/winding_machine_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

class WindingProbeTests(unittest.TestCase):
    def test_missing_method_fails_closed(self):
        with self.assertRaises(ValueError):
            probe.method("no methods", "write")

    def test_removal_requires_both_delegates(self):
        block = "  public void onRemove(java.lang.Object);\n HorizontalKineticBlock.onRemove\n}"
        entity = ("  protected void write(java.lang.Object);\n String Inventory\n SmartInventory.serializeNBT\n String Spool\n ItemStack.saveOptional\n"
                  "  protected void read(java.lang.Object);\n String Inventory\n SmartInventory.deserializeNBT\n String Spool\n ItemStack.parse\n}")
        found = probe.anchors(block, entity)
        self.assertFalse(found["removal_calls_kinetic_parent_and_ibe"])
        self.assertTrue(found["write_serializes_inventory_and_spool"])
        self.assertTrue(found["read_deserializes_inventory_and_spool"])

if __name__ == "__main__":
    unittest.main()
