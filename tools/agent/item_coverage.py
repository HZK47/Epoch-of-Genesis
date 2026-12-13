"""Report EOG appearance coverage against a supplied, versioned item registry.

Inputs are CSVs. The registry contains a required item_id column; the optional
coverage file contains item_id,status,texture_path,review_evidence. A registry
is an input, not generated or guessed here. Report only; no game launch.
"""
import argparse
import csv
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
ITEM = re.compile(r"[a-z0-9_.-]+:[a-z0-9_./-]+\Z")
STATES = ("missing", "planned", "in_progress", "implemented", "reviewed")


def local(value):
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT): raise ValueError("Inputs and assets must stay inside the project")
    return path


def read_rows(path, required):
    with path.open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        if not reader.fieldnames or not set(required).issubset(reader.fieldnames):
            raise ValueError("Missing required CSV columns: " + ", ".join(required))
        rows = list(reader)
    seen = set()
    for row in rows:
        item = row["item_id"].strip()
        if not ITEM.fullmatch(item) or item in seen: raise ValueError("Invalid or duplicate item ID: " + item)
        row["item_id"] = item; seen.add(item)
    return rows


def report(registry, coverage=None, registry_version=None, provenance=None):
    registry_rows = read_rows(registry, ("item_id",))
    if not registry_rows: raise ValueError("Registry must be nonempty; do not infer coverage from an empty list")
    vanilla = {row["item_id"] for row in registry_rows if row["item_id"].startswith("minecraft:")}
    if not vanilla: raise ValueError("Registry has no minecraft: items")
    items = {row["item_id"] for row in registry_rows}
    entries = {} if coverage is None else {r["item_id"]: r for r in read_rows(coverage, ("item_id","status","texture_path","review_evidence"))}
    unknown = sorted(set(entries) - items)
    if unknown: raise ValueError("Coverage entries absent from supplied registry: " + ", ".join(unknown[:10]))
    counts = {status: 0 for status in STATES}
    missing = []
    scoped_counts = {"vanilla": {state: 0 for state in STATES}, "other": {state: 0 for state in STATES}}
    for item in sorted(items):
        entry = entries.get(item, {})
        status = entry.get("status", "missing").strip() or "missing"
        if status not in STATES: raise ValueError("Unknown status for " + item)
        texture = entry.get("texture_path", "").strip()
        evidence = entry.get("review_evidence", "").strip()
        if status in ("implemented", "reviewed"):
            if not texture or local(texture).suffix.lower() != ".png" or not local(texture).is_file():
                raise ValueError("Implemented/reviewed item requires an existing project-local PNG: " + item)
        if status == "reviewed" and not evidence: raise ValueError("Reviewed item requires recorded review evidence: " + item)
        counts[status] += 1
        scoped_counts["vanilla" if item in vanilla else "other"][status] += 1
        if status == "missing": missing.append(item)
    return {"registry_version": registry_version or "UNRECORDED", "registry_provenance": provenance or "UNRECORDED", "registry_items": len(items), "vanilla_registry_items": len(vanilla), "other_registry_items": len(items - vanilla), "counts": counts, "counts_by_scope": scoped_counts, "missing_items": missing, "note": "Input-relative coverage only; non-vanilla IDs are limited to those actually supplied and are not evidence of complete pack enumeration. Asset paths and review claims are not proof of visual or in-game acceptance. Vanilla fallback uses installed Minecraft assets."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", help="Project-local authoritative item ID CSV")
    parser.add_argument("--coverage", help="Project-local coverage CSV")
    parser.add_argument("--registry-version", help="Exact Minecraft version")
    parser.add_argument("--provenance", help="Registry source and revision")
    args = parser.parse_args()
    print(json.dumps(report(local(args.registry), local(args.coverage) if args.coverage else None, args.registry_version, args.provenance), indent=2))


if __name__ == "__main__": main()
