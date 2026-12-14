import importlib.util
import sys
import unittest
from pathlib import Path

AGENT = Path(__file__).resolve().parents[2] / "tools" / "agent"
sys.path.insert(0, str(AGENT))
spec = importlib.util.spec_from_file_location("movement_probe", AGENT / "functional_movement_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class MovementProbeTests(unittest.TestCase):
    def test_create_checks_tag_in_fallback_and_returns_false(self):
        source = """  private static boolean isMovementAllowedFallback(State, Level);
    Code:
       29: getstatic #140 // Field Tags$Blocks.RELOCATION_NOT_SUPPORTED:TagKey;
       32: invokevirtual #146 // Method BlockState.is:(TagKey;)Z
       35: ifeq 40
       38: iconst_0
       39: ireturn
  private static void other();
"""
        self.assertTrue(probe.inspect_create(source))
        with self.assertRaises(ValueError):
            probe.inspect_create(source.replace("iconst_0", "iconst_1"))

    def test_create_does_not_accept_anchor_in_other_method(self):
        source = """  private static boolean isMovementAllowedFallback(State, Level);
    Code:
       0: iconst_1
  private static boolean unrelated();
    Code:
       29: getstatic #140 // Field Tags$Blocks.RELOCATION_NOT_SUPPORTED:TagKey;
       32: invokevirtual #146 // Method BlockState.is:(TagKey;)Z
       35: ifeq 40
       38: iconst_0
       39: ireturn
"""
        with self.assertRaises(ValueError):
            probe.inspect_create(source)

    def test_carry_requires_default_array_before_field_write(self):
        good = """  public tschipp.carryon.common.config.CarryConfig$Common$Blacklist();
    Code:
       44: ldc #21 // String #c:relocation_not_supported
       46: aastore
       48: putfield #22 // Field forbiddenTiles:[Ljava/lang/String;
  public void unrelated();
"""
        self.assertTrue(probe.inspect_carry(good))
        with self.assertRaises(ValueError):
            probe.inspect_carry(good.replace("#c:relocation_not_supported", "#c:other"))


if __name__ == "__main__":
    unittest.main()
