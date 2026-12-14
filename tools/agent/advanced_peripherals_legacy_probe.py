"""Inspect one exact Advanced Peripherals candidate without extracting or running it."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights
import jar_audit
from advanced_peripherals_chemical_probe import method_flags

RECORD = "manifest:000060"
SHA = "0901bf4a63c2c5b2251b0e05a7e1f00e56a4d7b0d67eafd7d56ef8dcbab50c8a"
CLASS = "de/srendi/advancedperipherals/common/util/inventory/ChemicalUtil.class"
CLASS_SHA = "870376b52acb824a2723d08a7f3143a963054f109f4fd6fef9961e80d245a0e1"
LANG = {
    "assets/advancedperipherals/lang/en_US.json": "d55be1a4d9b032abccbd91e446152bfec9fbb947aa7df3a1503eb20f51883243",
    "assets/advancedperipherals/lang/en_us.json": "995a492b0b0fadca888e3b6722e9b350fd15d98751a997d4b4c8c51fe92a5c56",
}
META = "META-INF/neoforge.mods.toml"
OUTPUT = ROOT / "docs/research/advanced-peripherals-legacy-evidence.json"


def inspect_members(archive):
    infos = archive.infolist()
    selected = [i for i in infos if i.filename in LANG]
    rest = [i for i in infos if i.filename not in LANG]
    if len(selected) != 2 or {i.filename for i in selected} != set(LANG):
        raise ValueError("Expected exact case-colliding language members")
    if any(i.filename.casefold() == next(iter(LANG)).casefold() for i in rest):
        raise ValueError("Unexpected additional language case collision")
    # The normal auditor still rejects these paths. This one pinned probe
    # validates every other member together and each exception individually.
    if len(infos) > jar_audit.MAX_ENTRIES or sum(i.file_size for i in infos) > jar_audit.MAX_TOTAL_UNPACKED:
        raise ValueError("Archive exceeds bounds")
    jar_audit.validate_entries(rest)
    for info in selected:
        jar_audit.validate_entries([info])
    languages = {}
    for info in selected:
        data = jar_audit.read_limited(archive, info, jar_audit.MAX_METADATA)
        if hashlib.sha256(data).hexdigest() != LANG[info.filename]:
            raise ValueError("Unexpected language member content")
        languages[info.filename] = json.loads(data.decode("utf-8"))
    upper = languages["assets/advancedperipherals/lang/en_US.json"]
    lower = languages["assets/advancedperipherals/lang/en_us.json"]
    if not all(isinstance(x, dict) for x in (upper, lower)):
        raise ValueError("Language data must be objects")
    class_data = jar_audit.read_limited(archive, archive.getinfo(CLASS), jar_audit.MAX_CLASS)
    if hashlib.sha256(class_data).hexdigest() != CLASS_SHA:
        raise ValueError("Unexpected class content")
    meta = tomllib.loads(jar_audit.read_limited(archive, archive.getinfo(META), jar_audit.MAX_METADATA).decode("utf-8"))
    mods = meta.get("mods", [])
    deps = meta.get("dependencies", {}).get("advancedperipherals", [])
    if len(mods) != 1 or mods[0].get("modId") != "advancedperipherals" or mods[0].get("version") != "0.7.61b":
        raise ValueError("Unexpected mod identity")
    return {
        "entries": len(infos),
        "class_sha256": CLASS_SHA,
        "collision_members_sha256": LANG,
        "translation_keys": {
            "upper_count": len(upper), "lower_count": len(lower),
            "upper_only": sorted(upper.keys() - lower.keys()),
            "lower_only": sorted(lower.keys() - upper.keys()),
            "different_values": sorted(k for k in upper.keys() & lower.keys() if upper[k] != lower[k]),
        },
        "dependencies": deps,
    }


def inspect(path=None, javap=None):
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    path = jar_audit.local_path(path or ROOT / ".cache/mod-research/artifacts" / ("manifest-000060--" + SHA + ".jar"))
    def check_hash():
        with path.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != SHA:
                raise ValueError("Candidate SHA-256 mismatch")
    check_hash()
    with zipfile.ZipFile(path) as archive:
        result = inspect_members(archive)
    executable = javap or shutil.which("javap")
    if not executable:
        raise ValueError("javap unavailable; activate the Java 21 toolchain")
    try:
        process = subprocess.run([str(executable), "-c", "-p", "-classpath", str(path), CLASS[:-6].replace("/", ".")],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("javap timed out") from exc
    if process.returncode or len(process.stdout) > 2 * 1024 * 1024:
        raise ValueError("javap failed or output exceeded bounds")
    check_hash()
    result.update({
        "schema": "eog-advanced-peripherals-legacy/v1",
        "record_id": RECORD, "version": "1.21.1-0.7.61b", "artifact_sha256": SHA,
        "chemical_bytecode_flags": method_flags(process.stdout),
        "limitations": [
            "A specific static probe for one unselected candidate; no mod, loader or game code executed.",
            "Normal archive auditing still refuses the differing case-colliding files; do not extract ambiguously.",
            "Bytecode ordering does not prove reachability, transfer atomicity, item conservation or runtime compatibility.",
            "Dependency metadata is not an actual selected mod graph or proof of loader compatibility.",
        ],
    })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        result = inspect()
        if args.write:
            OUTPUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(OUTPUT.read_text(encoding="utf-8")) != result:
            raise ValueError("Recorded evidence differs")
        print("PASS: exact Advanced Peripherals 0.7.61b static evidence")
        return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        print("ERROR:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
