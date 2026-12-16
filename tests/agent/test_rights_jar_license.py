import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "pack"))
import rights_jar_license as rjl  # noqa: E402


def make_jar(directory: Path, toml: str | None) -> Path:
    path = directory / "m.jar"
    with zipfile.ZipFile(path, "w") as archive:
        if toml is not None:
            archive.writestr("META-INF/neoforge.mods.toml", toml)
    return path


class DeclaredLicenseTest(unittest.TestCase):
    def test_reads_top_level_license(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(rjl.declared_license(make_jar(Path(tmp), 'license = " MIT "\n[[mods]]\nmodId="a"\n')), "MIT")

    def test_missing_metadata_or_license_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(rjl.declared_license(make_jar(Path(tmp), None)), "")
            self.assertEqual(rjl.declared_license(make_jar(Path(tmp), '[[mods]]\nmodId="a"\n')), "")
            self.assertEqual(rjl.declared_license(Path(tmp) / "absent.jar"), "")

    def test_source_detection(self):
        self.assertEqual(rjl.source_of({"update": {"curseforge": {}}, "download": {"url": "x"}}), "curseforge")
        self.assertEqual(rjl.source_of({"download": {"url": "https://cdn.modrinth.com/a"}}), "modrinth")
        self.assertEqual(rjl.source_of({"download": {"url": "https://maven.ftb.dev/a"}}), "direct")


if __name__ == "__main__":
    unittest.main()
