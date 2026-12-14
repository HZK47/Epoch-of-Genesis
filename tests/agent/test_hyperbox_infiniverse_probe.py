import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("hyperbox_infiniverse_probe", Path(__file__).resolve().parents[2] / "tools/agent/hyperbox_infiniverse_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

class NestedSelectionTests(unittest.TestCase):
    def test_declaration_error_rejected(self):
        with self.assertRaises(ValueError):
            probe.select_infiniverse({"declaration_errors": ["bad metadata"], "nested": []})

    def test_wrong_embedded_identity_rejected(self):
        entry = {"sha256": probe.NESTED_SHA, "errors": [], "metadata": {"META-INF/neoforge.mods.toml": {"mods": [{"modId": "different"}]}}}
        with self.assertRaises(ValueError):
            probe.select_infiniverse({"nested": [entry]})

if __name__ == "__main__":
    unittest.main()
