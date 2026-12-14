"""Reproduce exact Functional Storage empty-drawer bytecode observations."""
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights, jar_audit

RECORD = "manifest:000136"
SHA = "407fef5c4869cc81341a03dd80dfd6c128e048c965e215eda4a9cfce4c360910"
CLASSES = {
    "inventory": "com.buuz135.functionalstorage.inventory.BigInventoryHandler",
    "tile": "com.buuz135.functionalstorage.block.tile.ControllableDrawerTile",
}
REPORT = ROOT / "docs/research/functional-empty-drawer-evidence.json"

def method(text, signature):
    pattern = r"(?ms)^  (?:public|private|protected)[^\n]* " + re.escape(signature) + r";\s*\n(.*?)(?=^  (?:public|private|protected|static)\b|\Z)"
    found = re.findall(pattern, text)
    if len(found) != 1:
        raise ValueError("Missing or ambiguous method: " + signature)
    return found[0]

def verify(disassemblies):
    inventory = disassemblies["inventory"]
    insert = method(inventory, "insertItem(int, net.minecraft.world.item.ItemStack, boolean)")
    descriptor = "getSlotLimit:(ILnet/minecraft/world/item/ItemStack;)I"
    if insert.count(descriptor) < 2:
        raise ValueError("Two stack-aware insertion limit calls not found")
    limit = method(inventory, "getSlotLimit(int, net.minecraft.world.item.ItemStack)")
    if not all(s in limit for s in ("ItemStack.getMaxStackSize:()I", "double 64.0d", "java/lang/Math.floor:(D)D")):
        raise ValueError("Incoming stack-size limit anchors missing")
    invalidate = method(disassemblies["tile"], "invalidateCapabilities()")
    if not re.search(r"ActiveTile.invalidateCapabilities:[\s\S]*Level.isClientSide:[\s\S]*StorageControllerTile.getConnectedDrawers:[\s\S]*ConnectedDrawers.rebuild:", invalidate):
        raise ValueError("Capability invalidation and rebuild anchors missing")
    return {"insert_calls_stack_aware_slot_limit_twice": True,
            "stack_aware_limit_uses_incoming_max_stack_size": True,
            "invalidate_capabilities_contains_server_controller_rebuild": True}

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
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    directory = (root / ".cache/mod-research/artifacts").resolve(strict=True)
    path = (directory / ("manifest-000136--" + SHA + ".jar")).resolve(strict=True)
    if not directory.is_relative_to(root) or not path.is_relative_to(directory) or path.stat().st_size > 50000000:
        raise ValueError("Invalid candidate path or size")
    if digest(path) != SHA:
        raise ValueError("Candidate digest mismatch")
    hashes = {}
    with zipfile.ZipFile(path) as archive:
        jar_audit.validate_entries(archive.infolist())
        for key, name in CLASSES.items():
            raw = jar_audit.read_limited(archive, archive.getinfo(name.replace(".", "/") + ".class"), 1000000)
            hashes[key] = hashlib.sha256(raw).hexdigest()
    disassemblies = {}
    for key, name in CLASSES.items():
        proc = subprocess.run(["javap", "-c", "-p", "-classpath", str(path), name], capture_output=True, text=True, encoding="utf8", errors="replace", timeout=30)
        if proc.returncode or len(proc.stdout) > 2000000:
            raise ValueError("javap failed or exceeded output limit")
        disassemblies[key] = proc.stdout
    flags = verify(disassemblies)
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    if digest(path) != SHA:
        raise ValueError("Candidate changed during inspection")
    return {"schema": "eog-functional-empty-drawer/v1", "record_id": RECORD,
            "candidate_version": "1.21-1.5.7", "candidate_sha256": SHA,
            "class_sha256": hashes, "flags": flags,
            "limits": ["Unselected candidate; no Minecraft or mod code executed.",
                       "Static anchors resemble specific upstream changes but do not independently establish source ancestry.",
                       "Reachability, network synchronization, save state and runtime conservation are untested."]}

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
        print("PASS: Functional Storage candidate bytecode anchors")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1
if __name__ == "__main__":
    raise SystemExit(main())
