"""Inspect exact KubeJS pack-insertion bytecode; never load or execute mod classes."""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights
import jar_audit

RECORD = "manifest:000082"
SHA = "79353b9da7cfbb9e627aa4e5eb8d4cef78bb7b67124bad4b1bb03bcb6c6fb8bd"
JAR = ROOT / (".cache/mod-research/artifacts/manifest-000082--" + SHA + ".jar")
OUTPUT = ROOT / "docs/research/kubejs-pack-order-evidence.json"
CLASSES = ("dev.latvian.mods.kubejs.server.ServerScriptManager", "dev.latvian.mods.kubejs.script.data.KubeFileResourcePack")


def body(text, signature):
    matches = list(re.finditer(r"(?m)^  (?:public|private|protected).*" + re.escape(signature) + r".*;\s*$", text))
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous method: " + signature)
    start = matches[0].end()
    end = re.search(r"(?m)^  (?:public|private|protected)\b|^}\s*$", text[start:])
    return text[start:start + end.start()] if end else text[start:]


def require_order(text, tokens):
    offset = 0
    for token in tokens:
        found = text.find(token, offset)
        if found < 0:
            raise ValueError("Bytecode sequence changed or missing: " + token)
        offset = found + len(token)


def verify_disassembly(manager, resources):
    m = body(manager, "createPackResources(")
    require_order(m, ("KubeFileResourcePack.findBeforeModsIndex:", "istore_3", "KubeFileResourcePack.findAfterModsIndex:", "istore        4", "iload_3", "GeneratedDataStage.BEFORE_MODS:", "ArrayList.add:(ILjava/lang/Object;)V", "iload         4", "internalDataPack:", "ArrayList.add:(ILjava/lang/Object;)V", "iload         4", "iconst_1", "registriesDataPack:", "ArrayList.add:(ILjava/lang/Object;)V", "iload         4", "iconst_2", "GeneratedDataStage.AFTER_MODS:", "ArrayList.add:(ILjava/lang/Object;)V", "iload         4", "iconst_3", "ArrayList.addAll:(ILjava/util/Collection;)Z"))
    tail = m[m.index("istore        4") + len("istore        4"):]
    if re.search(r"(?m)^\s*\d+:\s+(?:istore_4\b|istore\s+4\b|iinc\s+4\s*,)", tail):
        raise ValueError("After index is modified after initial calculation")
    before = body(resources, "findBeforeModsIndex(")
    after = body(resources, "findAfterModsIndex(")
    require_order(before, ("instanceof", "VanillaPackResources", "iconst_1", "iadd", "ireturn"))
    require_order(after, ("List.size:()I", "iconst_1", "isub", "instanceof", "FilePackResources", "iconst_1", "iadd", "ireturn", "List.size:()I", "ireturn"))
    return {"indices_calculated_before_first_insertion": True, "after_index_reused_for_later_insertions": True, "before_finder_checks_vanilla_pack": True, "after_finder_checks_file_pack_then_falls_back_to_size": True}


def synthetic_order(original, before, after):
    """Illustrate list insertion only; this does not model Minecraft discovery or precedence."""
    result = list(original)
    if not 0 <= before <= len(result) or not 0 <= after <= len(result):
        raise ValueError("Index outside original list")
    result.insert(before, "BEFORE_MODS")
    result.insert(after, "INTERNAL")
    result.insert(after + 1, "REGISTRIES")
    result.insert(after + 2, "AFTER_MODS")
    result[after + 3:after + 3] = ["FILES"]
    result.append("LAST")
    return result


def inspect(jar=JAR, expected=SHA, javap=None):
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": expected}, artifact_rights.load_current_policy())
    jar = jar_audit.local_path(jar)
    with jar.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Candidate JAR SHA-256 mismatch")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            jar_audit.validate_entries(archive.infolist())
            class_hashes = {}
            for name in CLASSES:
                item = archive.getinfo(name.replace(".", "/") + ".class")
                class_hashes[name] = hashlib.sha256(jar_audit.read_limited(archive, item, jar_audit.MAX_CLASS)).hexdigest()
    executable = javap or shutil.which("javap")
    if not executable:
        raise ValueError("javap unavailable; activate project toolchain")
    outputs = []
    for name in CLASSES:
        try:
            process = subprocess.run([str(executable), "-c", "-p", "-classpath", str(jar), name], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("javap timed out") from exc
        if process.returncode or len(process.stdout) > 2 * 1024 * 1024:
            raise ValueError("javap failed or exceeded output limit")
        outputs.append(process.stdout)
    with jar.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Candidate JAR changed during inspection")
    flags = verify_disassembly(*outputs)
    example = synthetic_order(["VANILLA", "MOD_A", "MOD_B"], 1, 3)
    return {"schema": "eog-kubejs-pack-order/v1", "record_id": RECORD, "version": "2101.7.2-build.381", "artifact_sha256": expected, "class_sha256": class_hashes, "flags": flags, "synthetic_original": ["VANILLA", "MOD_A", "MOD_B"], "synthetic_before_index": 1, "synthetic_after_index": 3, "synthetic_result": example, "limits": ["Static disassembly and synthetic list insertion only; no mod code or game was executed.", "Actual pack classes, discovery order, resource priority and runtime behavior are unverified.", "Candidate is not an owner selection. Rights holds and ordinary archive validation still apply."]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = p.parse_args()
    try:
        result = inspect()
        if args.write:
            OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(OUTPUT.read_text(encoding="utf-8")) != result:
            raise ValueError("Saved evidence differs")
        print("PASS: pinned KubeJS pack-insertion evidence")
        return 0
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
        print("ERROR:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
