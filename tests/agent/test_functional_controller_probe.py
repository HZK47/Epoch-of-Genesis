"""Safety and behavior checks for the exact Functional Storage static probe."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("functional_probe", ROOT / "tools/agent/functional_controller_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

MAIN = """  private com.buuz135.functionalstorage.inventory.HandlerSlotSelector selectorForSlot(int);
    iflt arraylength if_icmpge aaload aconst_null areturn
  public net.minecraft.world.item.ItemStack insertItem(int, net.minecraft.world.item.ItemStack, boolean);
    selectorForSlot: astore HandlerSlotSelector.handler: java/util/List.contains: ifne invalidateSlots: ItemStack.EMPTY: areturn aconst_null if_acmpeq HandlerSlotSelector.insertItem:
  public net.minecraft.world.item.ItemStack extractItem(int, int, boolean);
    selectorForSlot: aconst_null if_acmpne ItemStack.EMPTY: areturn HandlerSlotSelector.handler:
}
"""


class FunctionalControllerProbeTests(unittest.TestCase):
    def test_expected_bytecode_is_recognized(self):
        self.assertTrue(all(probe.flags(MAIN).values()))

    def test_changed_branches_are_rejected(self):
        for changed in (MAIN.replace("astore HandlerSlotSelector.handler:", "astore ifnull HandlerSlotSelector.handler:"), MAIN.replace("invalidateSlots: ItemStack.EMPTY:", "invalidateSlots: originalStack:"), MAIN.replace("if_acmpne ItemStack.EMPTY:", "if_acmpne originalStack:"), MAIN.replace("if_icmpge", "if_icmplt")):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                probe.flags(changed)

    def test_missing_or_ambiguous_method_is_rejected(self):
        with self.assertRaises(ValueError):
            probe.method("", "insertItem")
        with self.assertRaises(ValueError):
            probe.method(MAIN + MAIN, "insertItem")

    def test_rights_hold_blocks_before_artifact_open_or_javap(self):
        policy = {"record_ids": frozenset({probe.RECORD}), "sha256": frozenset()}
        (ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".tmp") as directory:
            fixture = Path(directory)
            (fixture / ".git").mkdir()
            with patch.object(probe, "ROOT", fixture), patch.object(probe.artifact_rights, "POLICY_PATH", probe.artifact_rights.POLICY_PATH), patch.object(probe.artifact_rights, "CATALOG_PATH", probe.artifact_rights.CATALOG_PATH), patch.object(probe.artifact_rights, "BACKLOG_PATH", probe.artifact_rights.BACKLOG_PATH), patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.subprocess, "run", side_effect=AssertionError("javap ran")):
                with self.assertRaises(probe.artifact_rights.RightsHoldError):
                    probe.inspect(fixture)

    def test_wrong_hash_blocks_before_javap(self):
        policy = {"record_ids": frozenset(), "sha256": frozenset()}
        (ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".tmp") as directory:
            fixture = Path(directory)
            (fixture / ".git").mkdir()
            artifacts = fixture / ".cache/mod-research/artifacts"
            artifacts.mkdir(parents=True)
            fake_sha = "f" * 64
            (artifacts / ("manifest-000136--" + fake_sha + ".jar")).write_bytes(b"wrong bytes")
            with patch.object(probe, "ROOT", fixture), patch.object(probe, "SHA", fake_sha), patch.object(probe.artifact_rights, "POLICY_PATH", probe.artifact_rights.POLICY_PATH), patch.object(probe.artifact_rights, "CATALOG_PATH", probe.artifact_rights.CATALOG_PATH), patch.object(probe.artifact_rights, "BACKLOG_PATH", probe.artifact_rights.BACKLOG_PATH), patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.subprocess, "run", side_effect=AssertionError("javap ran")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    probe.inspect(fixture)


if __name__ == "__main__":
    unittest.main()
