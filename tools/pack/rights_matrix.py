"""Build the per-mod rights and delivery matrix for pinned Modrinth mods (PKG-007, first pass).

Inputs: pack/mods/*.pw.toml, Modrinth project metadata (declared licence, public project page), the
project rights hold (docs/research/artifact-rights-hold.json) and the manifest. Output: a CSV with one
row per pin. Delivery is always "direct download from cdn.modrinth.com at install time; no JAR is
bundled in the project ZIPs", which keeps redistribution out of scope but does NOT replace licence
review: the "review" column flags rows that need an owner or legal decision. The licence strings are
what Modrinth reports; they are not independently verified against the JAR or upstream repository.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "pack"))
import dep_audit  # noqa: E402

PERMISSIVE_PREFIXES = ("MIT", "Apache-2.0", "BSD", "ISC", "Unlicense", "CC0", "Zlib", "MPL-2.0", "LGPL", "GPL", "AGPL", "CC-BY-4.0", "CC-BY-SA")
FIELDS = ["mod", "project_id", "version_id", "side", "license_id", "license_name", "license_url",
          "project_url", "delivery", "review", "review_reason"]


def classify(license_id: str, held: bool) -> tuple[str, str]:
    """Return (review, reason). 'hold' blocks, 'review' needs a decision, 'ok' needs none for direct download."""
    if held:
        return "hold", "research-read hold stays (agents do not read contents); OD-011 permits installer-only shipping"
    if not license_id:
        return "review", "no licence reported by provider"
    if license_id.startswith("LicenseRef-All-Rights-Reserved"):
        return "review", "all rights reserved: direct provider download only; do not bundle or redistribute"
    if license_id.startswith("LicenseRef"):
        return "review", "custom or unidentified licence: read terms before relying on it"
    if "NC" in license_id.split("-") or license_id.startswith("CC-BY-NC"):
        return "review", "non-commercial terms: confirm project use is compatible"
    if license_id.startswith(PERMISSIVE_PREFIXES):
        return "ok", ""
    return "review", "unrecognised licence identifier"


def held_names(manifest: Path, hold: Path) -> set[str]:
    ids = set(json.loads(hold.read_text(encoding="utf-8")).get("record_ids", []))
    with manifest.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    return {rows[int(rid[-6:]) - 1]["Mod"] for rid in ids if rid.startswith("manifest:")}


def build_rows(pins: list[dict], projects: dict[str, dict], held: set[str]) -> list[dict]:
    rows = []
    for pin in pins:
        if pin.get("provider") == "curseforge":
            rows.append({
                "mod": pin["name"], "project_id": pin["project_id"], "version_id": pin["version_id"],
                "side": pin["side"], "license_id": "", "license_name": "", "license_url": "",
                "project_url": f"https://www.curseforge.com/projects/{pin['project_id']}",
                "delivery": "direct download via the public CurseForge download endpoint at install time; no JAR bundled",
                "review": "review",
                "review_reason": "OD-010 allows installer fetch; licence and third-party distribution flag unverified (no API key)",
            })
            continue
        if pin.get("provider") == "direct":
            rows.append({
                "mod": pin["name"], "project_id": "", "version_id": pin["version_id"], "side": pin["side"],
                "license_id": "", "license_name": "", "license_url": "", "project_url": "",
                "delivery": f"direct download from upstream host {pin['project_id']} at install time; no JAR bundled",
                "review": "review",
                "review_reason": "upstream host download; licence not reported by a provider API, read upstream terms",
            })
            continue
        project = projects.get(pin["project_id"], {})
        lic = project.get("license") or {}
        review, reason = classify(lic.get("id", ""), pin["name"] in held)
        if not project:
            review, reason = "review", "project metadata unavailable"
        slug = project.get("slug", "")
        rows.append({
            "mod": pin["name"], "project_id": pin["project_id"], "version_id": pin["version_id"], "side": pin["side"],
            "license_id": lic.get("id", ""), "license_name": lic.get("name", ""), "license_url": lic.get("url") or "",
            "project_url": f"https://modrinth.com/mod/{slug}" if slug else "",
            "delivery": "direct download from cdn.modrinth.com at install time; no JAR bundled",
            "review": review, "review_reason": reason,
        })
    return rows


def load_pins(folder: Path) -> list[dict]:
    pins = []
    for file in sorted(folder.glob("*.pw.toml")):
        data = tomllib.loads(file.read_text(encoding="utf-8"))
        update = data.get("update", {})
        if "modrinth" in update:
            pins.append({"name": data["name"], "side": data["side"], "provider": "modrinth",
                         "project_id": update["modrinth"]["mod-id"], "version_id": update["modrinth"]["version"]})
        elif not update:  # direct upstream URL pin (Maven repository or GitHub release)
            pins.append({"name": data["name"], "side": data["side"], "provider": "direct",
                         "project_id": data["download"]["url"].split("/")[2], "version_id": data["filename"]})
        elif "curseforge" in update:
            pins.append({"name": data["name"], "side": data["side"], "provider": "curseforge",
                         "project_id": str(update["curseforge"]["project-id"]),
                         "version_id": str(update["curseforge"]["file-id"])})
    return pins


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / "docs" / "evidence" / "rights-matrix-modrinth.csv"))
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if not out.is_relative_to(ROOT):
        parser.error("--out must stay inside the project root")
    pins = load_pins(ROOT / "pack" / "mods")
    projects = {p["id"]: p for p in dep_audit.bulk("projects", sorted({p["project_id"] for p in pins if p.get("provider", "modrinth") == "modrinth"}))}
    held = held_names(ROOT / "docs/spec/csv/mod_manifest.csv", ROOT / "docs/research/artifact-rights-hold.json")
    rows = build_rows(pins, projects, held)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["review"]] = counts.get(row["review"], 0) + 1
    print(json.dumps({"rows": len(rows), **counts}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
