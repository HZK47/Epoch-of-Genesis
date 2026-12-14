"""Inspect exact storage controller bytecode without executing mod code."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights, jar_audit

SHA = "407fef5c4869cc81341a03dd80dfd6c128e048c965e215eda4a9cfce4c360910"
RECORD = "manifest:000136"
REPORT = ROOT / "docs/research/functional-controller-evidence.json"
CLASSES = ("com.buuz135.functionalstorage.inventory.ControllerInventoryHandler",)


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


def flags(main):
    select = method(main, "selectorForSlot")
    insert = method(main, "insertItem")
    extract = method(main, "extractItem")
    in_order(select, ("iflt", "arraylength", "if_icmpge", "aaload", "aconst_null", "areturn"))
    in_order(insert, ("selectorForSlot:", "astore", "HandlerSlotSelector.handler:", "java/util/List.contains:", "ifne", "invalidateSlots:", "ItemStack.EMPTY:", "areturn", "aconst_null", "if_acmpeq", "HandlerSlotSelector.insertItem:"))
    prefix = insert[:insert.index("HandlerSlotSelector.handler:")]
    if any(op in prefix for op in ("ifnull", "ifnonnull", "if_acmpeq", "if_acmpne")):
        raise ValueError("Unexpected null branch before selector dereference")
    in_order(extract, ("selectorForSlot:", "aconst_null", "if_acmpne", "ItemStack.EMPTY:", "areturn", "HandlerSlotSelector.handler:"))
    return {"out_of_range_selector_can_be_null": True, "insert_dereferences_before_null_comparison": True, "absent_handler_returns_empty_before_insertion": True, "extract_checks_null_before_dereference": True}


def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").exists():
        raise ValueError("Input must contain the project checkout")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    path = (root / ".cache/mod-research/artifacts" / ("manifest-000136--" + SHA + ".jar")).resolve(strict=True)
    if not path.is_relative_to(root) or path.stat().st_size > 20_000_000:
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
            raw = jar_audit.read_limited(z, z.getinfo(name.replace(".", "/") + ".class"), 300000)
            hashes[name] = hashlib.sha256(raw).hexdigest()
    if hashes[CLASSES[0]] != "fbbebe944ce2c59d0dc1a233204ad468c1d2c2536167702e689a9bc52b7c8aa9":
        raise ValueError("Candidate class SHA-256 mismatch")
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
    return {"schema": "eog-functional-controller/v1", "record_id": RECORD, "version": "1.21-1.5.7", "artifact_sha256": SHA, "class_sha256": hashes, "flags": flags(*outputs), "contract_source": "https://lexxie.dev/neoforge/1.21.1/net/neoforged/neoforge/items/IItemHandler.html", "limits": ["Static bytecode of one unselected candidate; no game or mod code executed.", "The branches do not prove runtime reachability, actual item loss, crash, caller behavior, configuration, or selected pack versions.", "An empty insertion remainder means acceptance under the documented handler contract; stale-handler return does not itself demonstrate removed items."]}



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
        print("PASS: exact Functional Storage controller evidence")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
