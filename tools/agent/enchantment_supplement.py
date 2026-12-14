"""Research the exact non-primary NeoForge supplement; never install a mod."""
import argparse, hashlib, io, json, sys, tomllib, zipfile
from pathlib import Path

OUT=Path(__file__).resolve().parents[2]
BASE=Path("C:/EoG").resolve()
sys.path.insert(0,str(BASE/"tools/agent"))
import excluded_spdx_acquire as spdx
from excluded_spdx_acquire import core, artifact_rights
from excluded_mit_acquire import discovery

RID="excluded:000418"
PID="TIo1UXXV"
VID="JaJl8XSj"
FILENAME="more-enchantment-info-0.4.2-neoforge-game-21.1.jar"
SHA512="53f7ff1f411e2f917f36c6679f5a5c2143d5b0240a10cc415420d985a696d8ababf34eab9c3a6bbe20b225a571892b01537d21f85897a05b0df1b734158bce20"
URL="https://cdn.modrinth.com/data/"+PID+"/versions/"+VID+"/"+FILENAME
MARKERS=BASE/".cache/mod-research/excluded-supplement"
BATCH=OUT/"docs/research/inspections/enchantment-supplement-20261214.jsonl"

def select_provider(data, policy, denied, held512):
    if RID in policy["record_ids"] or PID in denied or SHA512 in held512:
        raise artifact_rights.RightsHoldError("held identity or checksum")
    if not isinstance(data,dict) or data.get("id")!=VID or data.get("project_id")!=PID or data.get("version_number")!="0.4.2":
        raise ValueError("provider release identity mismatch")
    if "neoforge" not in data.get("loaders",[]) or "1.21.1" not in data.get("game_versions",[]):
        raise ValueError("provider loader/game filter mismatch")
    files=[x for x in data.get("files",[]) if isinstance(x,dict) and x.get("filename")==FILENAME]
    if len(files)!=1:raise ValueError("supplement missing or ambiguous")
    f=files[0]
    if f.get("primary") is not False or f.get("url")!=URL or f.get("hashes",{}).get("sha512")!=SHA512:
        raise ValueError("supplement metadata mismatch")
    size=f.get("size")
    if isinstance(size,bool) or not isinstance(size,int) or not 0<size<=core.MAX_FILE:
        raise ValueError("invalid supplement size")
    return {"record_id":RID,"project_id":PID,"version_id":VID,"version_number":"0.4.2",
            "provider_license_id":"CC-BY-SA-4.0",
            "file":{"filename":FILENAME,"url":URL,"sha512":SHA512,"primary":False}},size

def context():
    spdx.verify_toolchain()
    policy,denied,held512,identities,in_review,rows=core.load_context()
    matches=[r for r in rows if r.get("record_id")==RID]
    if len(matches)!=1 or matches[0].get("project_id")!=PID or matches[0].get("profile",{}).get("license_id")!="CC-BY-SA-4.0":
        raise ValueError("provider profile identity or license changed")
    return policy,denied,held512,identities

def verified_receipt(policy,identities):
    marker=MARKERS/(RID.replace(":","-")+".json")
    if marker.is_symlink() or not marker.is_file() or marker.stat().st_size>65536:raise ValueError("invalid marker")
    obj=json.loads(marker.read_text(encoding="utf8"))
    path=(BASE/obj["receipt"]).resolve()
    cache=core.CACHE.resolve()
    if not path.is_relative_to(cache) or not path.is_file() or path.stat().st_size>1024*1024:raise ValueError("invalid receipt path")
    receipt=json.loads(path.read_text(encoding="utf8"))
    if receipt.get("record_id")!=RID or receipt.get("project_id")!=PID or receipt.get("version_id")!=VID or receipt.get("source_url")!=URL or receipt.get("sha512")!=SHA512 or receipt.get("provider_project_license_id")!="CC-BY-SA-4.0" or receipt.get("name")!=identities[RID]["name"]:
        raise ValueError("receipt identity mismatch")
    sha=receipt["sha256"]
    if obj.get("sha256")!=sha or obj.get("version_id")!=VID:raise ValueError("marker mismatch")
    artifact_rights.assert_allowed({"record_id":RID,"sha256":sha},policy)
    jar=BASE/receipt["path"]
    if jar.is_symlink() or not jar.resolve().is_relative_to(cache) or not jar.is_file() or jar.stat().st_size!=receipt["size_bytes"] or jar.stat().st_size>core.MAX_FILE:raise ValueError("invalid candidate path")
    data=jar.read_bytes()
    if hashlib.sha256(data).hexdigest()!=sha or hashlib.sha512(data).hexdigest()!=SHA512:raise ValueError("candidate digest mismatch")
    if receipt["audit_status"]!="complete":raise ValueError("static audit incomplete")
    audit=(BASE/receipt["audit_path"]).resolve()
    if not audit.is_relative_to(cache) or not audit.is_file() or audit.stat().st_size>20*1024*1024:raise ValueError("invalid audit path")
    if hashlib.sha256(audit.read_bytes()).hexdigest()!=receipt["audit_sha256"]:raise ValueError("audit hash mismatch")
    if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("policy changed")
    return receipt

def verify_primary_nested(policy, receipt):
    primary_sha="c01b127336ca27bf17dddbd645714cb77f2be4b1a421f41efa581ae2458e6649"
    nested_sha="b1cb41b8cf5cb172b37cf91d406df48392b6cda5a23e9750a6b27fc20644afed"
    artifact_rights.assert_allowed({"record_id":RID,"sha256":primary_sha},policy)
    jar=core.CACHE/("excluded-000418--"+primary_sha+".jar")
    if jar.is_symlink() or not jar.is_file() or jar.stat().st_size>core.MAX_FILE:raise ValueError("invalid primary JAR")
    b=jar.read_bytes()
    if hashlib.sha256(b).hexdigest()!=primary_sha:raise ValueError("primary JAR digest mismatch")
    artifact_rights.assert_allowed({"record_id":RID,"sha256":primary_sha},artifact_rights.load_current_policy())
    with zipfile.ZipFile(io.BytesIO(b)) as outer:
        infos=[x for x in outer.infolist() if x.filename=="META-INF/jars/more-enchantment-info-0.4.2-neoforge-merged.jar"]
        if len(infos)!=1 or infos[0].file_size>2_000_000:raise ValueError("missing or oversized nested JAR")
        nested=outer.read(infos[0])
    if hashlib.sha256(nested).hexdigest()!=nested_sha:raise ValueError("nested JAR digest mismatch")
    with zipfile.ZipFile(io.BytesIO(nested)) as inner:
        infos=[x for x in inner.infolist() if x.filename=="META-INF/neoforge.mods.toml"]
        if len(infos)!=1 or infos[0].file_size>65536:raise ValueError("nested metadata missing or oversized")
        meta=tomllib.loads(inner.read(infos[0]).decode("utf8"))
    if meta.get("modLoader")!="klf" or meta.get("loaderVersion")!="[1,)" or [x.get("modId") for x in meta.get("mods",[])]!=["more_enchantment_info"]:
        raise ValueError("nested loader identity mismatch")
    if [m.get("modId") for m in receipt["summary"]["mods"]]!=["more_enchantment_info"]:
        raise ValueError("supplement loader identity mismatch")
    if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("policy changed during nested read")
    return nested_sha


def batch(receipt, identity):
    now=receipt["observed_at"]
    aid="enchantment-neoforge-supplement-20261214"
    summary="Provider version JaJl8XSj labels the NeoForge 21.1 JAR as non-primary supplemental content. Exact CDN bytes match provider SHA-512 "+SHA512+" and local SHA-256 "+receipt["sha256"]+"; bounded outer static audit completed. Its outer NeoForge metadata declares mod ID more_enchantment_info, loader klf [1,), two Minecraft dependency ranges [1.20.1,) and [1.21,), and optional preloading_tricks. The separately hashed NeoForge JAR nested inside the primary wrapper declares the same mod ID and loader; installing both may duplicate identity, but actual loading is untested. This does not establish installation, runtime behavior, selection or distribution permission."
    return {k:identity[k] for k in ("record_id","name","research_list","source_link")} | {
      "status":"in_progress",
      "attempts":[{"attempt_id":aid,"method":"official_supplemental_artifact_static_audit","target":URL,"observed_at":now,"outcome":"success","evidence":"Matched exact non-primary filename, provider release/project, loader and game filters, size and SHA-512; calculated SHA-256 and completed a bounded rights-aware static outer audit."}],
      "findings":[{"attempt_id":aid,"field":"neoforge_supplement_candidate","source_url":URL,"observed_at":now,"scope":"Unselected excluded-list non-primary exact candidate; source and asset terms, actual loader compatibility, pack selection and runtime behavior remain unverified.","summary":summary}]}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["fetch","write","check"])
    args=parser.parse_args()
    policy,denied,held512,identities=context()
    if args.action=="fetch":
        data,error=discovery.get_json("https://api.modrinth.com/v2/version/"+VID)
        if error:raise ValueError("provider API unavailable: "+error)
        item,size=select_provider(data,policy,denied,held512)
        path,sha,actual=core.download(item,size,policy,denied,held512)
        old=spdx.RECEIPTS
        try:
            spdx.RECEIPTS=MARKERS
            spdx.audit_and_record(item,identities,path,sha,actual)
        finally:spdx.RECEIPTS=old
        print("Fetched exact supplemental JAR",sha,actual)
        return
    receipt=verified_receipt(policy,identities)
    value=json.dumps(batch(receipt,identities[RID]),ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n"
    if args.action=="write":BATCH.write_text(value,encoding="utf8",newline="\n");print("Wrote evidence")
    elif BATCH.read_text(encoding="utf8").replace("\r\n","\n")!=value:raise ValueError("batch differs")
    else:print("Supplement evidence and hashes verified")

if __name__=="__main__":main()
