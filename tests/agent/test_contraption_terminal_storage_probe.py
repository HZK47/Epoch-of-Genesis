import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import contraption_terminal_storage_probe as probe

def fixture():
    addon='addon:com.tom.createterminal.';storage='storage:com.tom.storagemod.'
    return {
      addon+'menu.ITerminal$ITerminalImpl': 'com/tom/storagemod/util/WorldStates.getTracker:(Lnet/neoforged/neoforge/items/IItemHandler;)Lcom/tom/storagemod/inventory/IInventoryAccess$IInventoryChangeTracker;\ncom/tom/storagemod/inventory/IInventoryAccess$IInventoryChangeTracker.streamWrappedStacks:(Z)Ljava/util/stream/Stream;',
      storage+'util.WorldStates': 'public static Tracker getTracker(Handler);\n descriptor: (Lnet/neoforged/neoforge/items/IItemHandler;)Lcom/tom/storagemod/inventory/IInventoryAccess$IInventoryChangeTracker;',
      storage+'inventory.IInventoryAccess$IInventoryChangeTracker': 'public abstract java.util.stream.Stream streamWrappedStacks(boolean);\n descriptor: (Z)Ljava/util/stream/Stream;',
      addon+'mixin.StorageTerminalBlockEntityAccessor': 'value=[class Lcom/tom/storagemod/block/entity/StorageTerminalBlockEntity;] remap=false\npublic abstract void setSlotCount(int);\n descriptor: (I)V\n org.spongepowered.asm.mixin.gen.Accessor\npublic abstract void setFreeCount(int);\n descriptor: (I)V\n org.spongepowered.asm.mixin.gen.Accessor',
      addon+'mixin.CraftingTerminalBlockEntityAccessor': 'value=[class Lcom/tom/storagemod/block/entity/CraftingTerminalBlockEntity;] remap=false\npublic abstract void setCraftingCooldown(int);\n descriptor: (I)V\n org.spongepowered.asm.mixin.gen.Accessor',
      storage+'block.entity.StorageTerminalBlockEntity': 'private int slotCount;\n descriptor: I\nprivate int freeCount;\n descriptor: I',
      storage+'block.entity.CraftingTerminalBlockEntity': 'private int craftingCooldown;\n descriptor: I',
    }

class Guards(unittest.TestCase):
    def test_valid_selected_anchors(self):
        self.assertTrue(all(probe.check_anchors(fixture()).values()))
    def test_mismatched_invocation_rejected(self):
        f=fixture();k='addon:com.tom.createterminal.menu.ITerminal$ITerminalImpl';f[k]=f[k].replace('streamWrappedStacks:(Z)','streamWrappedStacks:(I)')
        with self.assertRaisesRegex(ValueError,'stream invocation'):probe.check_anchors(f)
    def test_mismatched_storage_descriptor_rejected(self):
        f=fixture();k='storage:com.tom.storagemod.inventory.IInventoryAccess$IInventoryChangeTracker';f[k]=f[k].replace('descriptor: (Z)','descriptor: (I)')
        with self.assertRaisesRegex(ValueError,'stream declaration'):probe.check_anchors(f)
    def test_mixin_wrong_target_rejected(self):
        f=fixture();k='addon:com.tom.createterminal.mixin.CraftingTerminalBlockEntityAccessor';f[k]=f[k].replace('value=[class Lcom/tom/storagemod/block/entity/Crafting','value=[class Lcom/tom/storagemod/block/entity/Storage')
        with self.assertRaisesRegex(ValueError,'target annotation'):probe.check_anchors(f)
    def test_mixin_wrong_field_rejected(self):
        f=fixture();k='storage:com.tom.storagemod.block.entity.StorageTerminalBlockEntity';f[k]=f[k].replace('private int freeCount;','private int absentCount;')
        with self.assertRaisesRegex(ValueError,'Target field missing'):probe.check_anchors(f)
    def test_mixin_annotation_does_not_borrow_next_method(self):
        f=fixture();k='addon:com.tom.createterminal.mixin.StorageTerminalBlockEntityAccessor'
        f[k]=f[k].replace('descriptor: (I)V\n org.spongepowered.asm.mixin.gen.Accessor\npublic abstract void setFreeCount','descriptor: (I)V\npublic abstract void setFreeCount',1)
        with self.assertRaisesRegex(ValueError,'Accessor declaration missing'):probe.check_anchors(f)
    def test_rights_hold_precedes_file_access(self):
        with patch.object(probe.artifact_rights,'assert_allowed',side_effect=probe.artifact_rights.RightsHoldError('held')),patch.object(Path,'stat') as st:
            with self.assertRaises(probe.artifact_rights.RightsHoldError):probe.read_archive(ROOT,'manifest:000953','a'*64,[],{})
            st.assert_not_called()
    def test_wrong_hash_precedes_zip_open(self):
        (ROOT/'.tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT/'.tmp') as d:
            root=Path(d); path=root/'.cache/mod-research/artifacts';path.mkdir(parents=True);(path/('manifest-000953--'+'0'*64+'.jar')).write_bytes(b'fake')
            with patch.object(probe.artifact_rights,'assert_allowed'),patch.object(probe.zipfile,'ZipFile') as archive:
                with self.assertRaisesRegex(ValueError,'SHA-256 mismatch'):probe.read_archive(root,'manifest:000953','0'*64,[],{})
                archive.assert_not_called()

if __name__=='__main__':unittest.main()
