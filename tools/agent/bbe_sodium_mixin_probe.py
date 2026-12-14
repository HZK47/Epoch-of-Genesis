"""Compare BBE's declared Sodium Mixin target classes against pinned embedded JARs.

This reads archive metadata and class-file bytes only. It never loads or executes
a mod, resolves Mixin injection points, or establishes runtime compatibility.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import tomllib
import zipfile

import artifact_mixin_targets
import artifact_rights
import jar_audit

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "docs/research/bbe-sodium-mixin-evidence.json"
ARTIFACTS = {
    "bbe": ("manifest-001194", "24b12daf8cb88b403670976542a029414f68cc4039be0d60f77430c9a8c471d2"),
    "0.8.12": ("manifest-000093", "2f9e69ec9521e657100ef83b3bdf3f18dba6078d57f9853722d7643a577b2266"),
    "0.8.13": ("manifest-000093", "575d187b15328d7bddd8a9b1bee64333c22c14735f5780ec49eac0cd5503c08d"),
    "0.8.15": ("manifest-000093", "2cb5842101f43d21ebeaa03dc0cf3cd5c88e3893306d00431f276ddfa599bb9a"),
}
PREFIX = "net.caffeinemc.mods.sodium."
MAX_JAR = 64 * 1024 * 1024
MAX_MEMBER = 2 * 1024 * 1024


def verified_bytes(path, expected):
    with path.open("rb") as handle:
        data = handle.read(MAX_JAR + 1)
    if len(data) > MAX_JAR:
        raise ValueError("outer archive exceeds byte cap")
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("outer archive SHA-256 mismatch")
    return data


def read_archive(data):
    if len(data) > MAX_JAR:
        raise ValueError("archive exceeds byte cap")
    z = zipfile.ZipFile(io.BytesIO(data))
    try:
        jar_audit.validate_entries(z.infolist())
    except Exception:
        z.close()
        raise
    return z


def bbe_targets(data, policy=None):
    """Parse only the exact JAR's declared configs and class-level targets."""
    if len(data) > MAX_JAR: raise ValueError("archive exceeds byte cap")
    policy = policy if policy is not None else artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id": "manifest:001194", "sha256": hashlib.sha256(data).hexdigest()}, policy)
    targets = {}
    with read_archive(data) as z:
        metadata = tomllib.loads(jar_audit.read_limited(
            z, z.getinfo("META-INF/neoforge.mods.toml"), MAX_MEMBER).decode("utf-8"))
        configs = metadata.get("mixins", [])
        if not isinstance(configs, list) or len(configs) > 64:
            raise ValueError("invalid mixin config declarations")
        for declaration in configs:
            name = declaration["config"]
            raw = jar_audit.read_limited(z, z.getinfo(name), MAX_MEMBER)
            config = json.loads(raw, object_pairs_hook=artifact_mixin_targets.reject_duplicate_pairs,
                                parse_constant=artifact_mixin_targets.reject_nonfinite_constant)
            package = config["package"]
            for field in ("mixins", "client", "server"):
                members = config.get(field, [])
                if not isinstance(members, list) or len(members) > 256:
                    raise ValueError("invalid mixin member list")
                for member in members:
                    full = package + "." + member
                    resource = full.replace(".", "/") + ".class"
                    data = jar_audit.read_limited(z, z.getinfo(resource), MAX_MEMBER)
                    parsed = artifact_mixin_targets.class_targets(data)
                    if parsed["this_class"] != full.replace(".", "/"):
                        raise ValueError("mixin class name does not match declared path")
                    for target in parsed["targets"]:
                        if target["symbol"].startswith(PREFIX):
                            targets.setdefault(target["symbol"], set()).add(full)
    return {key: sorted(value) for key, value in sorted(targets.items())}


def sodium_hashes(data, version, targets, policy=None):
    """Inspect only the one declared Sodium embedded mod JAR and target members."""
    if len(data) > MAX_JAR: raise ValueError("archive exceeds byte cap")
    policy = policy if policy is not None else artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id": "manifest:000093", "sha256": hashlib.sha256(data).hexdigest()}, policy)
    nested_name = "META-INF/jarjar/net.caffeinemc.sodium-neoforge-" + version + "+mc1.21.1-mod.jar"
    with read_archive(data) as outer:
        nested = jar_audit.read_limited(outer, outer.getinfo(nested_name), MAX_JAR)
    nested_sha = hashlib.sha256(nested).hexdigest()
    artifact_rights.assert_allowed({"record_id": "manifest:000093", "sha256": nested_sha}, policy)
    with read_archive(nested) as inner:
        names = set(inner.namelist())
        result = {}
        for symbol in targets:
            name = symbol.replace(".", "/") + ".class"
            result[symbol] = (hashlib.sha256(jar_audit.read_limited(
                inner, inner.getinfo(name), MAX_MEMBER)).hexdigest() if name in names else None)
    return {"embedded_path": nested_name, "embedded_sha256": nested_sha, "targets": result}


def compare(left, right):
    if set(left) != set(right):
        raise ValueError("target sets differ")
    return {symbol: ("missing" if left[symbol] is None or right[symbol] is None
                     else "identical_class_bytes" if left[symbol] == right[symbol]
                     else "different_class_bytes") for symbol in sorted(left)}


def build():
    rows = []
    for filename in ("artifact-catalog.jsonl", "artifact-acquisition-backlog.jsonl"):
        with (ROOT / "docs/research" / filename).open(encoding="utf-8") as stream:
            rows.extend(json.loads(line) for line in stream if line.strip())
    policy = artifact_rights.load_policy(rows)
    loaded = {}
    for name, (prefix, digest) in ARTIFACTS.items():
        path = ROOT / ".cache/mod-research/artifacts" / (prefix + "--" + digest + ".jar")
        artifact_rights.assert_allowed({"record_id": prefix.replace("-", ":", 1), "sha256": digest}, policy)
        loaded[name] = verified_bytes(path, digest)
    targets = bbe_targets(loaded.pop("bbe"), policy)
    snapshots = {version: sodium_hashes(data, version, targets, policy)
                 for version, data in sorted(loaded.items())}
    return {
        "schema": "eog-bbe-sodium-mixin-target-classes/v1",
        "artifact_sha256": {name: value[1] for name, value in ARTIFACTS.items()},
        "bbe_targets": targets,
        "sodium_embedded_candidates": snapshots,
        "comparison_0.8.13_to_0.8.15": compare(
            snapshots["0.8.13"]["targets"], snapshots["0.8.15"]["targets"]),
        "limits": {
            "max_outer_and_embedded_jar_bytes": MAX_JAR,
            "max_member_bytes": MAX_MEMBER,
            "max_declared_configs": 64,
            "max_classes_per_config_side": 256,
        },
        "interpretation": [
            "Unselected candidate JARs only; Sodium is inspected within its exact embedded mod JAR.",
            "Different class-file bytes can result from nonfunctional changes and do not prove changed injection behavior.",
            "Identical target bytes do not resolve target method signatures, transitive APIs, Mixin ordering or behavior.",
            "This is not a loader or game test and does not establish compatibility or incompatibility.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", action="store_true")
    action.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = json.dumps(build(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    if args.write:
        OUTPUT.write_text(data, encoding="utf-8", newline="\n")
        print("Wrote pinned BBE/Sodium static evidence.")
        return 0
    if OUTPUT.read_text(encoding="utf-8").replace("\r\n", "\n") != data:
        print("BBE/Sodium static evidence differs.", file=sys.stderr)
        return 1
    print("Pinned BBE/Sodium static evidence matches local JARs.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
