"""Verify reported unmatched dependency-table keys against exact candidate JARs."""
import hashlib, json, sys, tomllib, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights

def verify_table(meta, owner, expected_count):
    mods = meta.get("mods", [])
    if not isinstance(mods, list) or not mods:
        raise ValueError("no declared mods")
    ids = [m.get("modId") for m in mods if isinstance(m, dict)]
    if len(ids) != len(mods) or any(not isinstance(x, str) or not x for x in ids):
        raise ValueError("invalid declared mod IDs")
    table = meta.get("dependencies", {}).get(owner)
    if owner in ids or not isinstance(table, list) or len(table) != expected_count:
        raise ValueError("ownership or dependency count mismatch")
    return ids

def inspect(root):
    coverage = json.loads((root / "docs/research/artifact-compatibility.jsonl").read_text(encoding="utf8").splitlines()[0])
    catalog = [json.loads(line) for line in (root / "docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines()]
    policy = artifact_rights.load_current_policy()
    out = []
    for entry in coverage["unowned_dependency_tables"]:
        rid, sha = entry["record_id"], entry["sha256"]
        if entry["reason"] != "owner_not_declared":
            raise ValueError("owner not established; manual review required")
        rows = [r for r in catalog if r.get("record_id") == rid and r.get("sha256") == sha]
        if len(rows) != 1:
            raise ValueError("missing or ambiguous catalog identity")
        r = rows[0]
        artifact_rights.assert_allowed({"record_id":rid,"sha256":sha}, policy)
        path = root / r["path"]
        if path.is_symlink() or not path.resolve().is_relative_to((root / ".cache/mod-research/artifacts").resolve()):
            raise ValueError("unsafe candidate path")
        if path.stat().st_size > 100_000_000 or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            raise ValueError("candidate size or checksum mismatch")
        artifact_rights.assert_allowed({"record_id":rid,"sha256":sha}, artifact_rights.load_current_policy())
        with zipfile.ZipFile(path) as z:
            infos = [i for i in z.infolist() if i.filename == "META-INF/neoforge.mods.toml"]
            if len(infos) != 1 or infos[0].file_size > 65536:
                raise ValueError("missing, duplicate or oversized metadata")
            meta = tomllib.loads(z.read(infos[0]).decode("utf8"))
        ids = verify_table(meta, entry["declaring_mod_id"], entry["dependency_count"])
        out.append({"record_id":rid, "name":r["name"], "sha256":sha, "source_url":r["source_url"],
                    "declared_mod_ids":ids, "table_key":entry["declaring_mod_id"], "dependency_count":entry["dependency_count"]})
    if artifact_rights.load_current_policy() != policy:
        raise ValueError("rights policy changed")
    return out

if __name__ == "__main__":
    if sys.argv[1:] != ["--check"]:
        raise SystemExit("usage: python tools/agent/unowned_dependency_probe.py --check")
    rows = inspect(ROOT)
    print(json.dumps(rows, ensure_ascii=True, sort_keys=True))
    print("PASS:", len(rows), "candidate tables verified; loader and runtime not run")
