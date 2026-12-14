"""Check ReFoxed sorter candidate's bounded static conservation anchors."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights

RID = "manifest:000853"
SHA = "1a3b54d390c784daab0548fdf0273a1a88c8259e0d6b236630546d24f869fc95"
CLASSES = ("invtweaks.util.Sorting", "invtweaks.util.QuickStack", "invtweaks.util.Utils", "invtweaks.util.ThrowAll")

def method(output, name):
    pattern = r"^  (?:public|private|protected|static)[^\n]*\b" + re.escape(name) + r"\([^\n]*\);\n(.*?)(?=^  (?:public|private|protected|static) |^\})"
    matches = re.findall(pattern, output, re.M | re.S)
    if len(matches) != 1:
        raise ValueError("method boundary missing or ambiguous: " + name)
    return matches[0]

def evaluate(outputs):
    sorting = method(outputs[0], "inventorySortServer")
    quick = method(outputs[1], "execute")
    restore = method(outputs[2], "restoreIfChanged")
    throw = method(outputs[3], "execute")
    for body, anchors in ((sorting, ("nextAcceptingSlot", "Slot.getMaxStackSize", "Utils.restoreIfChanged")),
                          (quick, ("Utils.restoreIfChanged",)),
                          (restore, ("totals", "Slot.set")),
                          (throw, ("ClickType.THROW",))):
        for anchor in anchors:
            if anchor not in body:
                raise ValueError("anchor missing: " + anchor)
    if "restoreIfChanged" in throw:
        raise ValueError("throw body changed; inspect again")
    return {"server_container_sort_calls_restore": True, "quick_stack_calls_restore": True,
            "restore_calls_totals_and_slot_set": True, "throw_body_uses_throw_clicks": True,
            "throw_body_has_no_direct_restore_call": True,
            "scope": "Exact static method bodies only; no claim about indirect paths, effective client/server behavior, nested-backpack persistence or runtime conservation."}

def canonical(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest()

def inspect(base):
    base = Path(base).resolve(strict=True)
    if not ROOT.is_relative_to(base) or not (base / ".git").exists():
        raise ValueError("input root must contain this worktree")
    for name in ("artifact-rights-hold.json", "artifact-catalog.jsonl", "artifact-acquisition-backlog.jsonl"):
        if canonical(ROOT / "docs/research" / name) != canonical(base / "docs/research" / name):
            raise ValueError("worktree and input root metadata differ")
    artifact_rights.POLICY_PATH = base / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = base / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = base / "docs/research/artifact-acquisition-backlog.jsonl"
    rows = [json.loads(x) for x in artifact_rights.CATALOG_PATH.read_text(encoding="utf8").splitlines() if x]
    matches = [x for x in rows if x.get("record_id") == RID and x.get("sha256") == SHA]
    if len(matches) != 1:
        raise ValueError("candidate identity missing or ambiguous")
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id": RID, "sha256": SHA}, policy)
    path = base / matches[0]["path"]
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to((base / ".cache/mod-research/artifacts").resolve()):
        raise ValueError("unsafe artifact path")
    if path.stat().st_size > 1_000_000 or hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("candidate size or hash mismatch")
    javap = shutil.which("javap")
    if not javap:
        raise ValueError("javap unavailable")
    outputs = []
    for cls in CLASSES:
        if artifact_rights.load_current_policy() != policy:
            raise ValueError("rights policy changed")
        result = subprocess.run([javap, "-classpath", str(path), "-c", "-p", cls], capture_output=True, text=True, encoding="utf8", errors="replace", timeout=20)
        if result.returncode:
            raise ValueError("javap failed for " + cls)
        outputs.append(result.stdout)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA or artifact_rights.load_current_policy() != policy:
        raise ValueError("candidate or policy changed")
    return evaluate(outputs)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root", default="C:/EoG")
    p.add_argument("--check", required=True, action="store_true")
    args = p.parse_args()
    print(json.dumps(inspect(args.input_root), sort_keys=True))
    print("PASS: exact static anchors only; no mod execution")
