import io
import sys
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools" / "pack"))
import build_release as br  # noqa: E402

SHA = "a" * 40
BOOT = {"filename": "boot.jar", "url": "https://example.test/boot.jar", "sha256": "b" * 64}
INST = {"filename": "inst.jar", "url": "https://example.test/inst.jar", "sha256": "c" * 64}


class BuildReleaseTests(unittest.TestCase):
    def test_pack_url_requires_full_sha(self):
        self.assertTrue(br.pack_url(SHA).endswith(f"/{SHA}/pack/pack.toml"))
        self.assertIn("b" * 64, br.pack_url("b" * 64))
        for bad in ("main", "abc123", SHA.upper(), SHA + "0"):
            with self.assertRaises(ValueError):
                br.pack_url(bad)

    def test_zip_is_deterministic_and_has_expected_entries(self):
        first = br.build_side("client", "1.0", SHA, BOOT, INST)
        second = br.build_side("client", "1.0", SHA, BOOT, INST)
        self.assertEqual(first, second)
        with zipfile.ZipFile(io.BytesIO(first)) as archive:
            self.assertEqual(archive.namelist(), ["README.txt", "install.ps1", "install.sh"])
            sh = archive.read("install.sh").decode()
            self.assertIn("-s client", sh)
            self.assertIn("c" * 64, sh)
            self.assertIn(br.TIER, archive.read("README.txt").decode())
            self.assertEqual(archive.getinfo("install.sh").external_attr >> 16, 0o755)

    def test_server_side_differs_and_uses_server_flag(self):
        client = br.build_side("client", "1.0", SHA, BOOT, INST)
        server = br.build_side("server", "1.0", SHA, BOOT, INST)
        self.assertNotEqual(client, server)
        with zipfile.ZipFile(io.BytesIO(server)) as archive:
            self.assertIn("-s server", archive.read("install.ps1").decode())

    def test_no_crlf_in_shell_script(self):
        data = br.build_side("client", "1.0", SHA, BOOT, INST)
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertNotIn(b"\r", archive.read("install.sh"))

    def test_companion_jar_is_included_under_mods(self):
        data = br.build_side("server", "1.0", SHA, BOOT, INST, ("cdg_core.jar", b"JARBYTES"))
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            self.assertEqual(archive.read("mods/cdg_core.jar"), b"JARBYTES")
            self.assertIn("install.sh", archive.namelist())
        self.assertEqual(data, br.build_side("server", "1.0", SHA, BOOT, INST, ("cdg_core.jar", b"JARBYTES")))


if __name__ == "__main__":
    unittest.main()
