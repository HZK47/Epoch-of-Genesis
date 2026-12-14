"""Verify exact copper-backport overlap and chunk-read bytecode anchors."""
import collections, hashlib, json, os, shutil, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights

PINS = {
    "manifest:000655":"4e930b223957195f8ae15cac8cc272dbdfbd49db323ea43ce97bd0189fda2313",
    "manifest:001166":"af66aa2458f21c691b5c0feb14439e15c72e14051ed592050df1b6bf8bdeb089",
}
CLASSES = {
    "manifest:000655":"com.github.smallinger.copperagebackport.mixin.IdRemapMixin",
    "manifest:001166":"com.blackgear.vanillabackport.core.mixin.common.leaf_litter.ChunkSerializerMixin",
}
ANCHORS = {
    "manifest:000655":["String sections","String block_states","String palette","String copperagebackport:","RegistryHelper.VANILLA_BACKPORT_IDS"],
    "manifest:001166":["String sections","String block_states","String palette","String minecraft:leaf_litter","String flower_amount","String segment_amount"],
}

def inspect(root):
    catalog=[json.loads(x) for x in (root/"docs/research/artifact-catalog.jsonl").read_text(encoding="utf8").splitlines()]
    policy=artifact_rights.load_current_policy()
    javap=shutil.which("javap")
    if not javap: raise ValueError("javap unavailable")
    for rid,sha in PINS.items():
        rows=[r for r in catalog if r.get("record_id")==rid and r.get("sha256")==sha]
        if len(rows)!=1: raise ValueError("candidate missing or ambiguous")
        artifact_rights.assert_allowed({"record_id":rid,"sha256":sha},policy)
        path=root/rows[0]["path"]
        if path.is_symlink() or not path.resolve().is_relative_to((root/".cache/mod-research/artifacts").resolve()):
            raise ValueError("unsafe artifact path")
        if path.stat().st_size>100_000_000 or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
            raise ValueError("candidate size or hash mismatch")
        proc=subprocess.run([javap,"-classpath",str(path),"-c","-p",CLASSES[rid]],cwd=root,capture_output=True,text=True,encoding="utf8",errors="replace",timeout=30)
        if proc.returncode or any(x not in proc.stdout for x in ANCHORS[rid]):
            raise ValueError("expected bytecode anchor missing: "+rid)
        if hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
            raise ValueError("candidate changed during inspection")
        if artifact_rights.load_current_policy()!=policy: raise ValueError("rights policy changed")
    counts=collections.Counter()
    with (root/"docs/research/artifact-resource-overlaps.jsonl").open(encoding="utf8") as src:
        for line in src:
            row=json.loads(line)
            if row.get("type")!="resource_overlap": continue
            parts={p["record_id"]:p for p in row.get("participants",[]) if p.get("record_id") in PINS and p.get("sha256")==PINS[p["record_id"]]}
            if set(parts)!=set(PINS): continue
            values=list(parts.values())
            if any(p.get("evidence_status")!="hashed" or not p.get("resource_sha256") for p in values): continue
            category="/".join(row["path"].split("/")[:3])
            relation="same" if values[0]["resource_sha256"]==values[1]["resource_sha256"] else "different"
            counts[(category,relation)]+=1
    selectors=[]
    with (root/"docs/research/artifact-mixin-method-overlaps.jsonl").open(encoding="utf8") as src:
        for line in src:
            row=json.loads(line)
            participants={p.get("record_id"):p for p in row.get("participants",[]) if p.get("record_id") in PINS and p.get("sha256")==PINS[p["record_id"]]}
            if set(participants)==set(PINS):
                selectors.append([row.get("target_symbol"),row.get("selector")])
    if counts[("data/minecraft/loot_table","different")]!=61 or counts[("data/minecraft/recipe","different")]!=29:
        raise ValueError("resource overlap coverage changed")
    if ["net.minecraft.world.level.chunk.storage.ChunkSerializer","read"] not in selectors:
        raise ValueError("chunk-read shared selector not found")
    return {"counts":[{"category":k[0],"relation":k[1],"paths":v} for k,v in sorted(counts.items())],"shared_selectors":selectors,"scope":"Hash-verified exact candidate bytecode anchors plus previously bounded resource and Mixin reports; not selected, executed or runtime-tested."}

if __name__=="__main__":
    if sys.argv[1:]!=["--check"]: raise SystemExit("usage: python tools/agent/backport_overlap_probe.py --check")
    print(json.dumps(inspect(ROOT),sort_keys=True,ensure_ascii=True))
    print("PASS: static pair evidence only")
