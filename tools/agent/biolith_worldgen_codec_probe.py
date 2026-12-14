"""Inspect exact Biolith codec mixins without executing any mod code."""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights
import jar_audit

RECORD = "manifest:001261"
SHA = "ded9169efb903198046cf44cf91a290ec836ed83a28e29179087eb860e0e6ce9"
PREFIX = "com.terraformersmc.biolith.impl.mixin."
CLASSES = {
    "MixinParameterRange": "f71d5f4b4c25f93c6c05d3b6b23bb35e36295d5cadf9611fa2863028f4826d1b",
    "MixinNoiseHypercube": "605c453a4fd6e4200710cb833eb0bc722a02b32a9c490c2fdbe354dfaec1322a",
}
CONFIG = "biolith.mixins.json"
CONFIG_SHA = "5c296107b9cca90b6d247cc72443bb1d9ed0128bcf3949063cb12b8e67fe4b4b"
OUT = ROOT / "docs/research/biolith-worldgen-codec-evidence.json"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require_order(text, tokens):
    offset = 0
    for token in tokens:
        found = text.find(token, offset)
        if found < 0:
            raise ValueError("Missing or reordered bytecode anchor: " + token)
        offset = found + len(token)


def validate_disassembly(parameter, offset):
    # Each output is bound to a pinned class hash before disassembly.
    require_order(parameter, (
        "biolith$relaxBiomeParameterRange(", "Code:", "fload_0", "float -4.0f",
        "java/lang/Math.min:", "fload_1", "float 4.0f", "java/lang/Math.max:",
        "Operation.call:", "RuntimeVisibleAnnotations:", "WrapOperation(",
        'method=["<clinit>()V"]', 'target="Lcom/mojang/serialization/Codec;floatRange(FF)Lcom/mojang/serialization/Codec;"',
        "ordinal=0", "RuntimeInvisibleAnnotations:",
        "Lnet/minecraft/world/level/biome/Climate$Parameter;",
    ))
    require_order(offset, (
        "biolith$relaxBiomeParameterOffset(", "Code:", "fload_0", "float 3.0f",
        "java/lang/Math.min:", "fload_1", "float 4.0f", "java/lang/Math.max:",
        "Operation.call:", "RuntimeVisibleAnnotations:", "WrapOperation(",
        'method=["lambda$static$7(', 'target="Lcom/mojang/serialization/Codec;floatRange(FF)Lcom/mojang/serialization/Codec;"',
        "ordinal=0", "RuntimeInvisibleAnnotations:",
        "Lnet/minecraft/world/level/biome/Climate$ParameterPoint;",
    ))
    return {
        "parameter_wrapper_uses_min_input_or_minus_four_and_max_input_or_four": True,
        "offset_wrapper_uses_min_input_or_three_and_max_input_or_four": True,
        "both_annotated_for_first_float_range_invocation": True,
    }


def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").exists():
        raise ValueError("Input must contain this project checkout")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    jar = (root / ".cache/mod-research/artifacts" / ("manifest-001261--" + SHA + ".jar")).resolve(strict=True)
    if not jar.is_relative_to(root) or jar.stat().st_size > 20_000_000:
        raise ValueError("Candidate path or size invalid")
    if sha(jar) != SHA:
        raise ValueError("Candidate SHA-256 mismatch")
    with zipfile.ZipFile(jar) as archive:
        jar_audit.validate_entries(archive.infolist())
        config_data = jar_audit.read_limited(archive, archive.getinfo(CONFIG), 65536)
        if hashlib.sha256(config_data).hexdigest() != CONFIG_SHA:
            raise ValueError("Mixin config SHA-256 mismatch")
        config = json.loads(config_data)
        if config.get("required") is not True or not set(CLASSES).issubset(config.get("mixins", [])):
            raise ValueError("Expected codec mixins not declared")
        for name, expected in CLASSES.items():
            member = (PREFIX + name).replace(".", "/") + ".class"
            data = jar_audit.read_limited(archive, archive.getinfo(member), jar_audit.MAX_CLASS)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("Class SHA-256 mismatch: " + name)
    javap = shutil.which("javap")
    if not javap:
        raise ValueError("Activate the project Java 21 toolchain")
    texts = []
    for name in CLASSES:
        try:
            proc = subprocess.run([javap, "-c", "-p", "-v", "-classpath", str(jar), PREFIX + name],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("javap timed out") from exc
        if proc.returncode or len(proc.stdout) > 1_000_000:
            raise ValueError("javap failed or exceeded output limit")
        texts.append(proc.stdout)
    if sha(jar) != SHA:
        raise ValueError("Candidate changed during inspection")
    return {
        "schema": "eog-biolith-worldgen-codec/v1", "record_id": RECORD, "version": "3.0.14",
        "artifact_sha256": SHA, "class_sha256": CLASSES, "config_sha256": CONFIG_SHA,
        "flags": validate_disassembly(*texts),
        "limits": [
            "Unselected exact candidate only; no game, mod or loader code executed.",
            "Mixin declarations and wrapper arithmetic do not prove transformation, effective input bounds or runtime acceptance.",
            "This does not establish the cause or fix for any EOG world-save failure, or compatibility with other selected mods.",
        ],
    }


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
            OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(OUT.read_text(encoding="utf-8")) != result:
            raise ValueError("Saved evidence differs")
        print("PASS: exact Biolith codec wrapper evidence")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
