"""Verify two exact excluded candidate audit exceptions without running mod code."""
from __future__ import annotations
import argparse,copy,hashlib,json,os,re,subprocess,sys,tempfile,tomllib,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights,jar_audit,artifact_mixin_targets,mixin_injection_parser

OUT=ROOT/"docs/research/excluded-sparse-amber-evidence.json"
SPARSE=("excluded:000458","5aca0b33c0c83154810bbdd8ddc0d3e6a3e4591577274e2d27c10de0b45f2a45")
AMBER=("excluded:000546","754b763aa4e005ebfdbc477831bd9036d78574f157aba661aa8d42755af50386")
MIXIN=".tools/gradle/caches/modules-2/files-2.1/net.fabricmc/sponge-mixin/0.16.4+mixin.0.8.7/26d01f0567ab46e9ca0d2ed89d0ecc11aadbd433/sponge-mixin-0.16.4+mixin.0.8.7.jar"
POM=".tools/gradle/caches/modules-2/files-2.1/net.neoforged/neoforge/21.1.268/2b4200986f5d042eed68a796f78652da289cde82/neoforge-21.1.268.pom"
MIXIN_SHA="921a2ca066d82d15d2939efd5eb22754e308db74b1e4277130a76625c3638dfd"
POM_SHA="1d6549cba5815ae58eecf0cfabc75f4381239fd66e5c221cc160aabeab7d0680"
IMAGE="sparsestructures.png"
LIMIT=256*1024


def digest_file(path,expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=expected:raise ValueError("input SHA-256 mismatch")
    return path


def checked(root,relative,expected):
    path=(root/relative).resolve(strict=True)
    if not path.is_relative_to(root) or not path.is_file():raise ValueError("input outside project")
    return digest_file(path,expected)


def sparse_guard(infos):
    try:jar_audit.validate_entries(infos)
    except ValueError as exc:
        if str(exc)!="Archive member exceeds safe inspection limit":raise
    else:raise ValueError("expected generic guard rejection absent")
    images=[i for i in infos if i.filename==IMAGE]
    if len(images)!=1 or (images[0].file_size,images[0].compress_size)!=(8403342,95995):raise ValueError("pinned image metadata differs")
    if sum(i.file_size for i in infos)>jar_audit.MAX_TOTAL_UNPACKED:raise ValueError("archive expanded size exceeded")
    if images[0].file_size>max(1,images[0].compress_size)*jar_audit.MAX_RATIO:raise ValueError("image ratio exceeded")
    clones=[]
    for info in infos:
        item=copy.copy(info)
        if info is images[0]:item.file_size=jar_audit.MAX_METADATA
        clones.append(item)
    jar_audit.validate_entries(clones)
    return {"name":IMAGE,"declared_size":images[0].file_size,"compressed_size":images[0].compress_size,"content_read":False}


def read_entry(z,name):
    matches=[i for i in z.infolist() if i.filename==name]
    if len(matches)!=1 or name==IMAGE:raise ValueError("entry missing, duplicated, or disallowed")
    return jar_audit.read_limited(z,matches[0],LIMIT)


def default_values(data):
    text=data.decode("utf-8")
    spread=re.findall(r'(?m)^\s*"spreadFactor"\s*:\s*(\d+)\s*,',text)
    salt=re.findall(r'(?m)^\s*"idBasedSalt"\s*:\s*(true|false)\s*,',text)
    if len(spread)!=1 or len(salt)!=1:raise ValueError("default config anchors differ")
    return {"spreadFactor":int(spread[0]),"idBasedSalt":salt[0]=="true"}


def examine(root):
    root=root.resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root/".git").exists():raise ValueError("input root must contain this worktree and Git repository")
    artifact_rights.POLICY_PATH=root/"docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH=root/"docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH=root/"docs/research/artifact-acquisition-backlog.jsonl"
    policy=artifact_rights.load_current_policy()
    for rid,sha in (SPARSE,AMBER):artifact_rights.assert_allowed({"record_id":rid,"sha256":sha},policy)
    def artifact(pair):
        rid,sha=pair
        return checked(root,".cache/mod-research/artifacts/"+rid.replace(":","-")+"--"+sha+".jar",sha)
    sparse=artifact(SPARSE);amber=artifact(AMBER)
    mixin=checked(root,MIXIN,MIXIN_SHA);pom=checked(root,POM,POM_SHA)
    ns={"m":"http://maven.apache.org/POM/4.0.0"}
    deps=ET.parse(pom).findall(".//m:dependency",ns)
    if not any(x.findtext("m:groupId",namespaces=ns)=="net.fabricmc" and x.findtext("m:artifactId",namespaces=ns)=="sponge-mixin" and x.findtext("m:version",namespaces=ns)=="0.16.4+mixin.0.8.7" for x in deps):raise ValueError("pinned NeoForge Mixin dependency absent")
    with zipfile.ZipFile(sparse) as z:
        image=sparse_guard(z.infolist())
        metadata=tomllib.loads(read_entry(z,"META-INF/neoforge.mods.toml").decode("utf-8"))
        configs={n:json.loads(read_entry(z,n)) for n in ("sparsestructures.mixins.json","sparsestructures.neoforge.mixins.json")}
        defaults=default_values(read_entry(z,"sparse-structures-default-config.json5"))
        classes={}
        for name in ("FixLocateDistance","PushSpreadLimit","MakeStructuresSparse"):
            data=read_entry(z,"io/github/maxencedc/sparsestructures/mixin/"+name+".class")
            classes[name]={"targets":artifact_mixin_targets.class_targets(data)["targets"],"injections":mixin_injection_parser.injections(data)}
    with zipfile.ZipFile(amber) as z:
        jar_audit.validate_entries(z.infolist())
        data=read_entry(z,"amber.neoforge.mixins.json")
        try:json.loads(data)
        except json.JSONDecodeError:strict="rejected"
        else:raise ValueError("expected strict-JSON rejection absent")
    with tempfile.TemporaryDirectory(prefix="excluded-mixin-",dir=ROOT/".tmp") as tmp:
        src=ROOT/"tools/agent/MixinJsonProbe.java"
        compile_run=subprocess.run(["javac","-proc:none","-cp",str(mixin),"-d",tmp,str(src)],capture_output=True,text=True,timeout=30)
        if compile_run.returncode:raise ValueError("representative probe compilation failed")
        process=subprocess.run(["java","-cp",tmp+os.pathsep+str(mixin),"MixinJsonProbe"],input=data,capture_output=True,timeout=30)
        if process.returncode or len(process.stdout)>256*1024:raise ValueError("representative parser failed")
        parsed=json.loads(process.stdout.decode("utf-8"))
        if parsed.get("status")!="parsed":raise ValueError("representative parser did not parse")
    if artifact_rights.load_current_policy()!=policy:raise ValueError("rights policy changed during inspection")
    digest_file(sparse,SPARSE[1]);digest_file(amber,AMBER[1])
    return {"schema":"eog-excluded-sparse-amber/v1",
        "sparse":{"record_id":SPARSE[0],"sha256":SPARSE[1],"unread_image":image,
                  "mod_id":metadata["mods"][0]["modId"],"version":metadata["mods"][0]["version"],
                  "license":metadata["license"],"dependencies":metadata["dependencies"],
                  "config_names":sorted(configs),"defaults":defaults,"mixin_classes":classes},
        "amber":{"record_id":AMBER[0],"sha256":AMBER[1],"config_sha256":hashlib.sha256(data).hexdigest(),
                 "strict_json":strict,"representative_shaded_gson":parsed},
        "mixin_sha256":MIXIN_SHA,"neoforge_pom_sha256":POM_SHA,
        "probe_source_sha256_lf":hashlib.sha256((ROOT/"tools/agent/MixinJsonProbe.java").read_bytes().replace(b"\r\n",b"\n")).hexdigest(),
        "scope":"Pinned unselected candidates only. Sparse logo data is not read, generic guard is unchanged, and Amber uses representative Gson deserialization, not full MixinConfig or loader/application. No mod or game code is run."}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--input-root",type=Path,default=ROOT)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true");a=p.parse_args()
    try:
        (ROOT/".tmp").mkdir(exist_ok=True)
        result=examine(a.input_root)
        if a.write:OUT.write_text(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8",newline="\n");print("Wrote excluded candidate evidence.")
        elif json.loads(OUT.read_text(encoding="utf-8"))==result:print("Excluded candidate evidence matches.")
        else:raise ValueError("recorded evidence differs")
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
