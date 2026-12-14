import tempfile, unittest, sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import refined_storage_save_probe as probe

REPO = """
  private static com.mojang.serialization.Codec<java.util.Map<java.util.UUID, com.refinedmods.refinedstorage.common.api.storage.SerializableStorage>> createCodec(java.lang.Runnable);
    Code:
      0: new #1 // class ErrorHandlingMapCodec
      1: getstatic #2 // Field UUIDUtil.STRING_CODEC:
      2: invokespecial #3 // Method ErrorHandlingMapCodec."<init>":
  public net.minecraft.nbt.CompoundTag save(net.minecraft.nbt.CompoundTag, net.minecraft.core.HolderLookup$Provider);
    Code:
      0: getfield #1 // Field codec:
      1: getfield #2 // Field entries:
      2: invokeinterface #3 // InterfaceMethod Codec.encode:
      3: invokeinterface #4 // InterfaceMethod DataResult.getOrThrow:
}
"""
CODEC = """
  private <T> com.mojang.serialization.DataResult<java.util.Map<K, V>> safeDecode(com.mojang.serialization.DynamicOps<T>, com.mojang.serialization.MapLike<T>);
    Code:
      0: invokeinterface #1 // InterfaceMethod MapLike.entries:
      1: invokeinterface #2 // InterfaceMethod Stream.forEach:
      2: invokestatic #3 // Method ImmutableMap.copyOf:
      3: invokestatic #4 // InterfaceMethod DataResult.success:
  public <T> com.mojang.serialization.DataResult<T> encode(java.util.Map<K, V>, com.mojang.serialization.DynamicOps<T>, T);
    Code:
      0: invokeinterface #1 // InterfaceMethod DynamicOps.mapBuilder:
      1: invokevirtual #2 // Method encode:
      2: invokeinterface #3 // InterfaceMethod RecordBuilder.build:
}
"""
DISK = """
  public void loadAdditional(net.minecraft.nbt.CompoundTag, net.minecraft.core.HolderLookup$Provider);
    Code:
      0: ldc #1 // String inv
      1: invokevirtual #2 // Method CompoundTag.getCompound:
      2: getfield #3 // Field diskInventory:
      3: invokestatic #4 // Method ContainerUtil.read:
  public void saveAdditional(net.minecraft.nbt.CompoundTag, net.minecraft.core.HolderLookup$Provider);
    Code:
      0: ldc #1 // String inv
      1: getfield #2 // Field diskInventory:
      2: invokestatic #3 // Method ContainerUtil.write:
      3: invokevirtual #4 // Method CompoundTag.put:
  public net.minecraft.core.NonNullList<net.minecraft.world.item.ItemStack> getDrops();
    Code:
      0: invokevirtual #1 // Method DiskInventory.getContainerSize:
      1: invokevirtual #2 // Method DiskInventory.getItem:
      2: invokevirtual #3 // Method NonNullList.add:
}
"""

class ProbeTests(unittest.TestCase):
    def test_expected_path(self): self.assertTrue(all(probe.validate(REPO, CODEC, DISK).values()))
    def test_missing_encoding_failure_propagation_is_rejected(self):
        with self.assertRaises(ValueError): probe.validate(REPO.replace("DataResult.getOrThrow:", "DataResult.result:"), CODEC, DISK)
    def test_direct_drop_clear_is_rejected(self):
        with self.assertRaises(ValueError): probe.validate(REPO, CODEC, DISK.replace("NonNullList.add:", "NonNullList.add: clearContent:"))
    def test_rights_hold_precedes_candidate_access(self):
        (probe.ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=probe.ROOT / ".tmp") as temp:
            root=Path(temp); (root / ".git").mkdir(); child=root / "checkout"; child.mkdir()
            old=(probe.artifact_rights.POLICY_PATH,probe.artifact_rights.CATALOG_PATH,probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe,"ROOT",child), patch.object(probe.artifact_rights,"load_current_policy",return_value={}), patch.object(probe.artifact_rights,"assert_allowed",side_effect=ValueError("held")), patch.object(probe.zipfile,"ZipFile") as z:
                    with self.assertRaisesRegex(ValueError,"held"): probe.inspect(root)
                    z.assert_not_called()
            finally: probe.artifact_rights.POLICY_PATH,probe.artifact_rights.CATALOG_PATH,probe.artifact_rights.BACKLOG_PATH=old
    def test_wrong_hash_precedes_disassembly(self):
        (probe.ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=probe.ROOT / ".tmp") as temp:
            root=Path(temp); (root / ".git").mkdir(); child=root / "checkout"; child.mkdir()
            p=root / ".cache/mod-research/artifacts" / ("manifest-000971--"+probe.SHA+".jar"); p.parent.mkdir(parents=True); p.write_bytes(b"not candidate")
            old=(probe.artifact_rights.POLICY_PATH,probe.artifact_rights.CATALOG_PATH,probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe,"ROOT",child), patch.object(probe.artifact_rights,"load_current_policy",return_value={}), patch.object(probe.artifact_rights,"assert_allowed"), patch.object(probe.subprocess,"run") as run:
                    with self.assertRaisesRegex(ValueError,"SHA-256 mismatch"): probe.inspect(root)
                    run.assert_not_called()
            finally: probe.artifact_rights.POLICY_PATH,probe.artifact_rights.CATALOG_PATH,probe.artifact_rights.BACKLOG_PATH=old

if __name__ == "__main__": unittest.main()