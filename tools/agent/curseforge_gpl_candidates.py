"""Acquire four explicit CurseForge GPL/LGPL research candidates without execution."""
import argparse, hashlib, json, sys, urllib.request
from pathlib import Path

OUT = Path(__file__).resolve().parents[2]
BASE = Path("C:/EoG").resolve()
sys.path.insert(0, str(BASE / "tools/agent"))
import artifact_rights, research_fetch, jar_audit, excluded_mit_acquire

TARGETS = {
 "excluded:000430": ("Alchemistry", "1.21.1-2.4.5", "293425", "8234610", "alchemistry-1.21.1-2.4.5.jar", 3724994, "GPLv2"),
 "excluded:000432": ("Colony Autopilot", "1.4", "1609517", "9804091", "colonyautopilot-1.4.jar", 1077140, "GPLv3"),
 "excluded:000602": ("Colonies at War", "0.4.3-beta", "1694248", "10291036", "colonies_at_war-0.4.3.jar", 1444176, "GPLv3"),
 "excluded:000606": ("All The Arcanist Gear", "21.3.2", "1094032", "6928639", "allthearcanistgear-1.21.1-21.3.2.jar", 375904, "LGPLv3"),
}
CACHE = BASE / ".cache/mod-research/artifacts"
MARKERS = BASE / ".cache/mod-research/curseforge-gpl"
BATCH = OUT / "docs/research/inspections/curseforge-gpl-candidates-20261214.jsonl"

def links(target):
    name, version, project, fileid, filename, size, license_id = target
    start = "https://www.curseforge.com/api/v1/mods/" + project + "/files/" + fileid + "/download"
    cdn = "https://mediafilez.forgecdn.net/files/" + fileid[:-3] + "/" + str(int(fileid[-3:])) + "/" + filename
    page = "https://www.curseforge.com/minecraft/mc-mods/" + {"293425":"alchemistry","1609517":"colonyautopilot","1694248":"colonies-at-war-walls-and-warfare-for-minecolonies","1094032":"all-the-arcanist-gear"}[project] + "/files/" + fileid
    return start, cdn, page

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("unexpected CDN redirect")

def initial_hash(rid, target):
    policy = artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id": rid, "sha256": "0"*64}, policy)
    _, url, _ = links(target)
    req = urllib.request.Request(url, headers={"User-Agent":"EOG-Research/1.0"})
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=20) as response:
        if response.geturl() != url or response.status != 200: raise ValueError("unexpected CDN identity")
        content = response.read(target[5]+1)
    if len(content) != target[5]: raise ValueError("unexpected candidate size")
    sha = hashlib.sha256(content).hexdigest()
    artifact_rights.assert_allowed({"record_id": rid, "sha256": sha}, artifact_rights.load_current_policy())
    if artifact_rights.load_current_policy() != policy: raise ValueError("rights policy changed")
    return sha

def acquire(rid, target):
    name, version, project, fileid, filename, size, license_id = target
    sha = initial_hash(rid, target)
    _, url, page = links(target)
    spec = {"record_id":rid,"name":name,"version":version,"url":url,"sha256":sha,
            "checksum_source":page,
            "scope":"Excluded, unselected source-less identity candidate; official CurseForge file page and URL, locally computed SHA-256 only; no independent provider checksum. No installation or redistribution."}
    receipt = research_fetch.fetch(spec, root=BASE, max_bytes=size, timeout=20, deadline_seconds=60)
    path = BASE / receipt["path"]
    policy=artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id":rid,"sha256":sha},policy)
    audit=jar_audit.inspect(path, source_url=url, record_id=rid, max_classes=10000)
    if audit["artifact"]["sha256"] != sha or artifact_rights.load_current_policy()!=policy:
        raise ValueError("artifact or policy changed during audit")
    auditpath=CACHE / (rid.replace(":","-")+"--"+sha+".audit.json")
    payload=json.dumps(audit,sort_keys=True,ensure_ascii=False,indent=2)+"\n"
    if auditpath.exists():
        if auditpath.read_text(encoding="utf8")!=payload:raise ValueError("existing audit differs")
    else:auditpath.write_text(payload,encoding="utf8",newline="\n")
    MARKERS.mkdir(parents=True,exist_ok=True)
    marker=MARKERS/(rid.replace(":","-")+".json")
    data={"receipt":path.with_suffix(".json").relative_to(BASE).as_posix(),"audit":auditpath.relative_to(BASE).as_posix(),"audit_sha256":hashlib.sha256(auditpath.read_bytes()).hexdigest(),"provider_project_license":license_id,"file_page":page,"initial_api_url":links(target)[0],"observed_at":receipt["observed_at"]}
    if marker.exists():
        if json.loads(marker.read_text(encoding="utf8"))!=data:raise ValueError("existing marker differs")
    else:marker.write_text(json.dumps(data,sort_keys=True)+"\n",encoding="utf8",newline="\n")
    print(rid,sha,"classes",audit["class_scan"]["scanned"],"errors",len(audit["errors"]))

def build():
    identities={r["record_id"]:r for r in map(json.loads,(BASE/"docs/research/research-findings.jsonl").read_text(encoding="utf8").splitlines())}
    output=[]
    for rid,target in TARGETS.items():
        artifact_rights.assert_allowed({"record_id":rid,"sha256":"0"*64},artifact_rights.load_current_policy())
        marker=MARKERS/(rid.replace(":","-")+".json")
        if not marker.is_file() or marker.is_symlink():raise ValueError("marker missing")
        m=json.loads(marker.read_text(encoding="utf8"))
        raw_rp=BASE/m["receipt"]
        if raw_rp.is_symlink():raise ValueError("receipt symlink")
        rp=raw_rp.resolve()
        if not rp.is_relative_to(CACHE.resolve()) or not rp.is_file():raise ValueError("receipt invalid")
        if m["provider_project_license"]!=target[6] or m["file_page"]!=links(target)[2] or m["initial_api_url"]!=links(target)[0]:raise ValueError("marker provenance mismatch")
        receipt=json.loads(rp.read_text(encoding="utf8"))
        sha=receipt["sha256"];artifact_rights.assert_allowed({"record_id":rid,"sha256":sha},artifact_rights.load_current_policy())
        raw_path=BASE/receipt["path"];raw_ap=BASE/m["audit"]
        if raw_path.is_symlink() or raw_ap.is_symlink():raise ValueError("cache symlink")
        path=raw_path.resolve(); ap=raw_ap.resolve()
        stem=rid.replace(":","-")+"--"+sha
        if path!=CACHE.resolve()/(stem+".jar") or rp!=CACHE.resolve()/(stem+".json") or ap!=CACHE.resolve()/(stem+".audit.json"):raise ValueError("noncanonical cache path")
        if not path.is_file() or not ap.is_file():raise ValueError("cache path invalid")
        if hashlib.sha256(path.read_bytes()).hexdigest()!=sha or hashlib.sha256(ap.read_bytes()).hexdigest()!=m["audit_sha256"]:raise ValueError("cache digest mismatch")
        if receipt["record_id"]!=rid or receipt["name"]!=target[0] or receipt["version"]!=target[1] or receipt["source_url"]!=links(target)[1] or receipt["checksum_source"]!=links(target)[2] or receipt["size_bytes"]!=target[5]:raise ValueError("receipt identity mismatch")
        audit=json.loads(ap.read_text(encoding="utf8"))
        if audit["artifact"]["sha256"]!=sha or audit["artifact"]["record_id_supplied"]!=rid or audit["artifact"]["source_url_supplied"]!=links(target)[1]:raise ValueError("audit identity mismatch")
        compact=excluded_mit_acquire.compact_audit(audit)
        stamp=m["observed_at"];aid="curseforge-gpl-"+target[3]+"-20261214"
        attempt={"attempt_id":aid,"method":"official_file_download_local_hash_and_static_audit","target":receipt["source_url"],"observed_at":stamp,"outcome":"success","evidence":"Exact CurseForge project/file page and CDN path identified; bytes matched a repeated local SHA-256 download and bounded static audit. No independent provider checksum was available."}
        summary="Official CurseForge project "+target[2]+" file "+target[3]+" ("+target[1]+") identifies an unselected NeoForge 1.21.1 candidate; official CDN bytes locally hash SHA-256 "+sha+" and size "+str(target[5])+". No independent provider hash was established. Bounded outer audit summary: "+json.dumps(compact,sort_keys=True,ensure_ascii=True,separators=(",",":"))+"."
        finding={"attempt_id":aid,"field":"curseforge_candidate_static_audit","source_url":receipt["source_url"],"observed_at":stamp,"scope":"Source-less excluded-list matching-name candidate, exact provider file; local hash, no provider checksum, selection, installation, distribution or runtime behavior. Provider project label "+target[6]+"; exact-release and asset terms independently unverified.","summary":summary}
        attempts=[attempt];findings=[finding]
        release_notes={
            "excluded:000432":"The 1.4 publisher notes require MineColonies 1.1.1403 or newer and warn that an older install's persistent growth-plan config is not replaced by creating a new world. They claim a fix for a previously duplicated town hall; do not infer behavior in EoG.",
            "excluded:000602":"The 0.4.3 publisher notes claim sawmill and stonemason workers now know the wall recipes automatically; they report that 0.4.2 required manual supply or teaching for those blocks. Exact pack behavior remains untested.",
        }
        if rid in release_notes:
            note_id="curseforge-release-"+target[3]+"-20261214"
            attempts.append({"attempt_id":note_id,"method":"official_exact_release_notes_review","target":m["file_page"],"observed_at":stamp,"outcome":"success","evidence":"Read the official exact-file release notes, preserving publisher claims and historical scope."})
            findings.append({"attempt_id":note_id,"field":"curseforge_versioned_compatibility_notes","source_url":m["file_page"],"observed_at":stamp,"scope":"Publisher claim for an unselected excluded-list candidate; no EoG runtime or version selection.","summary":release_notes[rid]})
        r=identities[rid]
        output.append({k:r[k] for k in ("record_id","name","research_list","source_link")} | {"status":"in_progress","attempts":attempts,"findings":findings})
    return "".join(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n" for x in output)

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("action",choices=["fetch","write","check"]);args=parser.parse_args()
    if args.action=="fetch":
        for rid,target in TARGETS.items():acquire(rid,target)
    else:
        text=build()
        if args.action=="write":BATCH.write_text(text,encoding="utf8",newline="\n");print("Wrote",len(TARGETS),"records")
        elif BATCH.read_text(encoding="utf8")!=text:raise ValueError("batch mismatch")
        else:print("Checked",len(TARGETS),"records")
if __name__=="__main__":main()
