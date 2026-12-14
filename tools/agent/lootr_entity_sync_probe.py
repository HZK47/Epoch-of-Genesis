"""Bounded static inspection of the exact Lootr entity refresh/decay candidate."""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights
import jar_audit

RECORD = "manifest:000711"
SHA = "5c74de4709d1c13b25880fdd241a89d5d9f331346d20edc76f80ccd4d99dc66c"
JAR = ROOT / (".cache/mod-research/artifacts/manifest-000711--" + SHA + ".jar")
OUTPUT = ROOT / "docs/research/lootr-entity-sync-evidence.json"
CLASSES = ("noobanidus.mods.lootr.common.api.data.SimpleLootrEntityInstance", "noobanidus.mods.lootr.common.entity.LootrChestMinecartEntity")


def method(text, name):
    found = list(re.finditer(r"(?m)^  (?:public|private|protected).*" + re.escape(name) + r"\(.*;\s*$", text))
    if len(found) != 1:
        raise ValueError("Missing or ambiguous method: " + name)
    start = found[0].end()
    end = re.search(r"(?m)^  (?:public|private|protected)\b|^}\s*$", text[start:])
    return text[start:start + end.start()] if end else text[start:]


def ordered(text, tokens):
    position = 0
    for token in tokens:
        position = text.find(token, position)
        if position < 0:
            raise ValueError("Missing or reordered bytecode token: " + token)
        position += len(token)


def verify_disassembly(instance, minecart):
    for name, field in (("setClientRefreshing", "refreshing"), ("setClientDecaying", "decaying")):
        ordered(method(instance, name), ("entityInstance:", "Entity.getEntityData:", "Field " + field + ":", "SynchedEntityData.set:"))
        ordered(method(minecart, name), ("SimpleLootrEntityInstance." + name + ":", "setChanged:()V"))
    load = method(instance, "loadAdditional")
    for field in ("LootrClientRefreshing", "LootrClientDecaying"):
        if load.count("String " + field) != 2:
            raise ValueError("Expected distinct existence check and read for " + field)
    if load.count("CompoundTag.contains:") != 2 or load.count("CompoundTag.getBoolean:") != 2 or load.count("SynchedEntityData.set:") != 2:
        raise ValueError("Expected guarded flag loads")
    ordered(load, ("String LootrClientDecaying", "CompoundTag.contains:", "Field decaying:", "String LootrClientDecaying", "CompoundTag.getBoolean:", "SynchedEntityData.set:", "String LootrClientRefreshing", "CompoundTag.contains:", "Field refreshing:", "String LootrClientRefreshing", "CompoundTag.getBoolean:", "SynchedEntityData.set:"))
    save = method(instance, "saveAdditional")
    for field in ("LootrClientRefreshing", "LootrClientDecaying"):
        if save.count("String " + field) != 1:
            raise ValueError("Expected one saved flag for " + field)
    if save.count("CompoundTag.putBoolean:") != 2 or save.count("SynchedEntityData.get:") != 2:
        raise ValueError("Expected two synced flag writes")
    ordered(save, ("String LootrClientRefreshing", "Field refreshing:", "SynchedEntityData.get:", "CompoundTag.putBoolean:", "String LootrClientDecaying", "Field decaying:", "SynchedEntityData.get:", "CompoundTag.putBoolean:"))
    setup = method(minecart, "defineSynchedData")
    if any(x not in setup for x in ("Field REFRESHING:", "Field DECAYING:")) or setup.count("SynchedEntityData$Builder.define:") != 2:
        raise ValueError("Expected both minecart data accessors")
    return {"instance_setters_update_synced_data": True, "instance_loads_both_flags_when_present": True, "instance_saves_both_flags": True, "minecart_defines_both_flags_and_marks_changes": True}


def inspect(jar=JAR, expected=SHA, javap=None):
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": expected}, artifact_rights.load_current_policy())
    jar = jar_audit.local_path(jar)
    with jar.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Candidate JAR SHA-256 mismatch")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            jar_audit.validate_entries(archive.infolist())
            hashes = {}
            for name in CLASSES:
                member = archive.getinfo(name.replace(".", "/") + ".class")
                hashes[name] = hashlib.sha256(jar_audit.read_limited(archive, member, jar_audit.MAX_CLASS)).hexdigest()
    executable = javap or shutil.which("javap")
    if not executable:
        raise ValueError("javap unavailable; activate project toolchain")
    output = []
    for name in CLASSES:
        try:
            result = subprocess.run([str(executable), "-c", "-p", "-classpath", str(jar), name], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("javap timed out") from exc
        if result.returncode or len(result.stdout) > 2 * 1024 * 1024:
            raise ValueError("javap failed or exceeded output limit")
        output.append(result.stdout)
    with jar.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Candidate changed during inspection")
    return {"schema": "eog-lootr-entity-sync/v1", "record_id": RECORD, "version": "1.21.1-1.11.38.127", "artifact_sha256": expected, "class_sha256": hashes, "flags": verify_disassembly(*output), "limits": ["Exact unselected candidate and static method patterns only; no mod or game code executed.", "Observed saved and synced flags do not prove actual network delivery, loot inventory integrity, refresh scheduling or save migration.", "The creator source change and binary are not established as byte-for-byte equivalent."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        result = inspect()
        if args.write:
            OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(OUTPUT.read_text(encoding="utf-8")) != result:
            raise ValueError("Saved evidence differs")
        print("PASS: exact Lootr entity sync static evidence")
        return 0
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
        print("ERROR:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
