"""Inspect exact Refined Storage candidate persistence paths without executing mod code."""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, subprocess, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights, jar_audit
RECORD = "manifest:000971"
SHA = "e9c758dddcdfa9c02a7370ca3f4f972a285a1e38ca434bd1fc15cb223ffa06ab"
CLASSES = {
    "com.refinedmods.refinedstorage.common.storage.StorageRepositoryImpl": "755739651d6620f02b1b443c229e27f20f1256076ad52e9f82afe9e1d8e284e3",
    "com.refinedmods.refinedstorage.common.storage.ErrorHandlingMapCodec": "8a71c651c309498ded3e40afc386d2b70a0441fae9582ce20752ebc63203f4e8",
    "com.refinedmods.refinedstorage.common.storage.AbstractDiskContainerBlockEntity": "9738d837d6e31dcef599513feae9b050a094baad60c51fe28b6b67c88115cc24",
}
OUTPUT = ROOT / "docs/research/refined-storage-persistence-evidence.json"

def method(text, prefix):
    pattern = r"(?ms)^  " + re.escape(prefix) + r"[^\n]*;\s*\n(.*?)(?=^  (?:public|private|protected|static)\b|\Z)"
    found = re.findall(pattern, text)
    if len(found) != 1: raise ValueError("Missing or ambiguous method: " + prefix)
    return found[0]

def ordered(text, *tokens):
    pos = 0
    for token in tokens:
        found = text.find(token, pos)
        if found < 0: raise ValueError("Missing or reordered bytecode anchor: " + token)
        pos = found + len(token)

def validate(repo, codec, disk):
    save = method(repo, "public net.minecraft.nbt.CompoundTag save(")
    create = method(repo, "private static com.mojang.serialization.Codec<java.util.Map<java.util.UUID, com.refinedmods.refinedstorage.common.api.storage.SerializableStorage>> createCodec(")
    decode = method(codec, "private <T> com.mojang.serialization.DataResult<java.util.Map<K, V>> safeDecode(")
    encode = method(codec, "public <T> com.mojang.serialization.DataResult<T> encode(java.util.Map<K, V>,")
    disk_save = method(disk, "public void saveAdditional(")
    disk_load = method(disk, "public void loadAdditional(")
    drops = method(disk, "public net.minecraft.core.NonNullList<net.minecraft.world.item.ItemStack> getDrops(")
    ordered(create, "ErrorHandlingMapCodec", "UUIDUtil.STRING_CODEC", "ErrorHandlingMapCodec.\"<init>\"")
    ordered(save, "Field codec:", "Field entries:", "Codec.encode:", "DataResult.getOrThrow:")
    if "Exception table:" in save: raise ValueError("Unexpected save exception handler")
    ordered(decode, "MapLike.entries:", "Stream.forEach:", "ImmutableMap.copyOf:", "DataResult.success:")
    ordered(encode, "DynamicOps.mapBuilder:", "Method encode:", "RecordBuilder.build:")
    ordered(disk_save, "String inv", "Field diskInventory:", "ContainerUtil.write:", "CompoundTag.put:")
    ordered(disk_load, "String inv", "CompoundTag.getCompound:", "Field diskInventory:", "ContainerUtil.read:")
    ordered(drops, "DiskInventory.getContainerSize:", "DiskInventory.getItem:", "NonNullList.add:")
    if "clearContent:" in drops or "removeItem:" in drops: raise ValueError("Unexpected direct removal in getDrops")
    return {"repository_encodes_entries_then_get_or_throw": True, "codec_decodes_entries_via_safe_decode": True,
            "codec_encode_delegates_map_builder": True, "disk_inventory_written_and_read_under_inv": True,
            "get_drops_reads_items_without_direct_clear_or_remove": True}

def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").exists(): raise ValueError("Input must contain the project checkout")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    path = (root / ".cache/mod-research/artifacts" / ("manifest-000971--" + SHA + ".jar")).resolve(strict=True)
    if not path.is_relative_to(root) or path.stat().st_size > 50_000_000: raise ValueError("Candidate path or size invalid")
    def check_sha():
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != SHA: raise ValueError("Candidate SHA-256 mismatch")
    check_sha()
    with zipfile.ZipFile(path) as z:
        jar_audit.validate_entries(z.infolist())
        for name, expected in CLASSES.items():
            data = jar_audit.read_limited(z, z.getinfo(name.replace(".", "/") + ".class"), jar_audit.MAX_CLASS)
            if hashlib.sha256(data).hexdigest() != expected: raise ValueError("Class SHA-256 mismatch: " + name)
    javap = shutil.which("javap")
    if not javap: raise ValueError("Activate project Java 21")
    texts = []
    for name in CLASSES:
        try: result = subprocess.run([javap, "-c", "-p", "-classpath", str(path), name], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        except subprocess.TimeoutExpired as exc: raise ValueError("javap timed out") from exc
        if result.returncode or len(result.stdout) > 2_000_000: raise ValueError("javap failed or exceeded bound")
        texts.append(result.stdout)
    check_sha()
    return {"schema": "eog-refined-storage-persistence/v1", "record_id": RECORD, "version": "2.0.9", "artifact_sha256": SHA,
            "class_sha256": CLASSES, "flags": validate(*texts), "limits": [
                "Static bytecode of one unselected NeoForge candidate only; no game, loader or mod code executed.",
                "The full codec, caller behavior, event handling and file-level recovery are not established by the direct methods.",
                "Disk drop enumeration without direct clearing does not establish duplication or its reachability.",
                "The cited external data-loss incident involved Fabric and a different mod set; EOG runtime behavior is unverified."]}

def main():
    p = argparse.ArgumentParser(description=__doc__); p.add_argument("--input-root", type=Path, required=True)
    g = p.add_mutually_exclusive_group(required=True); g.add_argument("--write", action="store_true"); g.add_argument("--check", action="store_true"); a = p.parse_args()
    try:
        result = inspect(a.input_root)
        if a.write: OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(OUTPUT.read_text(encoding="utf-8")) != result: raise ValueError("Saved evidence differs")
        print("PASS: exact Refined Storage persistence bytecode"); return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc: print("FAIL:", exc, file=sys.stderr); return 1

if __name__ == "__main__": raise SystemExit(main())