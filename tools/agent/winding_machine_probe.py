"""Inspect exact TFMG winding-machine persistence and removal bytecode anchors."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "agent"))
import artifact_rights

RID = "manifest:000327"
SHA256 = "fc824a91cfe22e137c9014ed608ee9bf35f16490d2162b687666332c6eb3a555"
BASE = "com.drmangotea.tfmg.content.machinery.misc.winding_machine."

def method(output, name):
    pattern = r"(?ms)^  (?:public|private|protected) [^\n]*\b" + re.escape(name) + r"\([^\n]*\);\n.*?(?=^  (?:public|private|protected|static) |\n\})"
    found = re.search(pattern, output)
    if not found:
        raise ValueError("method not found: " + name)
    return found.group(0)

def anchors(block, entity):
    remove = method(block, "onRemove")
    write = method(entity, "write")
    read = method(entity, "read")
    return {
        "removal_calls_kinetic_parent_and_ibe": "HorizontalKineticBlock.onRemove" in remove and "IBE.onRemove" in remove,
        "write_serializes_inventory_and_spool": all(s in write for s in ("String Inventory", "SmartInventory.serializeNBT", "String Spool", "ItemStack.saveOptional")),
        "read_deserializes_inventory_and_spool": all(s in read for s in ("String Inventory", "SmartInventory.deserializeNBT", "String Spool", "ItemStack.parse")),
    }

def inspect():
    rows = [json.loads(l) for l in (ROOT / "docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines() if l]
    matches = [r for r in rows if r.get("record_id") == RID and r.get("sha256") == SHA256]
    if len(matches) != 1:
        raise ValueError("candidate missing or ambiguous")
    row = matches[0]
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed(row, policy)
    path = ROOT / row["path"]
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to((ROOT / ".cache/mod-research/artifacts").resolve()):
        raise ValueError("unsafe artifact path")
    if path.stat().st_size > 80_000_000 or hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("candidate hash or size mismatch")
    outputs = []
    for name in ("WindingMachineBlock", "WindingMachineBlockEntity"):
        result = subprocess.run(["javap", "-c", "-p", "-classpath", str(path), BASE + name], capture_output=True,
                                text=True, encoding="utf8", errors="replace", timeout=30, check=True)
        if len(result.stdout) > 2_000_000:
            raise ValueError("disassembly budget exceeded")
        outputs.append(result.stdout)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256 or artifact_rights.load_current_policy() != policy:
        raise ValueError("candidate or rights policy changed")
    result = anchors(*outputs)
    if not all(result.values()):
        raise ValueError("candidate anchors differ: " + repr(result))
    return {"version": row["version"], "sha256": SHA256, "source_url": row["source_url"], "anchors": result,
            "scope": "Static method bodies only; delegated removal, Carry On behavior, tag/config precedence and item conservation remain unverified."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", required=True)
    parser.parse_args()
    print(json.dumps(inspect(), sort_keys=True))
    print("PASS: winding machine candidate anchors only")

if __name__ == "__main__":
    main()
