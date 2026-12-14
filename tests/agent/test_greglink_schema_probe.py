import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("greglink_schema_probe", Path(__file__).resolve().parents[2] / "tools/agent/greglink_schema_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

class SchemaAnchorTests(unittest.TestCase):
    def test_missing_method_rejected(self):
        with self.assertRaises(ValueError):
            probe.method("not a javap output", "safeClinit")

    def test_wrong_target_not_accepted(self):
        transformer = ("  public java.lang.Object transform(java.lang.Object);\n Method safeClinit:\n"
                       "  private void safeClinit(java.lang.Object);\n String <clinit>\n"
                       " String dev/latvian/mods/kubejs/recipe/schema/RecipeSchema\n"
                       " String dev/latvian/mods/kubejs/recipe/RecipeKey\n iconst_3\n sipush        189\n"
                       " String SCHEMA\n Field org/objectweb/asm/tree/MethodNode.instructions\n}")
        result = probe.anchors(transformer, "RecipeSchema SCHEMA;\nstatic {};")
        self.assertFalse(result["target_routes_to_safe_clinit"])
        self.assertTrue(result["rewrite_builds_schema_and_empty_key_array"])

if __name__ == "__main__":
    unittest.main()
