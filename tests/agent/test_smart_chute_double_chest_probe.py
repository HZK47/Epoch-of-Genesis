"""Regression tests for Smart Chute bytecode evidence parsing."""
import importlib.util
from pathlib import Path
import unittest

MODULE = Path(__file__).resolve().parents[2] / "tools/agent/smart_chute_double_chest_probe.py"
spec = importlib.util.spec_from_file_location("smart_chute_probe", MODULE)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

SAMPLE = """  protected Handler getExternalItemHandler();
    Code:
       4: invokevirtual #1 // Method MountedStorageHolder.isDoubleChest:()Z
       7: ifeq          27
      14: invokevirtual #2 // Method MountedStorageHolder.isMainStorage:()Z
      17: ifne          27
      20: getstatic #3 // Field NoopStorageWrapper.INSTANCE:LNoop;
      23: invokevirtual #4 // Method NoopStorageWrapper.getInventoryForInputOutput:()LHandler;
      26: areturn
      31: invokevirtual #5 // Method MountedStorageHolder.getMainStorageWrapper:()LWrapper;
      34: invokeinterface #6 // InterfaceMethod IStorageWrapper.getInventoryForInputOutput:()LHandler;
      39: areturn
  public void next();
"""

class ProbeTests(unittest.TestCase):
    def test_accepts_expected_shape(self):
        self.assertTrue(probe.verify(SAMPLE))

    def test_rejects_modified_branch(self):
        with self.assertRaises(ValueError):
            probe.verify(SAMPLE.replace("ifne          27", "ifne          20"))

    def test_rejects_missing_noop(self):
        with self.assertRaises(ValueError):
            probe.verify(SAMPLE.replace("NoopStorageWrapper.INSTANCE:", "OtherWrapper.INSTANCE:"))

if __name__ == "__main__":
    unittest.main()
