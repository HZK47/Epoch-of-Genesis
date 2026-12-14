"""Verify two ATi candidate editions' bounded worldgen and loot differences."""
from __future__ import annotations
import argparse, hashlib, json, sys, zipfile
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "agent"))
import artifact_rights

PINS = {
    "manifest:001103": "30aede1a34cb8f4b8416d97d58f72616175ad4a91eeb9171a39f90be1054249c",
    "manifest:001104": "e7de7e898d3d107b7ac204b327fd9fcabd4acd3ef7a4c86e9dace3c4b6c3d3cc",
}
PATHS = {
    "large": "data/ati_structures/worldgen/structure_set/aboveground_large.json",
    "rare": "data/ati_structures/worldgen/structure_set/rare.json",
    "armory": "data/ati_structures/loot_table/chests/armory.json",
}
MAX_JAR = 20_000_000
MAX_JSON = 65536

def canonical_hash(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()

def configure(base):
    base=Path(base).resolve(strict=True)
    if not ROOT.is_relative_to(base) or not (base/".git").exists():
        raise ValueError("input root must be the enclosing project")
    for name in ("artifact-rights-hold.json","artifact-catalog.jsonl","artifact-acquisition-backlog.jsonl"):
        if canonical_hash(ROOT/"docs/research"/name)!=canonical_hash(base/"docs/research"/name):
            raise ValueError("worktree and input root policy/catalog/backlog differ")
    artifact_rights.POLICY_PATH=base/"docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH=base/"docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH=base/"docs/research/artifact-acquisition-backlog.jsonl"
    return base

def read_json(z, name):
    matches=[i for i in z.infolist() if i.filename==name]
    if len(matches)!=1 or matches[0].file_size>MAX_JSON:
        raise ValueError("missing, duplicate or oversized resource: "+name)
    raw=z.read(matches[0])
    data=json.loads(raw.decode("utf8"),object_pairs_hook=artifact_rights.unique_pairs,
                    parse_constant=lambda _: (_ for _ in ()).throw(ValueError("non-finite JSON")))
    return data,hashlib.sha256(raw).hexdigest()

def pair_counts():
    counts=Counter()
    with (ROOT/"docs/research/artifact-resource-overlaps.jsonl").open(encoding="utf8") as f:
        for line in f:
            r=json.loads(line)
            if r.get("type")!="resource_overlap":continue
            participants=[p for p in r.get("participants",[]) if p.get("record_id") in PINS and p.get("sha256")==PINS[p["record_id"]]]
            if len(participants)!=2 or {x["record_id"] for x in participants}!=set(PINS):
                continue
            if any(x.get("evidence_status")!="hashed" or not x.get("resource_sha256") for x in participants):
                continue
            path=r["path"]
            if path.startswith("data/ati_structures/loot_table/chests/"):cat="chest_loot"
            elif path.startswith("data/ati_structures/structure/"):cat="structure_template"
            elif path.startswith("data/ati_structures/worldgen/structure_set/"):cat="structure_set"
            else:continue
            relation="same" if participants[0]["resource_sha256"]==participants[1]["resource_sha256"] else "different"
            counts[(cat,relation)]+=1
    return {a+"_"+b:n for (a,b),n in sorted(counts.items())}

def inspect(base):
    base=configure(base)
    rows=[json.loads(x) for x in (ROOT/"docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines()]
    policy=artifact_rights.load_current_policy()
    found={}
    for rid,sha in PINS.items():
        candidates=[x for x in rows if x.get("record_id")==rid and x.get("sha256")==sha]
        if len(candidates)!=1:raise ValueError("ambiguous candidate")
        row=candidates[0]
        artifact_rights.assert_allowed({"record_id":rid,"sha256":sha},policy)
        path=base/row["path"]
        if path.is_symlink() or not path.resolve().is_relative_to((base/".cache/mod-research/artifacts").resolve()):
            raise ValueError("unsafe artifact path")
        if path.stat().st_size>MAX_JAR or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
            raise ValueError("candidate hash or size mismatch")
        artifact_rights.assert_allowed({"record_id":rid,"sha256":sha},artifact_rights.load_current_policy())
        with zipfile.ZipFile(path) as z:
            values={k:read_json(z,v) for k,v in PATHS.items()}
        if hashlib.sha256(path.read_bytes()).hexdigest()!=sha or artifact_rights.load_current_policy()!=policy:
            raise ValueError("candidate or rights policy changed")
        found[rid]={"source_url":row["source_url"],"sha256":sha,"version":row["version"],
                    "json":{k:v[0] for k,v in values.items()},"resource_sha256":{k:v[1] for k,v in values.items()}}
    return found,pair_counts()

def verify(found,counts):
    full=found["manifest:001103"]["json"]
    vanilla=found["manifest:001104"]["json"]
    expected={"manifest:001103":{"large":(80,70,88),"rare":(150,125,34562347)},
              "manifest:001104":{"large":(70,69,93),"rare":(111,99,34562347)}}
    for rid,resources in (("manifest:001103",full),("manifest:001104",vanilla)):
        for key in ("large","rare"):
            p=resources[key]["placement"]
            if p["type"]!="minecraft:random_spread" or (p["spacing"],p["separation"],p["salt"])!=expected[rid][key]:
                raise ValueError("structure-set placement differs")
    for key in ("large","rare"):
        if full[key]["structures"]!=vanilla[key]["structures"]:
            raise ValueError("structure-set members differ")
    first=full["armory"]["pools"][0]
    second=vanilla["armory"]["pools"][0]
    if first["rolls"]!={"min":1,"max":3} or second["rolls"]!={"min":0,"max":1}:
        raise ValueError("armory rolls differ")
    names1={x.get("name") for x in first["entries"]}
    names2={x.get("name") for x in second["entries"]}
    if not {"minecraft:redstone","minecraft:flint"}<=names1 or not {"minecraft:gold_ingot","minecraft:emerald"}<=names2:
        raise ValueError("armory item entries differ")
    if counts.get("chest_loot_different")!=20 or counts.get("structure_template_different")!=47 or counts.get("structure_set_different")!=6:
        raise ValueError("bounded overlap counts changed")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root",default="C:/EoG")
    p.add_argument("--check",action="store_true",required=True)
    args=p.parse_args()
    found,counts=inspect(args.input_root)
    verify(found,counts)
    result={"candidates":{rid:{"version":v["version"],"sha256":v["sha256"],"source_url":v["source_url"],"resource_sha256":v["resource_sha256"]} for rid,v in found.items()},"pair_counts":counts,
            "scope":"Hash-verified exact unselected candidates; bounded literal resources and precomputed overlaps only. Pack priority, loader selection and runtime are unverified."}
    print(json.dumps(result,ensure_ascii=True,sort_keys=True))
    print("PASS: ATi edition candidate data only")
if __name__=="__main__":
    main()
