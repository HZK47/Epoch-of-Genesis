"""Verify static relocation-tag anchors for three exact unselected candidates."""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, zipfile
from pathlib import Path
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
PINS = {
    "manifest:000136": "407fef5c4869cc81341a03dd80dfd6c128e048c965e215eda4a9cfce4c360910",
    "manifest:000148": "192c7b0be13f523dcec9a7a2393bbc2614c3c9bd3edb1f7720a97bcd4f0b87a7",
    "manifest:000099": "d4f9576b6593db9486a89d35c1d84c31ee89141d99dbae2aa470350ab53c4e09",
}
MAX_JAR=24_000_000
TAG="data/c/tags/block/relocation_not_supported.json"

def canonical(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()

def configure(base):
    base=Path(base).resolve(strict=True)
    if not ROOT.is_relative_to(base) or not (base/".git").exists():
        raise ValueError("input root must enclose this worktree")
    for name in ("artifact-rights-hold.json","artifact-catalog.jsonl","artifact-acquisition-backlog.jsonl"):
        if canonical(ROOT/"docs/research"/name)!=canonical(base/"docs/research"/name):
            raise ValueError("worktree and input root policy/catalog/backlog differ")
    artifact_rights.POLICY_PATH=base/"docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH=base/"docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH=base/"docs/research/artifact-acquisition-backlog.jsonl"
    return base

def method(text, needle):
    lines=text.splitlines()
    starts=[i for i,l in enumerate(lines) if re.match(r"^  (public|private|protected) .*"+re.escape(needle)+r"\(",l)]
    if len(starts)!=1: raise ValueError("method not unique: "+needle)
    start=starts[0]
    end=next((i for i in range(start+1,len(lines)) if re.match(r"^  (public|private|protected) ",lines[i])),len(lines))
    return "\n".join(lines[start:end])

def inspect_tag(path):
    with zipfile.ZipFile(path) as z:
        infos=[x for x in z.infolist() if x.filename==TAG]
        if len(infos)!=1 or infos[0].file_size>65536: raise ValueError("tag absent, duplicate or too large")
        raw=z.read(infos[0])
    obj=json.loads(raw.decode("utf8"),object_pairs_hook=artifact_rights.unique_pairs,
                   parse_constant=lambda _: (_ for _ in ()).throw(ValueError("non-finite JSON")))
    values=obj["values"]
    if not isinstance(values,list) or not all(isinstance(v,str) for v in values) or len(values)!=len(set(values)):
        raise ValueError("unexpected tag values")
    required={"functionalstorage:oak_1","functionalstorage:oak_2","functionalstorage:oak_4",
              "functionalstorage:compacting_drawer","functionalstorage:storage_controller",
              "functionalstorage:controller_extension","functionalstorage:fluid_1"}
    if not required.issubset(values): raise ValueError("expected block IDs missing")
    return {"count":len(values),"resource_sha256":hashlib.sha256(raw).hexdigest(),"examples":sorted(required)}

def inspect_create(text):
    body=method(text,"isMovementAllowedFallback")
    pattern=r"RELOCATION_NOT_SUPPORTED.*?BlockState\.is:.*?ifeq\s+\d+.*?iconst_0\s+\d+: ireturn"
    if not re.search(pattern,body,re.S): raise ValueError("Create relocation fallback anchor missing")
    return True

def inspect_carry(text):
    body=method(text,"tschipp.carryon.common.config.CarryConfig$Common$Blacklist")
    before,sep,_=body.partition("Field forbiddenTiles:")
    if not sep or "String #c:relocation_not_supported" not in before:
        raise ValueError("Carry On default forbiddenTiles tag anchor missing")
    return True

def inspect(base):
    base=configure(base)
    rows=[json.loads(l) for l in (base/"docs/research/artifact-catalog.jsonl").open(encoding="utf8") if l.strip()]
    policy=artifact_rights.load_current_policy()
    paths={}
    for rid,sha in PINS.items():
        hits=[r for r in rows if r.get("record_id")==rid and r.get("sha256")==sha]
        if len(hits)!=1: raise ValueError("ambiguous candidate: "+rid)
        artifact_rights.assert_allowed(hits[0],policy)
        path=base/hits[0]["path"]
        if path.is_symlink() or not path.resolve().is_relative_to((base/".cache/mod-research/artifacts").resolve()):
            raise ValueError("unsafe artifact path")
        if path.stat().st_size>MAX_JAR or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
            raise ValueError("candidate size or hash mismatch: "+rid)
        paths[rid]=path
    tag=inspect_tag(paths["manifest:000136"])
    classes=[("manifest:000148","com.simibubi.create.impl.contraption.BlockMovementChecksImpl",inspect_create),
             ("manifest:000099","tschipp.carryon.common.config.CarryConfig$Common$Blacklist",inspect_carry)]
    for rid,cls,check in classes:
        artifact_rights.assert_allowed({"record_id":rid,"sha256":PINS[rid]},artifact_rights.load_current_policy())
        result=subprocess.run(["javap","-c","-p","-classpath",str(paths[rid]),cls],
                              capture_output=True,text=True,encoding="utf8",errors="replace",timeout=20,check=True)
        if len(result.stdout)>2_000_000: raise ValueError("javap output too large")
        check(result.stdout)
    for rid,path in paths.items():
        if hashlib.sha256(path.read_bytes()).hexdigest()!=PINS[rid] or artifact_rights.load_current_policy()!=policy:
            raise ValueError("candidate or rights policy changed")
    return {"tag":tag,"create_fallback_checks_neoforge_relocation_tag":True,
            "carry_default_forbidden_tiles_mentions_common_tag":True,
            "scope":"Static anchors only; effective datapack tags, config overrides, movement hooks, selected versions and runtime are unverified."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root",default="C:/EoG")
    p.add_argument("--check",action="store_true",required=True)
    args=p.parse_args()
    print(json.dumps(inspect(args.input_root),sort_keys=True))
    print("PASS: relocation static anchors only")
if __name__=="__main__": main()
