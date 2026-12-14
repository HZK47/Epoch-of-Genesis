import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("quark_sophisticated_probe", Path(__file__).resolve().parents[2] / "tools/agent/quark_sophisticated_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

class CandidateScreenTests(unittest.TestCase):
    def test_missing_method_rejected(self):
        with self.assertRaises(ValueError):
            probe.method("no methods", "isScreenAllowed")

    def test_missing_initializer_rejected(self):
        with self.assertRaises(ValueError):
            probe.assess("no initializer", "", [])

    def test_missing_allowlist_rejected(self):
        with self.assertRaises(ValueError):
            probe.assess("  static {};\n other field", "", [])

if __name__ == "__main__":
    unittest.main()
