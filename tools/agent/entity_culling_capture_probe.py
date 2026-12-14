"""Inspect exact Entity Culling candidate's static list-capture anchors."""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "agent"))
import artifact_rights

RID = "manifest:000087"
SHA256 = "a56939ac00f863e561c6e366561ccab75c30456ec35d15ecf754e5a6fa9571c4"

def method(output, name):
    pattern = r"(?ms)^  (?:(?:public|private|protected) )?[^\n]*\b" + re.escape(name) + r"\([^\n]*\);\n.*?(?=^  (?:(?:public|private|protected) )?[^\n]*\([^;\n]*\);\n|\n\})"
    found = re.search(pattern, output)
    if not found:
        raise ValueError("method not found: " + name)
    return found.group(0)

def anchors(base, task):
    extract = method(base, "extractEntityData")
    cull = method(task, "cullBlockEntities")
    return {
        "capture_allocates_lists_and_passes_them_to_task": all(s in extract for s in (
            "class java/util/ArrayList", "ClientLevel.entitiesForRendering", "LevelChunk.getBlockEntities",
            "Method prefetchBlockEntityData:", "CullTask.setEntitiesForRendering:", "CullTask.setBlockEntities:")),
        "worker_iterates_block_entity_field": "Field blockEntities:Ljava/util/List;" in cull and "java/util/List.iterator:" in cull,
    }

def inspect():
    rows = [json.loads(l) for l in (ROOT / "docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines() if l]
    found = [r for r in rows if r.get("record_id") == RID and r.get("sha256") == SHA256]
    if len(found) != 1:
        raise ValueError("candidate missing or ambiguous")
    row = found[0]
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed(row, policy)
    path = ROOT / row["path"]
    if path.is_symlink() or not path.resolve(strict=True).is_relative_to((ROOT / ".cache/mod-research/artifacts").resolve()):
        raise ValueError("unsafe candidate path")
    if path.stat().st_size > 20_000_000 or hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise ValueError("candidate hash or size mismatch")
    out = []
    for klass in ("dev.tr7zw.entityculling.EntityCullingModBase", "dev.tr7zw.entityculling.CullTask"):
        result = subprocess.run(["javap", "-c", "-p", "-classpath", str(path), klass], capture_output=True,
                                text=True, encoding="utf8", errors="replace", timeout=30, check=True)
        if len(result.stdout) > 2_000_000:
            raise ValueError("disassembly budget exceeded")
        out.append(result.stdout)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256 or artifact_rights.load_current_policy() != policy:
        raise ValueError("candidate or rights policy changed")
    result = anchors(*out)
    if not all(result.values()):
        raise ValueError("expected anchors differ: " + repr(result))
    return {"version": row["version"], "sha256": SHA256, "source_url": row["source_url"], "anchors": result,
            "scope": "Static method bodies only; execution thread, synchronization, all world accesses and runtime safety are not established."}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true", required=True)
    p.parse_args()
    print(json.dumps(inspect(), sort_keys=True))
    print("PASS: culling candidate static anchors")

if __name__ == "__main__":
    main()
