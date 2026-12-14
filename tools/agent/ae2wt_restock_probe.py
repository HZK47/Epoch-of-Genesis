"""Rights-checked static comparison of AE2WTLib restock guards."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights

RECORD_ID = "manifest:000132"
PIN = "bb6c926f171870440e6af57492bc1b66553848c67b1613e6b17d47773e0df0c3"
CLASS = "de.mari_023.ae2wtlib.AE2wtlibEvents"
MAX_JAR = 30_000_000

def canonical_hash(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()

def configure(base):
    base = Path(base).resolve(strict=True)
    if not ROOT.is_relative_to(base) or not (base / ".git").exists():
        raise ValueError("input root must contain the worktree")
    for name in ("artifact-rights-hold.json", "artifact-catalog.jsonl", "artifact-acquisition-backlog.jsonl"):
        if canonical_hash(ROOT / "docs/research" / name) != canonical_hash(base / "docs/research" / name):
            raise ValueError("worktree policy/catalog/backlog mismatch")
    artifact_rights.POLICY_PATH = base / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = base / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = base / "docs/research/artifact-acquisition-backlog.jsonl"
    return base

def parse_restock(output):
    match = re.search(r"(?ms)^  public static void restock\([^\n]+\);\n.*?(?=^  (?:public|private|protected|static) |\n\})", output)
    if not match:
        raise ValueError("restock method missing")
    body = match.group(0)
    if body.split("\n", 1)[0].count("net.minecraft.world.item.ItemStack") < 2:
        raise ValueError("expected prior and current stack parameters")
    pattern = (r"(?ms)^\s*\d+: aload_2\s*\n"
               r"\s*\d+: invokevirtual[^\n]*ItemStack\.isEmpty[^\n]*\n"
               r"\s*\d+: ifne\s+(?P<resume>\d+)\s*\n"
               r"\s*\d+: aload_1\s*\n\s*\d+: aload_2\s*\n"
               r"\s*\d+: invokestatic[^\n]*ItemStack\.isSameItemSameComponents[^\n]*\n"
               r"\s*\d+: ifne\s+(?P=resume)\s*\n"
               r"\s*\d+: return\s*\n")
    guard = re.search(pattern, body)
    if not guard:
        raise ValueError("empty/current identity guard not found")
    extract = body.find("MEStorage.extract")
    insert = body.find("MEStorage.insert")
    if extract < 0 or insert < 0 or guard.end() >= min(extract, insert):
        raise ValueError("guard not before observed storage operations")
    return {"current_empty_or_same_item_and_components_guard": True,
            "guard_precedes_observed_extract_and_insert": True}

def inspect(base):
    base = configure(base)
    catalog = [json.loads(l) for l in (ROOT / "docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines() if l]
    hits = [x for x in catalog if x.get("record_id") == RECORD_ID and x.get("sha256") == PIN]
    if len(hits) != 1:
        raise ValueError("candidate missing or ambiguous")
    row = hits[0]
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed(row, policy)
    path = base / row["path"]
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to((base / ".cache/mod-research/artifacts").resolve()):
        raise ValueError("unsafe candidate path")
    if path.stat().st_size > MAX_JAR or hashlib.sha256(path.read_bytes()).hexdigest() != PIN:
        raise ValueError("candidate hash or size mismatch")
    result = subprocess.run(["javap", "-c", "-p", "-classpath", str(path), CLASS],
                            capture_output=True, text=True, encoding="utf8", errors="replace",
                            timeout=30, check=True)
    anchors = parse_restock(result.stdout)
    if artifact_rights.load_current_policy() != policy or hashlib.sha256(path.read_bytes()).hexdigest() != PIN:
        raise ValueError("policy or candidate changed")
    return {"version": row["version"], "sha256": PIN, "source_url": row["source_url"], "anchors": anchors,
            "scope": "Exact unselected candidate and inspected restock method only; caller, effective runtime and source ancestry unverified."}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root", default="C:/EoG")
    p.add_argument("--check", action="store_true", required=True)
    args = p.parse_args()
    print(json.dumps(inspect(args.input_root), sort_keys=True))
    print("PASS: restock guard anchors only")

if __name__ == "__main__":
    main()
