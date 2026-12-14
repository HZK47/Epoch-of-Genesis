import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("entity_culling_capture_probe", Path(__file__).resolve().parents[2] / "tools/agent/entity_culling_capture_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

class CaptureTests(unittest.TestCase):
    def test_missing_method_fails_closed(self):
        with self.assertRaises(ValueError):
            probe.method("empty output", "extractEntityData")

    def test_missing_handoff_is_not_accepted(self):
        base = ("  void extractEntityData(java.lang.Object);\n class java/util/ArrayList\n ClientLevel.entitiesForRendering\n"
                " LevelChunk.getBlockEntities\n Method prefetchBlockEntityData:\n CullTask.setEntitiesForRendering:\n}")
        task = "  private void cullBlockEntities(java.lang.Object);\n Field blockEntities:Ljava/util/List;\n java/util/List.iterator:\n}"
        self.assertFalse(probe.anchors(base, task)["capture_allocates_lists_and_passes_them_to_task"])

if __name__ == "__main__":
    unittest.main()
