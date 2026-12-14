import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools/agent"))
import biolith_worldgen_codec_probe as probe

PARAM = """
biolith$relaxBiomeParameterRange(float);
 Code:
  fload_0
  ldc // float -4.0f
  invokestatic // java/lang/Math.min:
  fload_1
  ldc // float 4.0f
  invokestatic // java/lang/Math.max:
  invokeinterface // Operation.call:
 RuntimeVisibleAnnotations:
  WrapOperation(
   method=["<clinit>()V"]
   target="Lcom/mojang/serialization/Codec;floatRange(FF)Lcom/mojang/serialization/Codec;"
   ordinal=0
 RuntimeInvisibleAnnotations:
  Lnet/minecraft/world/level/biome/Climate$Parameter;
"""
OFFSET = """
biolith$relaxBiomeParameterOffset(float);
 Code:
  fload_0
  ldc // float 3.0f
  invokestatic // java/lang/Math.min:
  fload_1
  ldc // float 4.0f
  invokestatic // java/lang/Math.max:
  invokeinterface // Operation.call:
 RuntimeVisibleAnnotations:
  WrapOperation(
   method=["lambda$static$7(LRecordCodecBuilder;)LApp;"]
   target="Lcom/mojang/serialization/Codec;floatRange(FF)Lcom/mojang/serialization/Codec;"
   ordinal=0
 RuntimeInvisibleAnnotations:
  Lnet/minecraft/world/level/biome/Climate$ParameterPoint;
"""


class BiolithCodecProbeTests(unittest.TestCase):
    def test_expected_wrapper_and_annotation_anchors(self):
        self.assertTrue(all(probe.validate_disassembly(PARAM, OFFSET).values()))

    def test_reject_changed_bound_or_operation(self):
        with self.assertRaises(ValueError):
            probe.validate_disassembly(PARAM.replace("float -4.0f", "float -2.0f"), OFFSET)
        with self.assertRaises(ValueError):
            probe.validate_disassembly(PARAM, OFFSET.replace("java/lang/Math.max:", "java/lang/Math.min:"))

    def test_reject_changed_target_or_ordinal(self):
        with self.assertRaises(ValueError):
            probe.validate_disassembly(PARAM.replace("ordinal=0", "ordinal=1"), OFFSET)
        with self.assertRaises(ValueError):
            probe.validate_disassembly(PARAM, OFFSET.replace("Climate$ParameterPoint;", "Climate$Parameter;"))

    def test_rights_hold_precedes_artifact_open(self):
        (probe.ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=probe.ROOT / ".tmp") as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            child = root / "checkout"
            child.mkdir()
            previous = (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                        probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe, "ROOT", child), patch.object(probe.artifact_rights, "load_current_policy", return_value={}), \
                     patch.object(probe.artifact_rights, "assert_allowed", side_effect=ValueError("held")), \
                     patch.object(probe.zipfile, "ZipFile") as archive:
                    with self.assertRaisesRegex(ValueError, "held"):
                        probe.inspect(root)
                    archive.assert_not_called()
            finally:
                (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                 probe.artifact_rights.BACKLOG_PATH) = previous

    def test_wrong_artifact_hash_rejected_before_javap(self):
        (probe.ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=probe.ROOT / ".tmp") as directory:
            root = Path(directory)
            (root / ".git").mkdir()
            child = root / "checkout"
            child.mkdir()
            path = root / ".cache/mod-research/artifacts" / ("manifest-001261--" + probe.SHA + ".jar")
            path.parent.mkdir(parents=True)
            path.write_bytes(b"not the pinned candidate")
            previous = (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                        probe.artifact_rights.BACKLOG_PATH)
            try:
                with patch.object(probe, "ROOT", child), patch.object(probe.artifact_rights, "load_current_policy", return_value={}), \
                     patch.object(probe.artifact_rights, "assert_allowed"), patch.object(probe.subprocess, "run") as run:
                    with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                        probe.inspect(root)
                    run.assert_not_called()
            finally:
                (probe.artifact_rights.POLICY_PATH, probe.artifact_rights.CATALOG_PATH,
                 probe.artifact_rights.BACKLOG_PATH) = previous


if __name__ == "__main__":
    unittest.main()
