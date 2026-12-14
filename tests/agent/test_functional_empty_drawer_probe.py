import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import functional_empty_drawer_probe as probe

class ProbeTests(unittest.TestCase):
    def setUp(self):
        self.inventory = """  public net.minecraft.world.item.ItemStack insertItem(int, net.minecraft.world.item.ItemStack, boolean);
    Code:
      2: invokevirtual #1 // Method getSlotLimit:(ILnet/minecraft/world/item/ItemStack;)I
      3: invokevirtual #1 // Method getSlotLimit:(ILnet/minecraft/world/item/ItemStack;)I

  public int getSlotLimit(int, net.minecraft.world.item.ItemStack);
    Code:
      4: invokevirtual #2 // Method net/minecraft/world/item/ItemStack.getMaxStackSize:()I
      5: ldc2_w #3 // double 64.0d
      6: invokestatic #4 // Method java/lang/Math.floor:(D)D

"""
        self.tile = """  public void invalidateCapabilities();
    Code:
      1: invokespecial #1 // Method com/hrznstudio/titanium/block/tile/ActiveTile.invalidateCapabilities:()V
      2: invokevirtual #2 // Method net/minecraft/world/level/Level.isClientSide:()Z
      3: invokevirtual #3 // Method com/buuz135/functionalstorage/block/tile/StorageControllerTile.getConnectedDrawers:()Lfoo;
      4: invokevirtual #4 // Method com/buuz135/functionalstorage/util/ConnectedDrawers.rebuild:()V

"""
    def test_expected_anchors(self):
        self.assertTrue(probe.verify({"inventory": self.inventory, "tile": self.tile})["insert_calls_stack_aware_slot_limit_twice"])
    def test_missing_insertion_limit_fails(self):
        text = self.inventory.replace("getSlotLimit:(ILnet/minecraft/world/item/ItemStack;)I", "getSlotLimit:(I)I")
        with self.assertRaises(ValueError):
            probe.verify({"inventory": text, "tile": self.tile})
    def test_missing_rebuild_fails(self):
        with self.assertRaises(ValueError):
            probe.verify({"inventory": self.inventory, "tile": self.tile.replace("ConnectedDrawers.rebuild:", "ConnectedDrawers.other:")})

if __name__ == "__main__":
    unittest.main()
