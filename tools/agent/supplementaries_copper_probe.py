"""Inspect exact Supplementaries candidate copper-torch guards; never execute mod code."""
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "agent"))
import artifact_rights

RID = "manifest:000021"
SHA256 = "8b6072a4861e17107d05cf222798a29b14d3651b8ec123471005b490d01f6d7b"
RESOURCES = {
    "lamp": "data/supplementaries/recipe/deepslate_lamp_copper_torch.json",
    "sconce": "data/supplementaries/recipe/copper_sconces/copper_sconce.json",
    "lamp_advancement": "data/supplementaries/advancement/recipe/deepslate_lamp_copper_torch.json",
    "sconce_advancement": "data/supplementaries/advancement/recipe/copper_sconces/copper_sconce.json",
}
ITEM = "minecraft:copper_torch"

def item_guard(data):
    conditions = data.get("neoforge:conditions", [])
    return any(c.get("type") == "neoforge:item_exists" and c.get("item") == ITEM for c in conditions)

def inspect(root=ROOT):
    root = Path(root).resolve(strict=True)
    if root != ROOT or not (root / ".git").exists():
        raise ValueError("expected project root")
    policy = artifact_rights.load_current_policy()
    catalog = root / "docs/research/artifact-catalog.jsonl"
    rows = [json.loads(line) for line in catalog.read_text(encoding="utf8").splitlines() if line]
    hits = [row for row in rows if row.get("record_id") == RID and row.get("sha256") == SHA256]
    if len(hits) != 1:
        raise ValueError("candidate identity missing or ambiguous")
    row = hits[0]
    artifact_rights.assert_allowed(row, policy)
    path = root / row["path"]
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to((root / ".cache/mod-research/artifacts").resolve()):
        raise ValueError("unsafe candidate path")
    if path.stat().st_size > 20_000_000 or hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("candidate hash or size mismatch")
    result = {}
    with zipfile.ZipFile(path) as archive:
        if len(archive.infolist()) > 50_000:
            raise ValueError("archive entry budget exceeded")
        for key, name in RESOURCES.items():
            matches = [info for info in archive.infolist() if info.filename == name]
            if len(matches) != 1 or matches[0].file_size > 8192:
                raise ValueError("resource missing, duplicated or oversized")
            data = json.loads(archive.read(matches[0]).decode("utf8"), object_pairs_hook=artifact_rights.unique_pairs)
            result[key] = {"item_exists_guard": item_guard(data), "sha256": hashlib.sha256(archive.read(matches[0])).hexdigest()}
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256 or artifact_rights.load_current_policy() != policy:
        raise ValueError("candidate or policy changed")
    if not all(result[key]["item_exists_guard"] for key in ("lamp", "sconce")):
        raise ValueError("expected recipe guards not observed")
    return {"candidate_version": row["version"], "candidate_sha256": SHA256, "source_url": row["source_url"], "resources": result,
            "scope": "Static JSON only; effective datapack precedence, condition evaluation, item registry and runtime are unverified."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", required=True, action="store_true")
    parser.parse_args()
    print(json.dumps(inspect(), sort_keys=True))
    print("PASS: exact candidate recipe guard inspection")

if __name__ == "__main__":
    main()
