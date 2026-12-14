"""Test static probe guards and the concrete stale-index list behavior."""
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("kubejs_pack_order_probe", ROOT / "tools/agent/kubejs_pack_order_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

MANAGER = """  public static java.util.List createPackResources(java.util.List);
    Code:
      KubeFileResourcePack.findBeforeModsIndex:
      istore_3
      KubeFileResourcePack.findAfterModsIndex:
      istore        4
      iload_3
      GeneratedDataStage.BEFORE_MODS:
      ArrayList.add:(ILjava/lang/Object;)V
      iload         4
      internalDataPack:
      ArrayList.add:(ILjava/lang/Object;)V
      iload         4
      iconst_1
      registriesDataPack:
      ArrayList.add:(ILjava/lang/Object;)V
      iload         4
      iconst_2
      GeneratedDataStage.AFTER_MODS:
      ArrayList.add:(ILjava/lang/Object;)V
      iload         4
      iconst_3
      ArrayList.addAll:(ILjava/util/Collection;)Z
}
"""
RESOURCES = """  public static int findBeforeModsIndex(java.util.List);
    Code:
      instanceof VanillaPackResources
      iconst_1
      iadd
      ireturn
  public static int findAfterModsIndex(java.util.List);
    Code:
      List.size:()I
      iconst_1
      isub
      instanceof FilePackResources
      iconst_1
      iadd
      ireturn
      List.size:()I
      ireturn
}
"""


class PackOrderProbeTests(unittest.TestCase):
    def test_stale_original_end_index_puts_file_pack_before_last_mod(self):
        result = probe.synthetic_order(["VANILLA", "MOD_A", "MOD_B"], 1, 3)
        self.assertLess(result.index("FILES"), result.index("MOD_B"))
        self.assertLess(result.index("MOD_A"), result.index("FILES"))
        self.assertEqual(result[-1], "LAST")

    def test_invalid_original_index_is_rejected(self):
        with self.assertRaises(ValueError):
            probe.synthetic_order(["VANILLA"], 1, 2)

    def test_missing_or_changed_bytecode_sequence_is_rejected(self):
        self.assertTrue(all(probe.verify_disassembly(MANAGER, RESOURCES).values()))
        for manager, resources in ((MANAGER.replace("findAfterModsIndex:", "changed:"), RESOURCES), (MANAGER.replace("iconst_3", "iconst_4"), RESOURCES), (MANAGER.replace("      iload         4", "      88: iinc 4, 1\n      iload         4", 1), RESOURCES), (MANAGER, RESOURCES.replace("FilePackResources", "PathPackResources"))):
            with self.subTest(manager=manager[-70:], resources=resources[-70:]):
                with self.assertRaises(ValueError):
                    probe.verify_disassembly(manager, resources)

    def test_rights_hold_blocks_before_open_or_disassembly(self):
        policy = {"record_ids": frozenset({probe.RECORD}), "sha256": frozenset()}
        with patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.subprocess, "run", side_effect=AssertionError("disassembler ran")):
            with self.assertRaises(probe.artifact_rights.RightsHoldError):
                probe.inspect(ROOT / ".tmp/does-not-exist.jar", javap="javap")

    def test_wrong_hash_blocks_disassembly(self):
        policy = {"record_ids": frozenset(), "sha256": frozenset()}
        (ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".tmp") as d:
            path = Path(d) / "fixture.jar"
            path.write_bytes(b"not the selected candidate")
            with patch.object(probe.artifact_rights, "load_current_policy", return_value=policy), patch.object(probe.subprocess, "run", side_effect=AssertionError("disassembler ran")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    probe.inspect(path, "0" * 64, javap="javap")


if __name__ == "__main__":
    unittest.main()
