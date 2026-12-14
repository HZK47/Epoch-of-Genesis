import json
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import feature_recycler_biome_probe as probe


class FeatureRecyclerEvidenceTests(unittest.TestCase):
    def test_bytecode_check_requires_loop_boundary_and_injection(self):
        code = "\n".join([
            "GenerationStep$Decoration.values:", "arraylength", "List.add:",
            "List.size:", "List.get:", "List.get:", "Map.put:",
            "214: iconst_0", "215: istore        9", "333: iconst_0",
            "334: istore        19", "336: iload         19", "338: iload         9",
            "340: iconst_1", "341: isub", "342: if_icmpge",
            "481: iinc          19, 1", "List.set:", "List.set:",
        ])
        annotations = '\n'.join(["FeatureRecycler.recycle:", "CallbackInfoReturnable.setReturnValue:",
                                  'method=["buildFeaturesPerStep', 'value="HEAD"', "cancellable=true"])
        self.assertTrue(probe.check_disassembly(code, annotations)["previous_biome_loop_is_strictly_less_than_current_minus_one"])
        with self.assertRaises(ValueError):
            probe.check_disassembly(code.replace("341: isub", "341: iadd"), annotations)
        with self.assertRaises(ValueError):
            probe.check_disassembly(code, annotations.replace("cancellable=true", "cancellable=false"))

    def test_hold_rejected_before_candidate_path_access(self):
        with mock.patch.object(probe.artifact_rights, "assert_allowed", side_effect=probe.artifact_rights.RightsHoldError("held")):
            with self.assertRaises(probe.artifact_rights.RightsHoldError):
                probe.checked_jar(Path("missing"), probe.RECYCLER, {})

    def test_unexpected_feature_shape_rejected(self):
        info = mock.Mock(filename="data/foo/worldgen/biome/sample.json", file_size=20)
        z = mock.Mock()
        z.infolist.return_value = [info]
        with mock.patch.object(probe.jar_audit, "read_limited", return_value=json.dumps({"features": [None]}).encode()):
            with self.assertRaisesRegex(ValueError, "Unexpected biome features"):
                probe.biome_counts(z)

    def test_biome_counts_are_based_on_lists(self):
        info = mock.Mock(filename="data/foo/worldgen/biome/sample.json", file_size=20)
        z = mock.Mock()
        z.infolist.return_value = [info]
        with mock.patch.object(probe.jar_audit, "read_limited", return_value=json.dumps({"features": [[], []]}).encode()):
            self.assertEqual(probe.biome_counts(z), {"biome_json_count": 1, "stage_list_lengths": {2: 1}})


if __name__ == "__main__":
    unittest.main()
