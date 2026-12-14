import sys, tempfile, unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import create_smart_chute_probe as probe

BYTECODE = """
class SmartChuteBlockEntity {
  public void clearContent();
    Code:
       0: aload_0
       1: invokespecial #137 // Method com/simibubi/create/content/logistics/chute/ChuteBlockEntity.clearContent:()V
       4: aload_0
       5: getfield #47 // Field filtering:LFilteringBehaviour;
       8: getstatic #140 // Field net/minecraft/world/item/ItemStack.EMPTY:LItemStack;
      11: invokevirtual #146 // Method com/simibubi/create/foundation/blockEntity/behaviour/filtering/FilteringBehaviour.setFilter:(LItemStack;)Z
      14: pop
      15: return
}
"""

class SmartChuteTests(unittest.TestCase):
    def test_detects_exact_sequence(self):
        self.assertTrue(probe.verify(BYTECODE)["calls_parent_clear_before_emptying_filter"])

    def test_missing_parent_clear_rejected(self):
        with self.assertRaises(ValueError):
            probe.verify(BYTECODE.replace("ChuteBlockEntity.clearContent:()V", "Other.clearContent:()V"))

    def test_added_instruction_rejected(self):
        with self.assertRaises(ValueError):
            probe.verify(BYTECODE.replace("       4: aload_0", "       3: nop\n       4: aload_0"))

    def test_held_candidate_rejected_before_open(self):
        (probe.ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=probe.ROOT / ".tmp") as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            child = root / "checkout"
            child.mkdir()
            old = (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH, probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe, "ROOT", child), patch.object(probe.artifact_rights, "load_current_policy", return_value={}), \
                     patch.object(probe.artifact_rights, "assert_allowed", side_effect=ValueError("held")), \
                     patch.object(probe.zipfile, "ZipFile") as archive:
                    with self.assertRaisesRegex(ValueError, "held"):
                        probe.inspect(root)
                    archive.assert_not_called()
            finally:
                (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH, probe.artifact_rights.BACKLOG_PATH) = old

    def test_tampered_candidate_rejected_before_disassembly(self):
        (probe.ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=probe.ROOT / ".tmp") as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            child = root / "checkout"
            child.mkdir()
            jar = root / ".cache/mod-research/artifacts" / ("manifest-000148--" + probe.SHA + ".jar")
            jar.parent.mkdir(parents=True)
            jar.write_bytes(b"not the candidate")
            old = (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH, probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe, "ROOT", child), patch.object(probe.artifact_rights, "load_current_policy", return_value={}), \
                     patch.object(probe.artifact_rights, "assert_allowed"), patch.object(probe.subprocess, "run") as run:
                    with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                        probe.inspect(root)
                    run.assert_not_called()
            finally:
                (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH, probe.artifact_rights.BACKLOG_PATH) = old

if __name__ == "__main__":
    unittest.main()
