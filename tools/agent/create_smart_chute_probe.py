"""Inspect one hash-pinned Create smart-chute class without executing mod code."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights, jar_audit

RECORD = "manifest:000148"
SHA = "192c7b0be13f523dcec9a7a2393bbc2614c3c9bd3edb1f7720a97bcd4f0b87a7"
CLASS = "com.simibubi.create.content.logistics.chute.SmartChuteBlockEntity"
CLASS_SHA = "18f2572c420411079639199360763135a60cdeb3a91df71edc39188263a98c7e"
GIT_HASH = "ac0c444d9828da3453ae8cc65338e8de063286fb"
REPORT = ROOT / "docs/research/create-smart-chute-evidence.json"

def verify(disassembly):
    pattern = r"(?ms)^  public void clearContent\(\);\s*\n(.*?)(?=^  (?:public|private|protected|static)\b|^}\s*$|\Z)"
    parts = re.findall(pattern, disassembly)
    if len(parts) != 1:
        raise ValueError("Missing or ambiguous clearContent method")
    code = []
    for line in parts[0].splitlines():
        m = re.match(r"\s*(\d+):\s+(\S+)\s*(.*?)\s*$", line)
        if m:
            code.append((int(m.group(1)), m.group(2), m.group(3)))
    required = [(0, "aload_0", ""), (1, "invokespecial", "ChuteBlockEntity.clearContent:()V"),
                (4, "aload_0", ""), (5, "getfield", "Field filtering:"),
                (8, "getstatic", "ItemStack.EMPTY:"), (11, "invokevirtual", "FilteringBehaviour.setFilter:"),
                (14, "pop", ""), (15, "return", "")]
    if len(code) != len(required):
        raise ValueError("Unexpected instruction count")
    for actual, expected in zip(code, required):
        if actual[0] != expected[0] or actual[1] != expected[1] or expected[2] not in actual[2]:
            raise ValueError("Unexpected clearContent bytecode")
    return {"calls_parent_clear_before_emptying_filter": True}

def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").exists():
        raise ValueError("Input must contain project checkout")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    path = (root / ".cache/mod-research/artifacts" / ("manifest-000148--" + SHA + ".jar")).resolve(strict=True)
    if not path.is_relative_to(root) or path.stat().st_size > 40_000_000:
        raise ValueError("Candidate path or size invalid")
    def check_hash():
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != SHA:
                raise ValueError("Candidate SHA-256 mismatch")
    check_hash()
    with zipfile.ZipFile(path) as z:
        jar_audit.validate_entries(z.infolist())
        manifest = jar_audit.read_limited(z, z.getinfo("META-INF/MANIFEST.MF"), jar_audit.MAX_METADATA).decode("utf-8")
        if len(re.findall(r"(?m)^Git-Hash: " + GIT_HASH + r"\s*$", manifest)) != 1:
            raise ValueError("Candidate manifest Git-Hash mismatch")
        cls = jar_audit.read_limited(z, z.getinfo(CLASS.replace(".", "/") + ".class"), jar_audit.MAX_CLASS)
        if hashlib.sha256(cls).hexdigest() != CLASS_SHA:
            raise ValueError("Candidate class SHA-256 mismatch")
    try:
        p = subprocess.run(["javap", "-c", "-p", "-classpath", str(path), CLASS],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("javap timed out") from exc
    if p.returncode or len(p.stdout) > 2 * 1024 * 1024:
        raise ValueError("javap failed or output exceeded limit")
    flags = verify(p.stdout)
    check_hash()
    return {"schema": "eog-create-smart-chute/v1", "record_id": RECORD, "version": "6.0.10-280",
            "artifact_sha256": SHA, "class_sha256": CLASS_SHA, "manifest_git_hash": GIT_HASH, "flags": flags,
            "limitations": ["Static inspection of one unselected development candidate; no game, loader or mod code executed.",
                            "A parent clear call and filter clear do not prove item conservation, event order or runtime behavior.",
                            "The train relocation report involves a different source revision and loader; this probe does not assess that bug.",
                            "Manifest source hash is candidate metadata, not independently verified source-to-binary equivalence."]}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        result = inspect(args.input_root)
        if args.write:
            REPORT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(REPORT.read_text(encoding="utf-8")) != result:
            raise ValueError("Recorded evidence differs")
        print("PASS: exact Create smart-chute evidence")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print("ERROR:", exc, file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
