"""Inspect exact held candidates without extracting or executing mod code."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "docs/research/particle-modelgap-static-evidence.json"
PARTICLE = ("manifest:000359", "7bd2b0f67a2e38022eedf7d7477f51bcff8854ecde1b6cefa51f11583de23b78")
MODEL = ("manifest:001221", "ee774b72135450ef9db1c7a75837304f30d05c3541e3a348c4f5769ab0f04912")
NESTED = {
 "META-INF/jars/mixinsquared-fabric-0.3.5-beta.2.jar": "a3cdefe94ed22138b0738fb436a77c5ef533fdf1c1ae98adf0e77e881ad05d40",
 "META-INF/jars/player-animation-lib-fabric-2.0.0-alpha1+1.21.jar": "c9ccd9445cb7e69cf0c47d938a57b645587fee618c714b0b323478b403f442d9",
}
MODEL_CLASSES = ("net/mehvahdjukaar/modelfix/mixins/ItemModelMixin.class", "net/mehvahdjukaar/modelfix/mixins/TextureAtlasSpriteMixin.class")


def read_checked(path, expected, max_size):
    if path.stat().st_size > max_size:
        raise ValueError("artifact size limit exceeded")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("artifact SHA-256 mismatch")
    return data


def inspect_nested(data, expected, validate_entries, read_limited):
    digest = hashlib.sha256(data).hexdigest()
    if digest != expected:
        raise ValueError("nested SHA-256 mismatch")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        validate_entries(archive.infolist())
        metadata = json.loads(read_limited(archive, archive.getinfo("fabric.mod.json"), 128000))
        return {"sha256": digest, "id": metadata["id"], "version": metadata["version"],
                "environment": metadata.get("environment"), "depends": metadata.get("depends", {}),
                "breaks": metadata.get("breaks", {}), "provides": metadata.get("provides", [])}


def inspect(input_root):
    input_root = input_root.resolve(strict=True)
    if not ROOT.is_relative_to(input_root):
        raise ValueError("input root must contain this project checkout")
    sys.path.insert(0, str(input_root / "tools/agent"))
    import artifact_rights
    import artifact_mixin_targets
    import jar_audit
    policy = artifact_rights.load_current_policy()
    data = {}
    for record, sha in (PARTICLE, MODEL):
        artifact_rights.assert_allowed({"record_id": record, "sha256": sha}, policy)
        path = (input_root / ".cache/mod-research/artifacts" / (record.replace(":", "-") + "--" + sha + ".jar")).resolve(strict=True)
        if not path.is_relative_to(input_root):
            raise ValueError("candidate is outside project")
        data[record] = read_checked(path, sha, 20000000)
    with zipfile.ZipFile(io.BytesIO(data[PARTICLE[0]])) as jar:
        jar_audit.validate_entries(jar.infolist())
        meta = json.loads(jar_audit.read_limited(jar, jar.getinfo("fabric.mod.json"), 128000))
        declared = sorted(x["file"] for x in meta["jars"])
        if declared != sorted(NESTED):
            raise ValueError("nested declarations changed")
        nested = {}
        for name in declared:
            blob = jar_audit.read_limited(jar, jar.getinfo(name), 5000000)
            digest = hashlib.sha256(blob).hexdigest()
            artifact_rights.assert_allowed({"record_id": PARTICLE[0], "sha256": digest}, policy)
            nested[name] = inspect_nested(blob, NESTED[name], jar_audit.validate_entries, jar_audit.read_limited)
        particle = {"sha256": PARTICLE[1], "fabric_id": meta["id"], "fabric_version": meta["version"],
                    "fabric_depends": meta.get("depends", {}), "nested": nested,
                    "has_neoforge_metadata": "META-INF/neoforge.mods.toml" in jar.namelist()}
    with zipfile.ZipFile(io.BytesIO(data[MODEL[0]])) as jar:
        jar_audit.validate_entries(jar.infolist())
        mixins = {}
        for name in MODEL_CLASSES:
            raw = jar_audit.read_limited(jar, jar.getinfo(name), 200000)
            value = artifact_mixin_targets.class_targets(raw)
            if value["this_class"] != name[:-6]:
                raise ValueError("mixin binary identity mismatch")
            mixins[name] = value
        model = {"sha256": MODEL[1], "mixin_classes": mixins}
    return {"schema": "eog-particle-modelgap-static/v1", "particle": particle, "model_gap_fix": model,
            "limitations": ["Exact unselected candidates only; no code loaded or executed.",
             "Fabric nested declarations do not establish NeoForge or connector discovery, applicability, selection or runtime behavior.",
             "A shared mixin target does not establish a conflict or applicable injection."]}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root", type=Path, default=ROOT)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = p.parse_args()
    try:
        result = inspect(a.input_root)
        if a.write:
            OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(OUTPUT.read_text(encoding="utf-8")) != result:
            raise ValueError("recorded evidence differs")
        print("PASS: exact particle nested metadata and model-gap mixin targets")
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
