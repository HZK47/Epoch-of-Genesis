"""Audit pinned Modrinth mods' side flags against Modrinth's declared client/server support.

Findings (each is a lead for review, not proof of a boot failure):
  server_required_but_client_only: pack side "client" but the project says the server side is required.
  client_required_but_server_flag: pack side "server-only mapping" cannot be told here, so only the
      reverse is checked: project client_side is "unsupported" while the pack installs it on the
      client (side "both") -- harmless, reported as info.
  client_only_dependency: a required dependency is pinned "client" but is required by a mod pinned
      "both" (the server would miss a required library).
Only Modrinth-pinned mods are checked. Output: .tmp/side-audit.json (override with --out).
"""
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "pack"))
import dep_audit  # noqa: E402


def analyse(pins: dict[str, dict], projects: dict[str, dict], versions: list[dict]) -> dict:
    """pins: project_id -> {name, side}. Returns lists of findings."""
    findings: dict[str, list] = {"server_required_but_client_only": [], "client_only_dependency": [],
                                 "info_client_unsupported_but_installed_on_client": []}
    for project_id, pin in pins.items():
        project = projects.get(project_id, {})
        if pin["side"] == "client" and project.get("server_side") == "required":
            findings["server_required_but_client_only"].append(pin["name"])
        if pin["side"] == "both" and project.get("client_side") == "unsupported":
            findings["info_client_unsupported_but_installed_on_client"].append(pin["name"])
    for version in versions:
        owner = pins.get(version["project_id"])
        if not owner or owner["side"] == "client":
            continue
        for dep in version.get("dependencies", []):
            target = pins.get(dep.get("project_id") or "")
            if dep.get("dependency_type") == "required" and target and target["side"] == "client":
                findings["client_only_dependency"].append({"mod": owner["name"], "requires_client_only": target["name"]})
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / ".tmp" / "side-audit.json"))
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if not out.is_relative_to(ROOT):
        parser.error("--out must stay inside the project root")
    pins, version_ids = {}, []
    for file in sorted((ROOT / "pack" / "mods").glob("*.pw.toml")):
        data = tomllib.loads(file.read_text(encoding="utf-8"))
        modrinth = data.get("update", {}).get("modrinth")
        if modrinth:
            pins[modrinth["mod-id"]] = {"name": data["name"], "side": data["side"]}
            version_ids.append(modrinth["version"])
    projects = {p["id"]: p for p in dep_audit.bulk("projects", sorted(pins))}
    versions = dep_audit.bulk("versions", version_ids)
    findings = analyse(pins, projects, versions)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(findings, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({key: len(value) for key, value in findings.items()}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
