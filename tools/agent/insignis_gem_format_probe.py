"""Compare historic Insignis gem shapes with one pinned 1.21.1 Apotheosis candidate."""
from __future__ import annotations
import argparse,collections,hashlib,json,re,subprocess,sys,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights,jar_audit,insignis_legacy_data_probe as legacy
OUT=ROOT/"docs/research/insignis-gem-format-evidence.json"
HIST=legacy.HIST
APOTH=legacy.APOTH
GEMS=legacy.GEMS
GEM_CLASS="dev.shadowsoffire.apotheosis.socket.gem.Gem"
PURITY_CLASS="dev.shadowsoffire.apotheosis.socket.gem.Purity"
MAX_JSON=131072
MAX_DOCS=100
MAX_JAVAP=2*1024*1024
EXPECTED_PURITY=("cracked","chipped","flawed","normal","flawless","perfect")


def codec_anchor(text):
    pattern=r"(?ms)^  private static com\.mojang\.datafixers\.kinds\.App lambda\$static\$0\(.*?(?=^  (?:public|protected|private|static) |\Z)"
    match=re.search(pattern,text)
    if not match:raise ValueError("Gem codec method missing")
    body=match.group(0)
    sequence=(r"getstatic\s+#\d+\s+// Field dev/shadowsoffire/apotheosis/tiers/TieredWeights\.CODEC:[^\n]*\n"
              r"\s*\d+:\s+ldc(?:_w)?\s+#\d+\s+// String weights\s*\n"
              r"\s*\d+:\s+invokevirtual\s+#\d+\s+// Method com/mojang/serialization/MapCodec\.fieldOf:")
    if not re.search(sequence,body):raise ValueError("required weights codec anchor missing")
    return {"method":"lambda$static$0","codec_field":"TieredWeights.CODEC","field":"weights","operation":"MapCodec.fieldOf"}


def purity_anchor(text):
    marker="\n  static {};"
    if marker not in text:raise ValueError("Purity static initializer missing")
    body=text.split(marker,1)[1]
    found=re.findall(r"// String (cracked|chipped|flawed|normal|flawless|perfect)\s*$",body,re.M)
    if tuple(found)!=EXPECTED_PURITY:raise ValueError("Purity values changed")
    return found


def shapes(documents):
    values=set();operations=set();roots=collections.Counter()
    def visit(obj):
        if isinstance(obj,dict):
            for key,value in obj.items():
                if key=="values" and isinstance(value,dict):values.update(value)
                if key=="operation" and isinstance(value,str):operations.add(value)
                visit(value)
        elif isinstance(obj,list):
            for value in obj:visit(value)
    for doc in documents:
        if not isinstance(doc,dict):raise ValueError("gem JSON is not an object")
        roots.update(doc.keys());visit(doc)
    return {"documents":len(documents),"root_keys":dict(sorted(roots.items())),"value_keys":sorted(values),"operations":sorted(operations)}


def inputs(root,policy):
    result={}
    for row in (HIST,APOTH):
        rid,sha,relative=row
        artifact_rights.assert_allowed({"record_id":rid,"sha256":sha},policy)
        p=(root/relative).resolve(strict=True)
        if not p.is_relative_to(root) or not p.is_file() or p.stat().st_size>100*1024*1024:raise ValueError("candidate path or size invalid")
        with p.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=sha:raise ValueError("candidate digest mismatch")
        result[rid]=p
    return result


def disassemble(jar,clazz):
    p=subprocess.run(["javap","-c","-p","-classpath",str(jar),clazz],capture_output=True,text=True,timeout=30)
    if p.returncode or len(p.stdout.encode("utf8"))>MAX_JAVAP:raise ValueError("bounded javap failed")
    return p.stdout


def inspect(base):
    root=Path(base).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root/".git").exists():raise ValueError("input root must contain this worktree and Git repository")
    artifact_rights.POLICY_PATH=root/"docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH=root/"docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH=root/"docs/research/artifact-acquisition-backlog.jsonl"
    policy=artifact_rights.load_current_policy();paths=inputs(root,policy)
    olddocs=[];newdocs=[];member_hashes={}
    with zipfile.ZipFile(paths[HIST[0]]) as archive:
        jar_audit.validate_entries(archive.infolist())
        for name in GEMS:
            data=jar_audit.read_limited(archive,archive.getinfo(name),MAX_JSON)
            member_hashes[name]=hashlib.sha256(data).hexdigest()
            olddocs.append(json.loads(data))
    with zipfile.ZipFile(paths[APOTH[0]]) as archive:
        jar_audit.validate_entries(archive.infolist())
        names=sorted(i.filename for i in archive.infolist() if i.filename.startswith("data/") and "/gems/" in i.filename and i.filename.endswith(".json"))
        if not names or len(names)>MAX_DOCS:raise ValueError("target gem count outside bounds")
        for name in names:
            data=jar_audit.read_limited(archive,archive.getinfo(name),MAX_JSON)
            newdocs.append(json.loads(data))
        class_hashes={}
        for name in (GEM_CLASS,PURITY_CLASS):
            data=jar_audit.read_limited(archive,archive.getinfo(name.replace(".","/")+".class"),2*1024*1024)
            class_hashes[name]=hashlib.sha256(data).hexdigest()
    old=shapes(olddocs);new=shapes(newdocs)
    if old["root_keys"].get("weights",0)!=0 or old["root_keys"].get("weight",0)!=len(olddocs):raise ValueError("historic weights shape changed")
    if new["root_keys"].get("weights",0)!=len(newdocs):raise ValueError("target weights shape changed")
    codec=codec_anchor(disassemble(paths[APOTH[0]],GEM_CLASS))
    purities=purity_anchor(disassemble(paths[APOTH[0]],PURITY_CLASS))
    if artifact_rights.load_current_policy()!=policy:raise ValueError("rights policy changed during inspection")
    inputs(root,policy)
    return {"schema":"eog-insignis-gem-format/v1","historical_sha256":HIST[1],"target_apotheosis_sha256":APOTH[1],
            "historical_members_sha256":member_hashes,"historical":old,"target":new,"target_gem_paths":names,
            "target_class_sha256":class_hashes,"target_gem_codec_anchor":codec,"target_purity_initializers":purities,
            "scope":"Historic unselected Forge add-on and one unselected target Apotheosis candidate only. JSON shapes and static bytecode are not a codec execution, complete loader test, migration, compatibility or runtime proof. No mod or Minecraft code is run."}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--input-root",type=Path,required=True)
    group=p.add_mutually_exclusive_group(required=True);group.add_argument("--write",action="store_true");group.add_argument("--check",action="store_true")
    args=p.parse_args()
    try:
        result=inspect(args.input_root)
        if args.write:OUT.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8",newline="\n")
        elif json.loads(OUT.read_text(encoding="utf-8"))!=result:raise ValueError("saved evidence differs")
        print("PASS: historical Insignis and exact Apotheosis gem shapes and codec anchors.")
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
