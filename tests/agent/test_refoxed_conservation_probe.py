import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location("refoxed_conservation_probe", pathlib.Path(__file__).resolve().parents[2] / "tools/agent/refoxed_conservation_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

def fixture(sort="nextAcceptingSlot Slot.getMaxStackSize Utils.restoreIfChanged", quick="Utils.restoreIfChanged", restore="totals Slot.set", throw="ClickType.THROW"):
    def cls(name, body):
        return "  public static void " + name + "();\n    " + body + "\n}\n"
    return [cls("inventorySortServer", sort), cls("execute", quick), cls("restoreIfChanged", restore), cls("execute", throw)]

class ConservationAnchors(unittest.TestCase):
    def test_scoped_positive(self):
        self.assertTrue(probe.evaluate(fixture())["throw_body_has_no_direct_restore_call"])
    def test_missing_sort_guard_fails(self):
        with self.assertRaises(ValueError):
            probe.evaluate(fixture(sort="nextAcceptingSlot Slot.getMaxStackSize"))
    def test_changed_throw_body_fails(self):
        with self.assertRaises(ValueError):
            probe.evaluate(fixture(throw="ClickType.THROW restoreIfChanged"))

if __name__ == "__main__":
    unittest.main()
