"""Inspect a pinned AE2 autocrafting branch without executing mod code."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights
import jar_audit

RECORD = "manifest:000131"
SHA = "219cbf2b3e677567d843ddeea568eda75db35dea545b04b7b904c8587c264077"
PATH = ".cache/mod-research/artifacts/manifest-000131-appliedenergistics2-19.2.20.jar"
CLASSES = {
    "appeng.crafting.CraftingTreeNode": "20f845c4d5faba93315cb0b3a193377491575c46a667c4afec5603b30a42ff4c",
    "appeng.crafting.CraftingTreeProcess": "ad12dda19b2b730a540f269ce640158d7d46c07edd7709f5ea7285589ce8e6a0",
}
REPORT = ROOT / "docs/research/ae2-zero-pattern-evidence.json"


def method(text: str, name: str) -> str:
    pattern = r"(?ms)^  [^\n]*\b" + re.escape(name) + r"\([^\n]*\)(?: throws [^\n]*)?;\s*\n(.*?)(?=^  [^\n]*\([^\n]*\)(?: throws [^\n]*)?;|^}\s*$|\Z)"
    found = re.findall(pattern, text)
    if len(found) != 1:
        raise ValueError("Missing or ambiguous method: " + name)
    return found[0]


def instructions(text: str) -> list[tuple[int, str, str]]:
    result = []
    for line in text.splitlines():
        match = re.match(r"\s*(\d+):\s+(\S+)\s*(.*?)\s*$", line)
        if match:
            result.append((int(match.group(1)), match.group(2), match.group(3)))
    return result


def verify(node: str, process: str) -> dict:
    code = instructions(method(node, "request"))
    required = [
        (167, "aload", "7"), (169, "aload_0", ""), (170, "getfield", "Field what:"),
        (173, "invokevirtual", "CraftingTreeProcess.getOutputCount:"), (176, "lstore", "8"),
        (178, "aload", "7"), (180, "getfield", "CraftingTreeProcess.possible:"),
        (183, "ifeq", "394"), (186, "lload", "5"), (188, "lconst_0", ""),
        (189, "lcmp", ""), (190, "ifle", "394"), (193, "aload", "7"),
        (195, "invokevirtual", "CraftingTreeProcess.limitsQuantity:"), (198, "ifeq", "207"),
        (201, "lconst_1", ""), (202, "lstore", "10"), (204, "goto", "219"),
        (207, "lload", "5"), (209, "lload", "8"), (211, "ladd", ""),
        (212, "lconst_1", ""), (213, "lsub", ""), (214, "lload", "8"),
        (216, "ldiv", ""), (217, "lstore", "10")
    ]
    offsets = {off: (op, arg) for off, op, arg in code}
    for off, op, arg in required:
        if off not in offsets or offsets[off][0] != op or arg not in offsets[off][1]:
            raise ValueError(f"Unexpected request instruction at {off}")
    if [off for off, _, _ in code if 167 <= off <= 217] != [x[0] for x in required]:
        raise ValueError("Unexpected instruction in audited branch")
    output = instructions(method(process, "getOutputCount"))
    expected = [
        (0, "lconst_0", ""), (1, "lstore_2", ""),
        (25, "ifeq", "60"), (43, "invokevirtual", "AEKey.matches:"),
        (46, "ifeq", "57"), (49, "lload_2", ""), (52, "invokevirtual", "GenericStack.amount:"),
        (55, "ladd", ""), (56, "lstore_2", ""), (60, "lload_2", ""), (61, "lreturn", "")
    ]
    by_offset = {off: (op, arg) for off, op, arg in output}
    for off, op, arg in expected:
        if off not in by_offset or by_offset[off][0] != op or arg not in by_offset[off][1]:
            raise ValueError(f"Unexpected output-count instruction at {off}")
    return {
        "output_count_starts_at_zero_and_adds_matching_outputs": True,
        "request_divides_by_output_count_when_quantity_not_limited": True,
        "intervening_branches_test_other_values_not_output_count": True,
    }


def inspect(input_root: Path) -> dict:
    root = input_root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").exists():
        raise ValueError("Input must contain this project checkout")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    path = (root / PATH).resolve(strict=True)
    if not path.is_relative_to(root) or path.stat().st_size > 20_000_000:
        raise ValueError("Candidate path or size invalid")

    def check_sha():
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != SHA:
                raise ValueError("Artifact SHA-256 mismatch")

    check_sha()
    hashes = {}
    with zipfile.ZipFile(path) as archive:
        jar_audit.validate_entries(archive.infolist())
        for name, expected in CLASSES.items():
            info = archive.getinfo(name.replace(".", "/") + ".class")
            hashes[name] = hashlib.sha256(jar_audit.read_limited(archive, info, jar_audit.MAX_CLASS)).hexdigest()
            if hashes[name] != expected:
                raise ValueError("Class SHA-256 mismatch: " + name)
    outputs = []
    for name in CLASSES:
        try:
            proc = subprocess.run(["javap", "-c", "-p", "-classpath", str(path), name], capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=30)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("javap timed out") from exc
        if proc.returncode or len(proc.stdout) > 2_000_000:
            raise ValueError("javap failed or output exceeded limit")
        outputs.append(proc.stdout)
    check_sha()
    return {
        "schema": "eog-ae2-zero-pattern/v1", "record_id": RECORD, "version": "19.2.20",
        "artifact_sha256": SHA, "class_sha256": hashes, "flags": verify(*outputs),
        "limits": [
            "Exact unselected candidate and static bytecode only; no mod, game or loader execution.",
            "Branch conditions include one child pattern, a possible process, a positive request and limitsQuantity false.",
            "No evidence that any EOG addon supplies an output-mismatched pattern, or that the branch is reachable in EOG.",
            "The upstream maintainer attributes the reported mismatch to the addon; an earlier unrelated fix is not evidence of this issue's ancestry."
        ]
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        report = inspect(args.input_root)
        if args.write:
            REPORT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(REPORT.read_text(encoding="utf-8")) != report:
            raise ValueError("Recorded evidence differs")
        print("PASS: exact AE2 zero-output pattern branch")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
