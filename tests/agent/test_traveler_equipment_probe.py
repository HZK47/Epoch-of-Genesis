"""Safety and behavior checks for the exact Traveler static probe."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("traveler_probe", ROOT / "tools/agent/traveler_equipment_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

MAIN = """  public static boolean enableIntegration();
    serverSpec: ModConfigSpec.isLoaded: enableCurios: enableAccessories: ireturn
  public static boolean enableCurios();
    curiosLoaded ifeq backSlotIntegration BooleanValue.get: booleanValue: ifeq iconst_1 ireturn
  public static boolean enableAccessories();
    accessoriesLoaded ifeq backSlotIntegration BooleanValue.get: booleanValue: ifeq iconst_1 ireturn
}
"""
ATTACHMENT = """  public static net.minecraft.world.item.ItemStack getWearingBackpack(net.minecraft.world.entity.player.Player);
    enableIntegration: enableCurios: CuriosApi.getCuriosInventory: findFirstCurio: SlotResult.stack: areturn
    enableAccessories: AccessoriesCapability.getOptionally: getFirstEquipped: SlotEntryReference.stack: areturn
    ItemStack.EMPTY: areturn getAttachment: ITravelersBackpack.getBackpack: areturn
}
"""


class TravelerProbeTests(unittest.TestCase):
    def test_expected_curios_then_accessories_lookup_is_recognized(self):
        self.assertTrue(all(probe.flags(MAIN, ATTACHMENT).values()))

    def test_missing_gate_or_fallback_is_rejected(self):
        examples = ((MAIN.replace("curiosLoaded", "missing"), ATTACHMENT), (MAIN.replace("backSlotIntegration", "differentConfig", 1), ATTACHMENT), (MAIN, ATTACHMENT.replace("getFirstEquipped:", "different:")), (MAIN, ATTACHMENT.replace("SlotResult.stack: areturn", "SlotResult.stack:")))
        for main, attachment in examples:
            with self.subTest(main=main, attachment=attachment), self.assertRaises(ValueError):
                probe.flags(main, attachment)

    def test_missing_or_ambiguous_method_is_rejected(self):
        with self.assertRaises(ValueError):
            probe.method("", "enableCurios")
        with self.assertRaises(ValueError):
            probe.method(MAIN + MAIN, "enableCurios")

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
            (artifacts / ("manifest-000982--" + fake_sha + ".jar")).write_bytes(b"wrong bytes")
            with patch.object(probe, "ROOT", fixture), patch.object(probe, "SHA", fake_sha), patch.object(probe.artifact_rights, "POLICY_PATH", probe.artifact_rights.POLICY_PATH), patch.object(probe.artifact_rights, "CATALOG_PATH", probe.artifact_rights.CATALOG_PATH), patch.object(probe.artifact_rights, "BACKLOG_PATH", probe.artifact_rights.BACKLOG_PATH), patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.subprocess, "run", side_effect=AssertionError("javap ran")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    probe.inspect(fixture)


if __name__ == "__main__":
    unittest.main()
