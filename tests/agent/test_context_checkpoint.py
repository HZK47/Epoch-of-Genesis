import importlib.util
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("context_checkpoint", Path(__file__).parents[2] / "tools/agent/context_checkpoint.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def project_tmp():
    root = Path(__file__).resolve().parents[2]
    for directory in (root / ".tmp", root / ".tmp" / "context-checkpoint-tests"):
        if directory.exists() and (directory.is_symlink() or getattr(os.lstat(directory), "st_file_attributes", 0) & 0x400):
            raise RuntimeError("unsafe_test_directory")
        directory.mkdir(exist_ok=True)
    target = (root / ".tmp" / "context-checkpoint-tests").resolve()
    if not target.is_relative_to(root):
        raise RuntimeError("unsafe_test_directory")
    return tempfile.TemporaryDirectory(dir=target)

def sample():
    value = {name: "A concise project-specific note" for name in module.FIELDS}
    value.update(safe_task_boundary=True, in_flight_or_pending=False)
    return value

class ContextTests(unittest.TestCase):
    def test_actual_window_and_800k_cap(self):
        self.assertEqual(module.telemetry({"context_window": {"context_window_size": 1000000, "total_input_tokens": 795000, "total_output_tokens": 5000}})["state"], "checkpoint_due")
        self.assertEqual(module.telemetry({"context_window": {"context_window_size": 262144, "total_input_tokens": 209714, "total_output_tokens": 1}})["threshold"], 209715)
        self.assertEqual(module.telemetry({"context_window": {"context_window_size": 2000000, "total_input_tokens": 1, "total_output_tokens": 0}})["threshold"], 800000)

    def test_unknown_or_invalid(self):
        for value in ({}, {"context_window": None}, {"context_window": {"context_window_size": 1000, "total_input_tokens": 0, "total_output_tokens": 0}}, {"context_window": {"context_window_size": True, "total_input_tokens": 1, "total_output_tokens": 2}}, {"context_window": {"context_window_size": 1000, "total_input_tokens": -1, "total_output_tokens": 0}}):
            self.assertEqual(module.telemetry(value)["state"], "unknown")

    def test_does_not_use_used_percentage(self):
        result = module.telemetry({"context_window": {"context_window_size": 1000000, "total_input_tokens": 10, "total_output_tokens": 1, "used_percentage": 99}})
        self.assertEqual(result["state"], "below_threshold")

    def test_write_and_unique(self):
        with project_tmp() as root:
            first = module.handoff(sample(), Path(root))
            second = module.handoff(sample(), Path(root))
            self.assertNotEqual(first, second)
            self.assertEqual(json.loads(first.read_text(encoding="utf8"))["schema"], "eog-context-handoff/v1")
            self.assertEqual(first.parent, Path(root) / ".cache/agent/context-handoffs")

    def test_boundaries_and_secrets(self):
        with project_tmp() as root:
            for key, value in (("safe_task_boundary", False), ("in_flight_or_pending", True), ("objective", "api_key=abcdefghijk")):
                record = sample(); record[key] = value
                with self.assertRaises(ValueError): module.handoff(record, Path(root))
            self.assertFalse((Path(root) / ".cache").exists())

    def test_github_token_formats_cannot_enter_handoff(self):
        prefixes = ("".join(("gh", kind, "_")) for kind in "pousr")
        prefixes = list(prefixes) + ["".join(("github", "_pat_"))]
        with project_tmp() as root:
            for prefix in prefixes:
                record = sample(); record["objective"] = "Review value " + prefix + "A" * 36
                with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                    module.handoff(record, Path(root))
            self.assertFalse((Path(root) / ".cache").exists())

    def test_schema_and_lengths(self):
        with project_tmp() as root:
            for change in ({"unknown": "value"}, {"next_actions": " "}, {"next_actions": "x" * 2001}):
                record = sample(); record.update(change)
                with self.assertRaises(ValueError): module.handoff(record, Path(root))

    def test_impact_map_and_verification_targets_required(self):
        with project_tmp() as root:
            for name in ("impact_map", "verification_targets"):
                record = sample(); del record[name]
                with self.assertRaises(ValueError): module.handoff(record, Path(root))

    def test_large_input(self):
        with self.assertRaises(ValueError): module.parse_stdin(io.StringIO("x" * (module.MAX_INPUT + 1)))

if __name__ == "__main__": unittest.main()
