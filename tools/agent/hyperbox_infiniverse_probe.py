"""Compare hash-pinned Hyperbox and Ars Nouveau embedded Infiniverse archives."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "agent"))
import artifact_rights
import nested_jar_audit

HYPERBOX = {
    "record_id": "excluded:000608", "name": "Hyperbox",
    "sha256": "b55543002b185d79cb2b3d9001616bcf6f743d2ed4aa39a9280456dc4f60db8c",
    "path": ".cache/mod-research/artifacts/excluded-000608--b55543002b185d79cb2b3d9001616bcf6f743d2ed4aa39a9280456dc4f60db8c.jar",
    "source_url": "https://www.curseforge.com/api/v1/mods/435405/files/5555553/download",
}
ARS_SHA = "24cb2ec429f830428fb7d133c6240605431d3ea6dfa0a0e5dc513a0f52b22092"
NESTED_SHA = "ca0f8b3952120ec566d91d4aca79c9c9175309329c69b925507e9d627684bd5b"

def select_infiniverse(result):
    if result.get("errors") or result.get("declaration_errors"):
        raise ValueError("parent scan incomplete")
    entries = [x for x in result.get("nested", []) if x.get("sha256") == NESTED_SHA]
    if len(entries) != 1 or entries[0].get("errors") or entries[0].get("nested_archives") or entries[0].get("uninspected_bulk_data") or entries[0].get("uninspected_native_bundles") or entries[0].get("class_scan", {}).get("skipped_due_to_limits"):
        raise ValueError("expected embedded library missing or ambiguous")
    metadata = entries[0].get("metadata", {}).get("META-INF/neoforge.mods.toml", {})
    if not any(m.get("modId") == "infiniverse" for m in metadata.get("mods", [])):
        raise ValueError("embedded mod metadata differs")
    return entries[0]

def inspect():
    rows = [json.loads(line) for line in (ROOT / "docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines() if line]
    matches = [r for r in rows if r.get("record_id") == "manifest:000068" and r.get("sha256") == ARS_SHA]
    if len(matches) != 1:
        raise ValueError("Ars candidate missing or ambiguous")
    policy = artifact_rights.load_current_policy()
    outputs = {}
    for row in (HYPERBOX, matches[0]):
        artifact_rights.assert_allowed(row, policy)
        parent = nested_jar_audit.inspect_parent(row, policy)
        outputs[row["record_id"]] = (select_infiniverse(parent), bool(parent.get("scan_incomplete")))
    if artifact_rights.load_current_policy() != policy:
        raise ValueError("rights policy changed")
    return {"nested_sha256": NESTED_SHA,
            "parents": {key: {"nested_path": val["path"], "declaration": val["declaration"], "broader_parent_scan_incomplete": incomplete} for key, (val, incomplete) in outputs.items()},
            "scope": "Two exact unselected parent candidates and one embedded level; the Ars parent has other deeper nested archives uninspected. Loader selection and runtime compatibility remain unverified."}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true", required=True)
    p.parse_args()
    print(json.dumps(inspect(), sort_keys=True))
    print("PASS: matching embedded Infiniverse bytes")

if __name__ == "__main__":
    main()
