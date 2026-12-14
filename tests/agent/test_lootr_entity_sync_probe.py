"""Test Lootr bytecode evidence and artifact-access guards."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("lootr_entity_sync_probe", ROOT / "tools/agent/lootr_entity_sync_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

INSTANCE = """  public void setClientRefreshing(boolean);
    entityInstance: Entity.getEntityData: Field refreshing: SynchedEntityData.set:
  public void setClientDecaying(boolean);
    entityInstance: Entity.getEntityData: Field decaying: SynchedEntityData.set:
  public void loadAdditional(net.minecraft.nbt.CompoundTag);
    String LootrClientDecaying CompoundTag.contains: Field decaying: String LootrClientDecaying CompoundTag.getBoolean: SynchedEntityData.set:
    String LootrClientRefreshing CompoundTag.contains: Field refreshing: String LootrClientRefreshing CompoundTag.getBoolean: SynchedEntityData.set:
  public void saveAdditional(net.minecraft.nbt.CompoundTag);
    String LootrClientRefreshing Field refreshing: SynchedEntityData.get: CompoundTag.putBoolean:
    String LootrClientDecaying Field decaying: SynchedEntityData.get: CompoundTag.putBoolean:
}
"""
MINECART = """  protected void defineSynchedData(java.lang.Object);
    Field REFRESHING: SynchedEntityData$Builder.define:
    Field DECAYING: SynchedEntityData$Builder.define:
  public void setClientRefreshing(boolean);
    SimpleLootrEntityInstance.setClientRefreshing: setChanged:()V
  public void setClientDecaying(boolean);
    SimpleLootrEntityInstance.setClientDecaying: setChanged:()V
}
"""


class LootrEntityProbeTests(unittest.TestCase):
    def test_matching_methods_are_recognized(self):
        self.assertTrue(all(probe.verify_disassembly(INSTANCE, MINECART).values()))

    def test_missing_or_renamed_accessors_are_rejected(self):
        for instance, cart in ((INSTANCE.replace("LootrClientDecaying", "Different", 1), MINECART), (INSTANCE.replace("CompoundTag.putBoolean:", "Other:", 1), MINECART), (INSTANCE.replace("Field refreshing: String LootrClientRefreshing", "Field decaying: String LootrClientRefreshing"), MINECART), (INSTANCE, MINECART.replace("Field REFRESHING:", "Field OTHER:")), (INSTANCE, MINECART.replace("setChanged:()V", "other:()V", 1))):
            with self.subTest(instance=instance[-80:], cart=cart[-80:]):
                with self.assertRaises(ValueError):
                    probe.verify_disassembly(instance, cart)

    def test_rights_hold_rejects_before_file_open(self):
        policy = {"record_ids": frozenset({probe.RECORD}), "sha256": frozenset()}
        with patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.subprocess, "run", side_effect=AssertionError("disassembler ran")):
            with self.assertRaises(probe.artifact_rights.RightsHoldError):
                probe.inspect(ROOT / ".tmp/nonexistent-lootr.jar", javap="javap")

    def test_wrong_hash_rejects_before_disassembly(self):
        policy = {"record_ids": frozenset(), "sha256": frozenset()}
        (ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".tmp") as d:
            jar = Path(d) / "fixture.jar"
            jar.write_bytes(b"not the exact candidate")
            with patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.subprocess, "run", side_effect=AssertionError("disassembler ran")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    probe.inspect(jar, "0" * 64, javap="javap")


if __name__ == "__main__":
    unittest.main()
