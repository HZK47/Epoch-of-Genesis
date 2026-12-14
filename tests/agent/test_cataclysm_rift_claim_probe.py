import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import cataclysm_rift_claim_probe as probe

RIFT = """
class Rift {
  public void tick();
   259: aload_0
   260: bipush        15
   262: bipush        15
   264: bipush        15
   266: invokevirtual // berserkBlockBreaking:(III)V
  private void berserkBlockBreaking(int, int, int);
    getfield // Level.isClientSide:Z
    42: invokestatic // EventHooks.canEntityGrief:
    45: ifeq          323
    48: iload_1
    49: ineg
    52: iload         7
    55: if_icmpgt     323
    58: iload_3
    59: ineg
    65: if_icmpgt     317
    68: iload_2
    69: ineg
    75: if_icmpgt     311
    99: new // BlockPos
    invokevirtual // BlockState.is:
    invokeinterface // RandomSource.nextInt:
    invokevirtual // Level.removeBlock:
    invokevirtual // Level.setBlock:
    320: goto          52
    323: return
}
"""
EVENT = """
class Event {
  public static void onEntityGrief(foo);
    invokevirtual // Entity.hasData:
    invokevirtual // Entity.getData:
    invokevirtual // Boolean.booleanValue:
    instanceof // ServerLevel
    instanceof // Dimensional_Rift_Entity
    invokevirtual // Dimensional_Rift_Entity.blockPosition:
    invokevirtual // Dimensional_Rift_Entity.getOwner:
    invokestatic // FTBChunksCompat.canModifyBlock:
    invokevirtual // EntityMobGriefingEvent.setCanGrief:
    RuntimeVisibleAnnotations:
      SubscribeEvent
}
"""
WRAPPER = """
class Wrapper {
  public static boolean canModifyBlock(foo);
    0: getstatic // LOADED:Z
    3: ifne          8
    6: iconst_1
    7: ireturn
    11: invokestatic // FTBChunksCompatImpl.canModifyBlock:
    14: ireturn
}
"""
IMPL = """
class Impl {
  public static boolean canModifyBlock(foo);
    invokestatic // FTBChunksAPI.api:
    new // ChunkDimPos
    invokespecial // ChunkDimPos."<init>":
    invokeinterface // ClaimedChunkManager.getChunk:
    instanceof // ServerPlayer
    invokestatic // FTBChunksWorldConfig.noWilderness:
    invokeinterface // ClaimedChunkManager.getBypassProtection:
    getstatic // FTBChunksProperties.BLOCK_EDIT_MODE:
    invokeinterface // ChunkTeamData.canPlayerUse:
    92: iconst_0
    93: ireturn
}
"""


class RiftClaimProbeTests(unittest.TestCase):
    def test_expected_control_flow(self):
        self.assertTrue(all(probe.validate_disassembly(RIFT, EVENT, WRAPPER, IMPL).values()))

    def test_reject_changed_radius(self):
        with self.assertRaises(ValueError):
            probe.validate_disassembly(RIFT.replace("260: bipush        15", "260: bipush        3"), EVENT, WRAPPER, IMPL)

    def test_reject_new_grief_check_in_loop(self):
        altered = RIFT.replace("Level.removeBlock:", "EventHooks.canEntityGrief: Level.removeBlock:")
        with self.assertRaises(ValueError):
            probe.validate_disassembly(altered, EVENT, WRAPPER, IMPL)

    def test_reject_changed_position_or_event_action(self):
        with self.assertRaises(ValueError):
            probe.validate_disassembly(RIFT, EVENT.replace("Dimensional_Rift_Entity.blockPosition:", "otherPosition:"), WRAPPER, IMPL)
        with self.assertRaises(ValueError):
            probe.validate_disassembly(RIFT, EVENT.replace("EntityMobGriefingEvent.setCanGrief:", "otherEvent:"), WRAPPER, IMPL)

    def test_reject_absent_ftb_deny_or_other_claim_key(self):
        with self.assertRaises(ValueError):
            probe.validate_disassembly(RIFT, EVENT, WRAPPER.replace("6: iconst_1", "6: iconst_0"), IMPL)
        with self.assertRaises(ValueError):
            probe.validate_disassembly(RIFT, EVENT, WRAPPER, IMPL.replace("ClaimedChunkManager.getChunk:", "otherChunk:"))

    def test_rights_denial_precedes_candidate_access(self):
        (probe.ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=probe.ROOT / ".tmp") as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            child = root / "checkout"
            child.mkdir()
            previous = (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                        probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe, "ROOT", child), patch.object(probe.shutil, "which", return_value="javap"), \
                     patch.object(probe.artifact_rights, "load_current_policy", return_value={}), \
                     patch.object(probe.artifact_rights, "assert_allowed", side_effect=ValueError("held")), \
                     patch.object(probe.zipfile, "ZipFile") as archive:
                    with self.assertRaisesRegex(ValueError, "held"):
                        probe.inspect(root)
                    archive.assert_not_called()
            finally:
                (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                 probe.artifact_rights.BACKLOG_PATH) = previous

    def test_wrong_sha_rejected_before_archive_or_javap(self):
        (probe.ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=probe.ROOT / ".tmp") as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            child = root / "checkout"
            child.mkdir()
            rid, sha = probe.CANDIDATES[0]
            path = root / ".cache/mod-research/artifacts" / (rid.replace(":", "-") + "--" + sha + ".jar")
            path.parent.mkdir(parents=True)
            path.write_bytes(b"not the pinned candidate")
            previous = (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                        probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe, "ROOT", child), patch.object(probe.shutil, "which", return_value="javap"), \
                     patch.object(probe.artifact_rights, "load_current_policy", return_value={}), \
                     patch.object(probe.artifact_rights, "assert_allowed"), patch.object(probe.subprocess, "run") as run:
                    with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                        probe.inspect(root)
                    run.assert_not_called()
            finally:
                (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                 probe.artifact_rights.BACKLOG_PATH) = previous


if __name__ == "__main__":
    unittest.main()
