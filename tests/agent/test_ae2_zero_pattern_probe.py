import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import ae2_zero_pattern_probe as probe


NODE = """
class Node {
  void request(foo);
    Code:
     167: aload         7
     169: aload_0
     170: getfield      #51 // Field what:LKey;
     173: invokevirtual #215 // Method appeng/crafting/CraftingTreeProcess.getOutputCount:(LKey;)J
     176: lstore        8
     178: aload         7
     180: getfield      #219 // Field appeng/crafting/CraftingTreeProcess.possible:Z
     183: ifeq          394
     186: lload         5
     188: lconst_0
     189: lcmp
     190: ifle          394
     193: aload         7
     195: invokevirtual #222 // Method appeng/crafting/CraftingTreeProcess.limitsQuantity:()Z
     198: ifeq          207
     201: lconst_1
     202: lstore        10
     204: goto          219
     207: lload         5
     209: lload         8
     211: ladd
     212: lconst_1
     213: lsub
     214: lload         8
     216: ldiv
     217: lstore        10
}
"""
PROCESS = """
class Process {
  long getOutputCount(foo);
    Code:
       0: lconst_0
       1: lstore_2
      25: ifeq          60
      43: invokevirtual #101 // Method appeng/api/stacks/AEKey.matches:(Lfoo;)Z
      46: ifeq          57
      49: lload_2
      52: invokevirtual #55 // Method appeng/api/stacks/GenericStack.amount:()J
      55: ladd
      56: lstore_2
      60: lload_2
      61: lreturn
}
"""


class TestAE2ZeroPatternProbe(unittest.TestCase):
    def test_expected_evidence(self):
        self.assertTrue(all(probe.verify(NODE, PROCESS).values()))

    def test_reject_guard_on_divisor(self):
        node = NODE.replace("     178: aload         7", "     177: lcmp\n     178: aload         7")
        with self.assertRaises(ValueError):
            probe.verify(node, PROCESS)

    def test_reject_division_using_other_local(self):
        node = NODE.replace("     214: lload         8", "     214: lload         5")
        with self.assertRaises(ValueError):
            probe.verify(node, PROCESS)

    def test_reject_changed_output_count_zero_initialization(self):
        with self.assertRaises(ValueError):
            probe.verify(NODE, PROCESS.replace("0: lconst_0", "0: lconst_1"))

    def test_rights_hold_checked_before_candidate_open(self):
        (probe.ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=probe.ROOT / ".tmp") as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            child = root / "checkout"
            child.mkdir()
            original = (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                        probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe, "ROOT", child), patch.object(probe.artifact_rights, "load_current_policy", return_value={}), \
                     patch.object(probe.artifact_rights, "assert_allowed", side_effect=ValueError("held")), \
                     patch.object(probe.zipfile, "ZipFile") as archive:
                    with self.assertRaisesRegex(ValueError, "held"):
                        probe.inspect(root)
                    archive.assert_not_called()
            finally:
                (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                 probe.artifact_rights.BACKLOG_PATH) = original


    def test_wrong_artifact_hash_is_rejected_before_disassembly(self):
        (probe.ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=probe.ROOT / ".tmp") as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            child = root / "checkout"
            child.mkdir()
            artifact = root / probe.PATH
            artifact.parent.mkdir(parents=True)
            artifact.write_bytes(b"not the pinned candidate")
            original = (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                        probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe, "ROOT", child), patch.object(probe.artifact_rights, "load_current_policy", return_value={}), \
                     patch.object(probe.artifact_rights, "assert_allowed"), patch.object(probe.subprocess, "run") as run:
                    with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                        probe.inspect(root)
                    run.assert_not_called()
            finally:
                (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                 probe.artifact_rights.BACKLOG_PATH) = original


if __name__ == "__main__":
    unittest.main()
