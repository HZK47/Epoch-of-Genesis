"""Audit pinned Modrinth mods for missing required dependencies and declared incompatibilities.

Reads pack/mods/*.pw.toml (mod-id and version), fetches the exact versions in bulk from the public
Modrinth API, and reports (a) required dependency projects that are not in the pack and (b)
incompatible projects that are. Dependencies already satisfied by a pinned project are ignored
regardless of version: version-range checks are not made, and CurseForge-only mods are not
visible to this audit (a Modrinth project that is only present as a CurseForge pin is reported
missing and must be reviewed by hand). Output: .tmp/dep-audit.json (override with --out).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import tomllib
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API = "https://api.modrinth.com/v2/"
USER_AGENT = "epochs-of-genesis-pack-tooling"
CHUNK = 100


def get_json(path: str) -> object:
    request = urllib.request.Request(API + path, headers={"User-Agent": USER_AGENT})
    last: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except Exception as error:  # noqa: BLE001
            last = error
            time.sleep(2 ** attempt)
    raise RuntimeError(f"api_unavailable: {last}")


def bulk(kind: str, ids: list[str]) -> list[dict]:
    out: list[dict] = []
    for start in range(0, len(ids), CHUNK):
        query = urllib.parse.quote(json.dumps(ids[start:start + CHUNK]))
        out.extend(get_json(f"{kind}?ids={query}"))  # type: ignore[arg-type]
    return out


def analyse(versions: list[dict], present_projects: set[str]) -> tuple[dict, dict]:
    """Return (missing required: project -> [dependents], conflicts: project -> [dependents])."""
    missing: dict[str, list[str]] = defaultdict(list)
    conflicts: dict[str, list[str]] = defaultdict(list)
    for version in versions:
        owner = version["project_id"]
        for dep in version.get("dependencies", []):
            target = dep.get("project_id")
            if not target:
                continue
            if dep.get("dependency_type") == "required" and target not in present_projects:
                missing[target].append(owner)
            elif dep.get("dependency_type") == "incompatible" and target in present_projects:
                conflicts[target].append(owner)
    return missing, conflicts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mods", default=str(ROOT / "pack" / "mods"))
    parser.add_argument("--out", default=str(ROOT / ".tmp" / "dep-audit.json"))
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if not out.is_relative_to(ROOT):
        parser.error("--out must stay inside the project root")
    pins = {}
    for file in sorted(Path(args.mods).glob("*.pw.toml")):
        data = tomllib.loads(file.read_text(encoding="utf-8"))
        modrinth = data.get("update", {}).get("modrinth")
        if modrinth:
            pins[modrinth["version"]] = (modrinth["mod-id"], data["name"])
    present = {project for project, _ in pins.values()}
    versions = bulk("versions", list(pins))
    missing, conflicts = analyse(versions, present)
    names = {p["id"]: p["title"] for p in bulk("projects", sorted(set(missing) | set(conflicts) | present))}
    by_project = {project: name for project, name in pins.values()}
    report = {
        "pinned_modrinth_mods": len(pins),
        "versions_returned": len(versions),
        "missing_required": [
            {"project_id": p, "title": names.get(p, "?"), "required_by": sorted({by_project.get(d, d) for d in deps})}
            for p, deps in sorted(missing.items(), key=lambda kv: -len(kv[1]))
        ],
        "declared_incompatibilities": [
            {"project_id": p, "title": names.get(p, "?"), "declared_by": sorted({by_project.get(d, d) for d in deps})}
            for p, deps in sorted(conflicts.items())
        ],
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({k: (len(v) if isinstance(v, list) else v) for k, v in report.items()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
