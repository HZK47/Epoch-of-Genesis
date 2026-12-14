"""Verify two exact woodland loot-table candidates without running game code."""
import hashlib, json, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights

PINS = {
    "manifest:000651":"0f4d7a044a42e19c0ab508b5228a6a6086ec9c4a7cab3a90f8016407ed6c029a",
    "manifest:001135":"61c477cbe76847a204157c92b944438edc610abd91c71aff1ab7e58aca3a1e65",
}
RESOURCE = "data/minecraft/loot_table/chests/woodland_mansion.json"

def extract(root):
    catalog = [json.loads(x) for x in (root / "docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines()]
    policy = artifact_rights.load_current_policy()
    result = {}
    for rid, sha in PINS.items():
        rows = [r for r in catalog if r.get("record_id")==rid and r.get("sha256")==sha]
        if len(rows)!=1: raise ValueError("missing or ambiguous candidate")
        row = rows[0]
        artifact_rights.assert_allowed({"record_id":rid,"sha256":sha}, policy)
        path = root / row["path"]
        if path.is_symlink() or not path.resolve().is_relative_to((root / ".cache/mod-research/artifacts").resolve()):
            raise ValueError("unsafe candidate path")
        if path.stat().st_size > 100_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
            raise ValueError("candidate size or hash mismatch")
        artifact_rights.assert_allowed({"record_id":rid,"sha256":sha}, artifact_rights.load_current_policy())
        with zipfile.ZipFile(path) as z:
            entries=[i for i in z.infolist() if i.filename==RESOURCE]
            if len(entries)!=1 or entries[0].file_size>65536:
                raise ValueError("missing, duplicate or oversized loot table")
            raw=z.read(entries[0])
            table=json.loads(raw)
        result[rid]={"name":row["name"],"version":row["version"],"source_url":row["source_url"],
                     "sha256":sha,"resource_sha256":hashlib.sha256(raw).hexdigest(),"table":table}
    if artifact_rights.load_current_policy()!=policy: raise ValueError("rights policy changed")
    return result

def check(data):
    shark=data["manifest:000651"]["table"]
    mansion=data["manifest:001135"]["table"]
    shark_entries=[e for pool in shark.get("pools",[]) for e in pool.get("entries",[])]
    mansion_entries=[e for pool in mansion.get("pools",[]) for e in pool.get("entries",[])]
    if {e.get("name") for e in shark_entries}!={"benssharks:mutated_egg","benssharks:shark_fin"}:
        raise ValueError("shark loot entries changed")
    key=[e for e in mansion_entries if e.get("name")=="minecraft:trial_key"]
    if len(key)!=1:
        raise ValueError("mansion trial-key entry missing")
    functions=key[0].get("functions",[])
    names=[f for f in functions if f.get("function") in ("set_name","minecraft:set_name") and f.get("target")=="item_name"]
    if len(names)!=1 or names[0].get("name")!=[{"text":"Mansion Key"}]:
        raise ValueError("named mansion key function missing")
    if shark.get("pools",[{}])[0].get("rolls")!={"min":0,"max":1}:
        raise ValueError("shark table roll range changed")
    if data["manifest:000651"]["resource_sha256"]==data["manifest:001135"]["resource_sha256"]:
        raise ValueError("loot tables unexpectedly identical")

if __name__=="__main__":
    if sys.argv[1:]!=["--check"]: raise SystemExit("usage: python tools/agent/woodland_loot_probe.py --check")
    result=extract(ROOT)
    check(result)
    print(json.dumps(result,ensure_ascii=True,sort_keys=True))
    print("PASS: candidate resource comparison only; effective loot and runtime not tested")
