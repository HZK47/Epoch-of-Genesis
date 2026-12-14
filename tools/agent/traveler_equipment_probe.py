"""Inspect exact backpack integration lookup bytecode without executing mod code."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights, jar_audit

SHA = "33aaf272a8227b42d32d7ff8cceaf96cef1ea74381507f3ff484a8276d66c299"
RECORD = "manifest:000982"
REPORT = ROOT / "docs/research/traveler-equipment-evidence.json"
CLASSES = ("com.tiviacz.travelersbackpack.TravelersBackpack", "com.tiviacz.travelersbackpack.capability.AttachmentUtils")


def method(text, name):
    pattern = r"(?ms)^  (?:public|private|protected)[^\n]* " + re.escape(name) + r"\([^\n]*\);\s*\n(.*?)(?=^  (?:public|private|protected|static)\b|\Z)"
    matches = re.findall(pattern, text)
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous method: " + name)
    return matches[0]


def in_order(text, tokens):
    position = 0
    for token in tokens:
        found = text.find(token, position)
        if found < 0:
            raise ValueError("Missing or reordered bytecode anchor: " + token)
        position = found + len(token)


def flags(main, attachment):
    for name, loaded in (("enableCurios", "curiosLoaded"), ("enableAccessories", "accessoriesLoaded")):
        in_order(method(main, name), (loaded, "ifeq", "backSlotIntegration", "BooleanValue.get:", "booleanValue:", "ifeq", "iconst_1", "ireturn"))
    in_order(method(main, "enableIntegration"), ("serverSpec:", "ModConfigSpec.isLoaded:", "enableCurios:", "enableAccessories:", "ireturn"))
    in_order(method(attachment, "getWearingBackpack"), ("enableIntegration:", "enableCurios:", "CuriosApi.getCuriosInventory:", "findFirstCurio:", "SlotResult.stack:", "areturn", "enableAccessories:", "AccessoriesCapability.getOptionally:", "getFirstEquipped:", "SlotEntryReference.stack:", "areturn", "ItemStack.EMPTY:", "areturn", "getAttachment:", "ITravelersBackpack.getBackpack:", "areturn"))
    return {"both_optional_gates_use_shared_back_slot_config": True, "integration_checks_server_spec_loaded": True, "curios_matching_lookup_precedes_accessories_fallback": True, "internal_attachment_path_when_integration_disabled": True}


def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").exists():
        raise ValueError("Input must contain the project checkout")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    path = (root / ".cache/mod-research/artifacts" / ("manifest-000982--" + SHA + ".jar")).resolve(strict=True)
    if not path.is_relative_to(root) or path.stat().st_size > 4_000_000:
        raise ValueError("Candidate path or size invalid")
    def check_hash():
        with path.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != SHA:
                raise ValueError("Candidate SHA-256 mismatch")
    check_hash()
    with zipfile.ZipFile(path) as z:
        jar_audit.validate_entries(z.infolist())
        hashes = {}
        for name in CLASSES:
            raw = jar_audit.read_limited(z, z.getinfo(name.replace(".", "/") + ".class"), 150000)
            hashes[name] = hashlib.sha256(raw).hexdigest()
    outputs = []
    for name in CLASSES:
        try:
            proc = subprocess.run(["javap", "-c", "-p", "-classpath", str(path), name], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("javap timed out") from exc
        if proc.returncode or len(proc.stdout) > 1048576:
            raise ValueError("javap failed or output exceeded bounds")
        outputs.append(proc.stdout)
    check_hash()
    return {"schema": "eog-traveler-equipment/v1", "record_id": RECORD, "version": "1.21.1-10.1.42", "artifact_sha256": SHA, "class_sha256": hashes, "flags": flags(*outputs), "limits": ["Static bytecode of one unselected candidate; no game or mod code executed.", "Actual mod discovery, configuration, mirrored inventories, equipment persistence and runtime interactions remain unverified.", "Lookup order does not establish data loss, duplication, or conflicts."]}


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
        print("PASS: exact Traveler equipment lookup evidence")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
