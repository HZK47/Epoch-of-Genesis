"""Exercise static probe guards without loading Minecraft or third-party classes."""
from contextlib import ExitStack
import hashlib
import importlib.util
import io
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import jar_audit

spec = importlib.util.spec_from_file_location("sophisticated_void_probe", ROOT / "tools/agent/sophisticated_void_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)
CLASS_NAME = probe.CLASS.replace(".", "/") + ".class"
CLASS_BYTES = b"controlled class fixture"


def fake_disassembly():
    return "\n\n".join([
        "public ItemStack onBeforeInsert(InventoryHandler, int, ItemStack, boolean);\nVoidType.SLOT_OVERFLOW getStackInSlot isEmpty matchesFilter hasSlotOverflowMatch ItemStack.EMPTY",
        "public boolean hasSlotOverflowMatch(InventoryHandler, ItemStack);\nshouldMatchDurability shouldMatchComponents getFullStacks getPartialStacks hasOverflowMatch",
        "static boolean hasOverflowMatch(Set, Set, Predicate);\njava/util/Set.iterator Predicate.test java/util/Set.iterator Predicate.test",
        "private boolean stacksMatchForOverflow(ItemStack, ItemStack);\nItemStack.getItem shouldMatchDurability getDamageValue shouldMatchComponents areItemStackComponentsEqualIgnoreDurability",
        "private void setFromLegacyComponent();\nLEGACY_SHOULD_VOID_OVERFLOW VOID_TYPE VoidType.ALWAYS VoidType.SLOT_OVERFLOW ItemStack.remove save:()V",
    ])


class ProbeGuardTests(unittest.TestCase):
    def setUp(self):
        temporary_parent = ROOT / ".tmp"
        temporary_parent.mkdir(exist_ok=True)
        self.temporary = tempfile.TemporaryDirectory(prefix="void-probe-test-", dir=temporary_parent)
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        (self.root / ".git").mkdir()
        self.cache = self.root / ".cache/mod-research/artifacts"
        self.cache.mkdir(parents=True)
        self.rights = SimpleNamespace(load_current_policy=mock.Mock(return_value={}), assert_allowed=mock.Mock())
        self.expected_class_sha = hashlib.sha256(CLASS_BYTES).hexdigest()

    def candidate(self, class_bytes=CLASS_BYTES, extra_entries=()):
        temporary_jar = self.cache / "candidate.tmp"
        def write(filler):
            with zipfile.ZipFile(temporary_jar, "w", compression=zipfile.ZIP_STORED) as jar:
                jar.writestr(CLASS_NAME, class_bytes)
                for name in extra_entries:
                    jar.writestr(name, b"x")
                jar.writestr("data/padding.bin", filler)
        write(b"")
        padding = 1882482 - temporary_jar.stat().st_size
        self.assertGreater(padding, 0)
        write(bytes(padding))
        self.assertEqual(1882482, temporary_jar.stat().st_size)
        sha = hashlib.sha256(temporary_jar.read_bytes()).hexdigest()
        jar = self.cache / ("manifest-000142--" + sha + ".jar")
        temporary_jar.replace(jar)
        return jar, sha

    def context(self, sha):
        stack = ExitStack()
        stack.enter_context(mock.patch.object(probe, "ROOT", self.root))
        stack.enter_context(mock.patch.object(probe, "SHA", sha))
        stack.enter_context(mock.patch.object(probe, "CLASS_SHA", self.expected_class_sha))
        stack.enter_context(mock.patch.object(sys, "path", list(sys.path)))
        stack.enter_context(mock.patch.dict(sys.modules, {"artifact_rights": self.rights, "jar_audit": jar_audit}))
        return stack

    def test_valid_fixture_and_windows_newlines(self):
        _, sha = self.candidate()
        with self.context(sha), mock.patch.object(probe, "disassemble", return_value=fake_disassembly().replace("\n", "\r\n")) as javap:
            result = probe.inspect(self.root)
        self.assertTrue(all(result["checks"].values()))
        self.rights.assert_allowed.assert_called_once()
        javap.assert_called_once()

    def test_rights_hold_rejected_before_open_or_javap(self):
        _, sha = self.candidate()
        self.rights.assert_allowed.side_effect = PermissionError("rights hold")
        with self.context(sha), mock.patch.object(Path, "open", side_effect=AssertionError("unexpected open")), mock.patch.object(probe, "disassemble") as javap:
            with self.assertRaisesRegex(PermissionError, "rights hold"):
                probe.inspect(self.root)
        javap.assert_not_called()

    def test_changed_archive_hash_rejected_before_javap(self):
        jar, sha = self.candidate()
        with jar.open("r+b") as f:
            f.seek(10)
            old = f.read(1)
            f.seek(10)
            f.write(bytes([old[0] ^ 1]))
        with self.context(sha), mock.patch.object(probe, "disassemble") as javap:
            with self.assertRaisesRegex(ValueError, "Artifact digest mismatch"):
                probe.inspect(self.root)
        javap.assert_not_called()

    def test_changed_class_rejected_before_javap(self):
        _, sha = self.candidate(class_bytes=b"different class")
        with self.context(sha), mock.patch.object(probe, "disassemble") as javap:
            with self.assertRaisesRegex(ValueError, "Unexpected target class"):
                probe.inspect(self.root)
        javap.assert_not_called()

    def test_case_colliding_archive_paths_rejected_before_javap(self):
        _, sha = self.candidate(extra_entries=("data/Example", "data/example"))
        with self.context(sha), mock.patch.object(probe, "disassemble") as javap:
            with self.assertRaisesRegex(ValueError, "case-colliding"):
                probe.inspect(self.root)
        javap.assert_not_called()

    def test_missing_bytecode_pattern_fails_closed(self):
        _, sha = self.candidate()
        altered = fake_disassembly().replace("getPartialStacks", "getOtherStacks")
        with self.context(sha), mock.patch.object(probe, "disassemble", return_value=altered):
            with self.assertRaisesRegex(ValueError, "Unexpected static method structure"):
                probe.inspect(self.root)

    def test_duplicate_method_signature_rejected(self):
        _, sha = self.candidate()
        altered = fake_disassembly() + "\n\npublic boolean hasSlotOverflowMatch(InventoryHandler, ItemStack);\nextra"
        with self.context(sha), mock.patch.object(probe, "disassemble", return_value=altered):
            with self.assertRaisesRegex(ValueError, "Expected one matching method"):
                probe.inspect(self.root)


class BoundedDisassemblyTests(unittest.TestCase):
    def test_oversized_output_is_killed_and_rejected(self):
        proc = mock.Mock()
        proc.stdout = io.BytesIO(b"x" * (probe.MAX_JAVAP_OUTPUT + 1))
        proc.returncode = 0
        proc.poll.return_value = 0
        proc.wait.return_value = 0
        with mock.patch.object(probe.subprocess, "Popen", return_value=proc):
            with self.assertRaisesRegex(ValueError, "output exceeded limits"):
                probe.disassemble(Path("fixture.jar"))
        proc.kill.assert_called_once()

    def test_timeout_kills_child(self):
        proc = mock.Mock()
        proc.stdout = io.BytesIO(b"")
        proc.poll.return_value = None
        proc.wait.side_effect = [subprocess.TimeoutExpired("javap", 30), 0]
        with mock.patch.object(probe.subprocess, "Popen", return_value=proc):
            with self.assertRaises(subprocess.TimeoutExpired):
                probe.disassemble(Path("fixture.jar"))
        proc.kill.assert_called_once()


if __name__ == "__main__":
    unittest.main()
