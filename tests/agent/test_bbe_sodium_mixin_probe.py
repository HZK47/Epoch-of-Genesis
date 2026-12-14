import hashlib
import io
from pathlib import Path
import sys
import tempfile
import unittest
import warnings
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import bbe_sodium_mixin_probe as probe


def archive(entries):
    result = io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        with zipfile.ZipFile(result, "w") as z:
            for name, value in entries:
                z.writestr(name, value)
    return result.getvalue()


class BbeSodiumProbeTests(unittest.TestCase):
    def test_comparison_distinguishes_missing_changed_and_identical(self):
        left = {"same": "a", "changed": "b", "missing": None}
        right = {"same": "a", "changed": "c", "missing": "d"}
        self.assertEqual(probe.compare(left, right), {
            "changed": "different_class_bytes", "missing": "missing",
            "same": "identical_class_bytes"})
        with self.assertRaisesRegex(ValueError, "target sets differ"):
            probe.compare({"x": "a"}, {"y": "a"})

    def test_reads_target_from_embedded_not_outer_archive(self):
        symbol = "net.caffeinemc.mods.sodium.Example"
        inner = archive([(symbol.replace(".", "/") + ".class", b"inner")])
        nested = "META-INF/jarjar/net.caffeinemc.sodium-neoforge-0.8.13+mc1.21.1-mod.jar"
        outer = archive([(nested, inner), (symbol.replace(".", "/") + ".class", b"outer")])
        with patch.object(zipfile.ZipFile, "extract", side_effect=AssertionError("extract")),              patch.object(zipfile.ZipFile, "extractall", side_effect=AssertionError("extractall")):
            result = probe.sodium_hashes(outer, "0.8.13", [symbol, "absent.Class"])
        self.assertEqual(result["targets"][symbol], hashlib.sha256(b"inner").hexdigest())
        self.assertIsNone(result["targets"]["absent.Class"])
        self.assertEqual(result["embedded_sha256"], hashlib.sha256(inner).hexdigest())

    def test_rejects_duplicate_nested_class_names(self):
        name = "net/caffeinemc/mods/sodium/Example.class"
        inner = archive([(name, b"a"), (name, b"b")])
        nested = "META-INF/jarjar/net.caffeinemc.sodium-neoforge-0.8.13+mc1.21.1-mod.jar"
        with self.assertRaisesRegex(ValueError, "duplicate or case-colliding"):
            probe.sodium_hashes(archive([(nested, inner)]), "0.8.13", [name[:-6].replace("/", ".")])

    def test_digest_checked_before_archive_read(self):
        (ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".tmp") as temp:
            path = Path(temp) / "candidate.jar"
            path.write_bytes(b"not an archive")
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                probe.verified_bytes(path, "0" * 64)
            self.assertEqual(probe.verified_bytes(path, hashlib.sha256(b"not an archive").hexdigest()),
                             b"not an archive")

    def test_declared_mixin_targets_only_and_class_identity(self):
        metadata = b'[[mixins]]\nconfig = "mixins.json"\n'
        config = b'{"package":"example","mixins":["Example"],"server":[]}'
        data = archive([("META-INF/neoforge.mods.toml", metadata), ("mixins.json", config),
                        ("example/Example.class", b"fixture")])
        parsed = {"this_class": "example/Example", "targets": [
            {"symbol": "net.caffeinemc.mods.sodium.Target"},
            {"symbol": "net.minecraft.Ignore"}]}
        with patch.object(probe.artifact_mixin_targets, "class_targets", return_value=parsed):
            self.assertEqual(probe.bbe_targets(data), {
                "net.caffeinemc.mods.sodium.Target": ["example.Example"]})
        parsed["this_class"] = "wrong/Example"
        with patch.object(probe.artifact_mixin_targets, "class_targets", return_value=parsed):
            with self.assertRaisesRegex(ValueError, "does not match"):
                probe.bbe_targets(data)


if __name__ == "__main__":
    unittest.main()
