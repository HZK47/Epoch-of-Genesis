"""Validate one hash-pinned Better Fortresses Create template without executing code."""
from __future__ import annotations
import argparse, gzip, hashlib, io, json, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights, jar_audit, structures_arise_nbt_probe as nbt
RECORD = "manifest:000187"
SHA = "5450a64a7036237f449496837e08f3e5b3aa1d7974a10df43944172def75d8ff"
TEMPLATE = "data/betterfortresses/structure/mod_integration/keep_create.nbt"
POOL = "data/betterfortresses/worldgen/template_pool/starts.json"
FILE_HASHES = {TEMPLATE: "b98c3044bfb7e49d3739e098efbeb23a12790475c3922846682dad90d613cf52", POOL: "fee97165f622f114ddf8d53e3676d780bea716c0ddca6a5bc656fb3c68c44535"}
OUTPUT = ROOT / "docs/research/better-fortresses-create-template-evidence.json"

def decode_template(raw):
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
        data = gz.read(nbt.MAX_EXPANDED + 1)
    tree = nbt.parse_nbt(data)
    if not isinstance(tree.get("blocks"), list) or not isinstance(tree.get("palette"), list):
        raise ValueError("Expected structure block and palette lists")
    return {"compressed_bytes": len(raw), "expanded_bytes": len(data), "size": tree.get("size"), "blocks": len(tree["blocks"]), "palette": len(tree["palette"])}

def pool_selection(raw):
    pool = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=nbt.strict_pairs)
    elements = pool.get("elements")
    if not isinstance(elements, list): raise ValueError("Missing pool elements")
    matches = [x for x in elements if isinstance(x,dict) and isinstance(x.get("element"),dict) and x["element"].get("location") == "betterfortresses:mod_integration/keep_create"]
    if len(matches) != 1: raise ValueError("Expected one Create template reference")
    entry = matches[0]; element = entry["element"]
    if element.get("condition") != {"type":"yungsapi:mod_loaded","modid":"create"} or element.get("is_priority") is not True:
        raise ValueError("Unexpected Create pool condition or priority")
    return {"location":element["location"], "condition":element["condition"], "is_priority":element["is_priority"], "weight":entry.get("weight"), "element_type":element.get("element_type")}

def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not (root == ROOT or ROOT.is_relative_to(root)) or not (root / ".git").exists(): raise ValueError("Input root must be project checkout or parent")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    artifact_rights.assert_allowed({"record_id":RECORD,"sha256":SHA}, artifact_rights.load_current_policy())
    p = (root / ".cache/mod-research/artifacts" / ("manifest-000187--" + SHA + ".jar")).resolve(strict=True)
    if not p.is_relative_to(root) or p.stat().st_size > jar_audit.MAX_ARCHIVE: raise ValueError("Candidate outside root or too large")
    def check_sha():
        with p.open("rb") as h:
            if hashlib.file_digest(h,"sha256").hexdigest() != SHA: raise ValueError("Artifact SHA-256 mismatch")
    check_sha()
    contents = {}
    with zipfile.ZipFile(p) as archive:
        infos=archive.infolist();jar_audit.validate_entries(infos)
        for path,expected in FILE_HASHES.items():
            data=jar_audit.read_limited(archive,archive.getinfo(path),nbt.MAX_ZIP_MEMBER)
            if hashlib.sha256(data).hexdigest()!=expected: raise ValueError("Resource SHA-256 mismatch")
            contents[path]=data
        reported_path_present = any(i.filename=="data/betterfortresses/structure/jungle/mod_integration/keep_create.nbt" for i in infos)
    summary=decode_template(contents[TEMPLATE]);selection=pool_selection(contents[POOL]);check_sha()
    return {"schema":"eog-better-fortresses-create-template/v1","record_id":RECORD,"artifact_sha256":SHA,"version":"1.21.1-NeoForge-3.1.5","resource_sha256":FILE_HASHES,"template":summary,"pool_reference":selection,"historically_reported_jungle_path_present":reported_path_present,
            "limitations":["One exact unselected candidate, one template and one pool only; no code, game, loader or world generation executed.",
                           "Successful gzip and bounded NBT syntax parsing does not establish Minecraft loader acceptance, effective datapack precedence, template placement or compatibility.",
                           "The upstream report references a distinct jungle resource path and does not identify an exact Better Fortresses version; no source-to-binary equivalence or fix is implied."]}

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--input-root",type=Path,required=True)
    group=parser.add_mutually_exclusive_group(required=True);group.add_argument("--write",action="store_true");group.add_argument("--check",action="store_true");args=parser.parse_args()
    try:
        result=inspect(args.input_root)
        if args.write:OUTPUT.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n",encoding="utf-8",newline="\n")
        elif json.loads(OUTPUT.read_text(encoding="utf-8"))!=result:raise ValueError("Recorded evidence differs")
        print("PASS: exact Better Fortresses Create template evidence");return 0
    except (ValueError,OSError,KeyError,TypeError,EOFError,zipfile.BadZipFile) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
