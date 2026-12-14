import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"tools/agent"))
import insignis_gem_format_probe as probe

class GemFormatTests(unittest.TestCase):
    def test_codec_is_required_and_scoped_to_method(self):
        head="  private static com.mojang.datafixers.kinds.App lambda$static$0(example);\n    Code:\n"
        sequence=("       1: getstatic #404 // Field dev/shadowsoffire/apotheosis/tiers/TieredWeights.CODEC:Lcom/mojang/serialization/MapCodec;\n"
                  "       4: ldc_w #409 // String weights\n"
                  "       7: invokevirtual #410 // Method com/mojang/serialization/MapCodec.fieldOf:(Ljava/lang/String;)Lcom/mojang/serialization/MapCodec;\n")
        self.assertEqual(probe.codec_anchor(head+sequence)["field"],"weights")
        for text in (head+sequence.replace("String weights","String weight"),head+sequence.replace("MapCodec.fieldOf","MapCodec.optionalFieldOf"),head+"  private static void unrelated();\n"+sequence):
            with self.assertRaises(ValueError):probe.codec_anchor(text)

    def test_purity_requires_exact_sequence(self):
        base="\n  static {};\n"+"".join(" // String "+v+"\n" for v in probe.EXPECTED_PURITY)
        self.assertEqual(probe.purity_anchor(base),list(probe.EXPECTED_PURITY))
        with self.assertRaises(ValueError):probe.purity_anchor(base.replace("String normal","String other"))
        with self.assertRaises(ValueError):probe.purity_anchor(base+" // String normal\n")

    def test_json_shapes_are_counted(self):
        result=probe.shapes([{"weights":{},"values":{"flawed":1},"operation":"add_value"},{"weight":1}])
        self.assertEqual(result["root_keys"],{"operation":1,"values":1,"weight":1,"weights":1})
        self.assertEqual(result["value_keys"],["flawed"])
        with self.assertRaises(ValueError):probe.shapes([[]])

    def test_rights_checked_before_file_access(self):
        with patch.object(probe.artifact_rights,"assert_allowed",side_effect=RuntimeError("held")),patch.object(Path,"open") as opened:
            with self.assertRaisesRegex(RuntimeError,"held"):probe.inputs(Path("missing"),{})
            opened.assert_not_called()

if __name__=="__main__":unittest.main()
