"""Inspect Feature Recycler and three biome candidates without running mod code."""
from __future__ import annotations
import argparse
import collections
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

RECYCLER = ("manifest:000764", "edf55b1da56b8d72522912b51ee5fe59ec64bed4b67a48cafe8c9473907867cd")
BIOMES = (
    ("manifest:000173", "5f3c8d752c2e0464eca8c9527d8ffe498129fd37a2fe86a266b64c98371763b1"),
    ("manifest:001243", "e6e59b6a226a9d2b44c9806f4cca1ea2697f33b6bb8df89362c62e2239685b2a"),
    ("manifest:001244", "e7f2edd7bab869c2e566b1b251ea54c6b95834205276bf3a302859d72d9d0c9b"),
)
CLASS = "dev.corgitaco.featurerecycler.FeatureRecycler"
MIXIN = "dev.corgitaco.featurerecycler.mixin.FeatureSorterMixin"
CLASS_HASHES = {
    CLASS: "a6e8199dd02294a638466ec9a6ff6ae4b9e55779d5ba3923dd71923183e9c1d0",
    MIXIN: "0dc89963a26217a6dbd0c3ed9f58da65d63e28cafae992f66f5ec238e01c0365",
}
OUT = ROOT / "docs/research/feature-recycler-biome-evidence.json"
BIOME_PATH = re.compile(r"data/[^/]+/worldgen/biome/.+\.json")


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require_in_order(text, tokens):
    pos = 0
    for token in tokens:
        pos = text.find(token, pos)
        if pos < 0:
            raise ValueError("Missing or reordered bytecode anchor: " + token)
        pos += len(token)


def check_disassembly(text, annotations):
    # The exact hash and bytecode offsets bind the condition to this candidate.
    # Local 9 is the current biome index, local 19 the previous index.
    require_in_order(text, (
        "GenerationStep$Decoration.values:", "arraylength", "List.add:",
        "List.size:", "List.get:", "List.get:", "Map.put:",
        "214: iconst_0", "215: istore        9",
        "333: iconst_0", "334: istore        19",
        "336: iload         19", "338: iload         9", "340: iconst_1",
        "341: isub", "342: if_icmpge", "481: iinc          19, 1",
        "List.set:", "List.set:",
    ))
    require_in_order(annotations, (
        "FeatureRecycler.recycle:", "CallbackInfoReturnable.setReturnValue:",
        'method=["buildFeaturesPerStep', 'value="HEAD"', "cancellable=true",
    ))
    return {
        "maps_sized_from_decoration_values": True,
        "previous_biome_loop_is_strictly_less_than_current_minus_one": True,
        "mixin_declares_cancellable_head_injection": True,
        "mixin_handler_passes_recycler_result_to_callback": True,
    }


def checked_jar(root, identity, policy):
    record, expected = identity
    artifact_rights.assert_allowed({"record_id": record, "sha256": expected}, policy)
    path = (root / ".cache/mod-research/artifacts" /
            (record.replace(":", "-") + "--" + expected + ".jar")).resolve(strict=True)
    if not path.is_relative_to(root) or path.stat().st_size > 40_000_000:
        raise ValueError("Candidate path or size invalid")
    if sha(path) != expected:
        raise ValueError("Candidate SHA-256 mismatch: " + record)
    return path


def biome_counts(z):
    infos = sorted((i for i in z.infolist() if BIOME_PATH.fullmatch(i.filename)),
                   key=lambda i: i.filename)
    if not infos or len(infos) > 2000:
        raise ValueError("Unexpected biome JSON count")
    lengths = collections.Counter()
    total_bytes = 0
    for info in infos:
        total_bytes += info.file_size
        if total_bytes > 32_000_000:
            raise ValueError("Biome JSON byte budget exceeded")
        obj = json.loads(jar_audit.read_limited(z, info, 1_048_576))
        features = obj.get("features")
        if not isinstance(features, list) or any(not isinstance(x, list) for x in features):
            raise ValueError("Unexpected biome features structure: " + info.filename)
        lengths[len(features)] += 1
    return {"biome_json_count": len(infos), "stage_list_lengths": dict(sorted(lengths.items()))}


def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").exists():
        raise ValueError("Input must contain the project checkout")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    policy = artifact_rights.load_current_policy()
    candidate = checked_jar(root, RECYCLER, policy)
    with zipfile.ZipFile(candidate) as z:
        jar_audit.validate_entries(z.infolist())
        for cls, expected in CLASS_HASHES.items():
            data = jar_audit.read_limited(z, z.getinfo(cls.replace(".", "/") + ".class"), 300000)
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError("Class hash mismatch: " + cls)
        cfg = json.loads(jar_audit.read_limited(z, z.getinfo("featurerecycler-common.mixins.json"), 65536))
        if cfg.get("required") is not True or "FeatureSorterMixin" not in cfg.get("mixins", []):
            raise ValueError("Unexpected mixin declaration")
    javap = shutil.which("javap")
    if not javap:
        raise ValueError("Activate project Java 21 toolchain first")
    texts = []
    for opts, cls in [(("-c", "-p"), CLASS), (("-v", "-p"), MIXIN)]:
        try:
            p = subprocess.run([javap, *opts, "-classpath", str(candidate), cls],
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=30)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("javap timed out") from exc
        if p.returncode or len(p.stdout) > 1_000_000:
            raise ValueError("javap failed or exceeded output limit")
        texts.append(p.stdout)
    flags = check_disassembly(*texts)
    if sha(candidate) != RECYCLER[1]:
        raise ValueError("Recycler changed during inspection")
    counts = {}
    for identity in BIOMES:
        path = checked_jar(root, identity, policy)
        with zipfile.ZipFile(path) as z:
            jar_audit.validate_entries(z.infolist())
            counts[identity[0]] = {"sha256": identity[1], **biome_counts(z)}
        if sha(path) != identity[1]:
            raise ValueError("Biome candidate changed during inspection")
    # Normalize JSON keys now so saved and live reports compare exactly.
    counts = json.loads(json.dumps(counts))
    return {
        "schema": "eog-feature-recycler-biome/v1",
        "recycler_sha256": RECYCLER[1], "class_sha256": CLASS_HASHES,
        "flags": flags, "bundled_biome_counts": counts,
        "limits": [
            "Static inspection of unselected exact candidates; no mod, loader or game code executed.",
            "The loop-bound observation does not establish which biomes or feature holders occur together at runtime, or prove a worldgen defect.",
            "Counts cover only bundled biome JSON; datapacks, code, tags, modifiers and other mods can change effective runtime stages.",
            "Terralith is rights-held and was not opened; no conclusion is drawn about its contents.",
            "A cancellable injection declaration does not prove actual mixin application or any game behavior.",
        ],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root", type=Path, required=True)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    args = p.parse_args()
    try:
        report = inspect(args.input_root)
        if args.write:
            OUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(OUT.read_text(encoding="utf-8")) != report:
            raise ValueError("Recorded evidence differs")
        print("PASS: exact feature recycler and biome static evidence")
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
