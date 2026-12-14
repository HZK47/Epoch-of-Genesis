"""Bounded static inspection of the exact Sophisticated Core void-upgrade candidate."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import threading
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SHA = "cdaa3d6e62ed490c3ae8ec517cb4f1cd194d2d5b2bdb0e1cfc9c7ae69a027688"
CLASS_SHA = "4f293a87511c652c9fbd92ed71181c91cc969dc40992c8c938bc30582968289f"
CLASS = "net.p3pp3rf1y.sophisticatedcore.upgrades.voiding.VoidUpgradeWrapper"
REPORT = ROOT / "docs/research/sophisticated-void-static-evidence.json"
MAX_JAVAP_OUTPUT = 262144


def disassemble(artifact):
    """Read a bounded javap stream and kill the process on timeout or overflow."""
    proc = subprocess.Popen(["javap", "-classpath", str(artifact), "-p", "-c", CLASS],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = bytearray()
    overflow = threading.Event()
    read_error = []

    def consume():
        try:
            while True:
                block = proc.stdout.read(8192)
                if not block:
                    break
                if len(output) + len(block) > MAX_JAVAP_OUTPUT:
                    overflow.set()
                    try:
                        proc.kill()
                    except OSError:
                        pass
                    break
                output.extend(block)
        except OSError as exc:
            read_error.append(str(exc))

    thread = threading.Thread(target=consume, daemon=True)
    thread.start()
    try:
        proc.wait(timeout=30)
        thread.join(timeout=5)
        if thread.is_alive() or overflow.is_set() or read_error:
            raise ValueError("javap output exceeded limits or could not be read")
        if proc.returncode != 0:
            raise ValueError("javap failed with exit code " + str(proc.returncode))
        return bytes(output).decode("utf-8")
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        if not thread.is_alive():
            proc.stdout.close()


def inspect(input_root):
    input_root = input_root.resolve(strict=True)
    if not ROOT.is_relative_to(input_root) or not (input_root / ".git").is_dir():
        raise ValueError("Input must be the containing project checkout")
    sys.path.insert(0, str(input_root / "tools/agent"))
    import artifact_rights
    import jar_audit
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id": "manifest:000142", "sha256": SHA}, policy)
    artifact = (input_root / ".cache/mod-research/artifacts" / ("manifest-000142--" + SHA + ".jar")).resolve(strict=True)
    if not artifact.is_relative_to(input_root) or artifact.stat().st_size != 1882482:
        raise ValueError("Unexpected artifact path or size")
    def verify_hash():
        with artifact.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != SHA:
                raise ValueError("Artifact digest mismatch")
    verify_hash()
    with zipfile.ZipFile(artifact) as jar:
        infos = jar.infolist()
        jar_audit.validate_entries(infos)
        item = jar.getinfo(CLASS.replace(".", "/") + ".class")
        if item.file_size > 100000 or hashlib.sha256(jar_audit.read_limited(jar, item, 100000)).hexdigest() != CLASS_SHA:
            raise ValueError("Unexpected target class")
    output = disassemble(artifact).replace("\r\n", "\n")
    verify_hash()
    chunks = output.split("\n\n")
    def method(name, extra=""):
        found = [x for x in chunks if name in x.split("\n", 1)[0] and extra in x.split("\n", 1)[0]]
        if len(found) != 1:
            raise ValueError("Expected one matching method: " + name)
        return found[0]
    before = method("onBeforeInsert(", ", int,")
    match = method("hasSlotOverflowMatch(")
    contains = method("hasOverflowMatch(")
    compare = method("stacksMatchForOverflow(")
    legacy = method("setFromLegacyComponent(")
    checks = {
        "empty_slot_branch": all(x in before for x in ("VoidType.SLOT_OVERFLOW", "getStackInSlot", "isEmpty", "matchesFilter", "hasSlotOverflowMatch", "ItemStack.EMPTY")),
        "overflow_uses_full_and_partial": all(x in match for x in ("shouldMatchDurability", "shouldMatchComponents", "getFullStacks", "getPartialStacks", "hasOverflowMatch")),
        "both_sets_iterated": contains.count("java/util/Set.iterator") == 2 and contains.count("Predicate.test") == 2,
        "matching_checks_components_conditionally": all(x in compare for x in ("ItemStack.getItem", "shouldMatchDurability", "getDamageValue", "shouldMatchComponents", "areItemStackComponentsEqualIgnoreDurability")),
        "legacy_void_type_migration": all(x in legacy for x in ("LEGACY_SHOULD_VOID_OVERFLOW", "VOID_TYPE", "VoidType.ALWAYS", "VoidType.SLOT_OVERFLOW", "ItemStack.remove", "save:()V")),
    }
    if not all(checks.values()):
        raise ValueError("Unexpected static method structure: " + repr(checks))
    return {"schema": "eog-sophisticated-void-static/v1", "record_id": "manifest:000142", "provider_version": "1.21.1-1.5.49.2524", "sha256": SHA, "class_sha256": CLASS_SHA, "checks": checks,
            "probe_sha256_lf": hashlib.sha256(Path(__file__).read_bytes().replace(b"\r\n", b"\n")).hexdigest(),
            "limits": ["Exact unselected JAR, static bytecode only; no game or mod code executed.", "Pattern checks do not establish behavior for a specific runtime, modpack, filter configuration or item.", "Source-to-binary provenance and full data-migration behavior are not established."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, default=ROOT)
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
        print("PASS: exact Sophisticated Core void-upgrade static evidence")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.SubprocessError) as exc:
        print("FAIL: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
