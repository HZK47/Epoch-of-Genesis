"""Verify bounded static cutoff anchors in the exact MEGA Cells candidate."""
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights, jar_audit

RECORD = "manifest:000138"
SHA = "4a89663cc913f5bc8fd00f1a7146a2ad4b45bb4dd8bca245a445a636044d4762"
CLASS = "gripe._90.megacells.item.cell.BulkCellInventory"
REPORT = ROOT / "docs/research/mega-cutoff-evidence.json"

def method(text, signature):
    pattern = r"(?ms)^  [^\n]*" + re.escape(signature) + r";\s*\n(.*?)(?=^  [^\n]*\);\s*$|\Z)"
    found = re.findall(pattern, text)
    if len(found) != 1:
        raise ValueError("Missing or ambiguous method: " + signature)
    return found[0]

def verify(text):
    constructor = method(text, "BulkCellInventory(net.minecraft.world.item.ItemStack, appeng.api.storage.cells.ISaveProvider)")
    persist = method(text, "persist()")
    cycle = method(text, "switchCompressionCutoff(boolean)")
    if not re.search(r"ifnonnull[\s\S]*BULK_CELL_COMPRESSION_CUTOFF[\s\S]*ItemStack.remove:", constructor):
        raise ValueError("Conditional constructor cutoff removal missing")
    if not re.search(r"BULK_CELL_COMPRESSION_CUTOFF[\s\S]*ItemStack.getOrDefault:", constructor):
        raise ValueError("Constructor cutoff lookup missing")
    if "BULK_CELL_COMPRESSION_CUTOFF" in persist:
        raise ValueError("persist directly accesses cutoff component")
    if not all(s in persist for s in ("BULK_CELL_ITEM", "BULK_CELL_UNIT_COUNT", "BULK_CELL_UNIT_FACTOR", "ItemStack.remove:", "ItemStack.set:")):
        raise ValueError("persist item/count/factor anchors missing")
    if not re.search(r"BULK_CELL_COMPRESSION_CUTOFF[\s\S]*ItemStack.set:", cycle):
        raise ValueError("Explicit cutoff cycle write missing")
    return {"constructor_conditional_cutoff_removal_and_lookup": True,
            "persist_saves_item_units_without_direct_cutoff_component_access": True,
            "cycle_writes_cutoff_component": True}

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").exists():
        raise ValueError("Input must contain the project checkout")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, policy)
    directory = (root / ".cache/mod-research/artifacts").resolve(strict=True)
    path = (directory / ("manifest-000138--" + SHA + ".jar")).resolve(strict=True)
    if not directory.is_relative_to(root) or not path.is_relative_to(directory) or path.stat().st_size > 50000000:
        raise ValueError("Invalid candidate path or size")
    if digest(path) != SHA:
        raise ValueError("Candidate digest mismatch")
    with zipfile.ZipFile(path) as archive:
        jar_audit.validate_entries(archive.infolist())
        raw = jar_audit.read_limited(archive, archive.getinfo(CLASS.replace(".", "/") + ".class"), 1000000)
        class_hash = hashlib.sha256(raw).hexdigest()
    proc = subprocess.run(["javap", "-c", "-p", "-classpath", str(path), CLASS], capture_output=True, text=True, encoding="utf8", errors="replace", timeout=30)
    if proc.returncode or len(proc.stdout) > 2000000:
        raise ValueError("javap failed or exceeded output limit")
    flags = verify(proc.stdout)
    if artifact_rights.load_current_policy() != policy or digest(path) != SHA:
        raise ValueError("Candidate or policy changed during inspection")
    return {"schema": "eog-mega-cutoff/v1", "record_id": RECORD,
            "candidate_version": "4.11.0", "candidate_sha256": SHA,
            "class_sha256": class_hash, "flags": flags,
            "limits": ["Unselected candidate; no Minecraft or mod code executed.",
                       "Static anchors resemble upstream change but do not prove binary ancestry.",
                       "Filter state, persistence, AE2 interactions and runtime behavior remain untested."]}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", required=True, type=Path)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        result = inspect(args.input_root)
        if args.write:
            REPORT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf8", newline="\n")
        elif json.loads(REPORT.read_text(encoding="utf8")) != result:
            raise ValueError("Recorded evidence differs")
        print("PASS: MEGA Cells candidate cutoff anchors")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
