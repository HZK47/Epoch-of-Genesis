"""Index bounded, checksum-matched Modrinth release-note cues without executing mods.

Keywords and linked issue numbers are navigation leads, not verified behavior.
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys, urllib.parse, urllib.request, zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights

CATALOG = ROOT / "docs/research/artifact-catalog.jsonl"
RESEARCH = ROOT / "docs/research/research-findings.jsonl"
CACHE = ROOT / ".cache/mod-research/release-cues"
REPORT = ROOT / "docs/research/artifact-release-cues.jsonl"
BATCH = ROOT / "docs/research/inspections/creator-release-cues-20261214.jsonl"
MAX_CATALOG = 64 * 1024 * 1024
MAX_RESPONSE = 8 * 1024 * 1024
MAX_RELEASE = 1024 * 1024
MAX_NOTES = 262144
MAX_ARCHIVE_TOTAL = 8 * 1024 * 1024 * 1024
BATCH_SIZE = 30
ID = re.compile(r"^[A-Za-z0-9]{8}$")
SHA512 = re.compile(r"^[a-f0-9]{128}$")
SOURCE = re.compile(r"/maven/maven/modrinth/([A-Za-z0-9]{8})/([A-Za-z0-9]{8})/|/data/([A-Za-z0-9]{8})/versions/([A-Za-z0-9]{8})/")
URL = re.compile(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/(?:issues|pull)/[0-9]+", re.I)
CATEGORIES = {
    "crash_or_hang": re.compile(r"\b(?:crash(?:es|ed|ing)?|exception|deadlock|hang|freeze|freezing)\b", re.I),
    "loss_or_duplication": re.compile(r"\b(?:dupe|dupes|duplication|duplicat(?:e|ed|ion)|item loss|data loss|corrupt(?:ion|ed)?)\b", re.I),
    "save_or_world": re.compile(r"\b(?:save(?:s|d|ing)?|worldgen|world generation|chunk|chunks|worlds?)\b", re.I),
    "dependency_or_loader": re.compile(r"\b(?:dependenc(?:y|ies)|loader|neoforge|forge|fabric|library)\b", re.I),
    "compatibility_or_integration": re.compile(r"\b(?:compat(?:ibility)?|incompatib(?:le|ility)|integration|integrations)\b", re.I),
    "data_or_recipe": re.compile(r"\b(?:data ?packs?|recipes?|tags?|registr(?:y|ies))\b", re.I),
}

def read_jsonl(path, limit=MAX_CATALOG):
    if path.stat().st_size > limit:
        raise ValueError("input size limit exceeded")
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]

def select(rows, policy):
    selected, held = [], 0
    seen = set()
    for row in rows:
        if not row.get("record_id", "").startswith("manifest:"):
            continue
        try:
            artifact_rights.assert_allowed(row, policy)
        except artifact_rights.RightsHoldError:
            held += 1
            continue
        match = SOURCE.search(row.get("source_url", ""))
        sha512 = row.get("upstream_checksum")
        if not match or row.get("upstream_checksum_algorithm") != "sha512" or not isinstance(sha512, str) or not SHA512.fullmatch(sha512):
            continue
        project, version = (match.group(1), match.group(2)) if match.group(1) else (match.group(3), match.group(4))
        if not ID.fullmatch(project) or not ID.fullmatch(version):
            raise ValueError("invalid provider identity")
        ident = (row["record_id"], row["sha256"], version)
        if ident in seen:
            raise ValueError("duplicate candidate identity")
        seen.add(ident)
        selected.append(dict(record_id=row["record_id"], sha256=row["sha256"], path=row["path"],
                             project=project, version=version, sha512=sha512))
    return sorted(selected, key=lambda x:(x["record_id"],x["sha256"],x["version"])), held

def matches(row, version):
    return (isinstance(version,dict) and version.get("id")==row["version"]
            and version.get("project_id")==row["project"]
            and isinstance(version.get("files"),list)
            and any(isinstance(f,dict) and isinstance(f.get("hashes"),dict)
                    and f["hashes"].get("sha512")==row["sha512"] for f in version["files"]))

def cues(text):
    if not isinstance(text,str):
        raise ValueError("release changelog must be text")
    encoded = text.encode("utf-8")
    if len(encoded) > MAX_NOTES:
        return {"status":"changelog_too_large","bytes":len(encoded),"changelog_sha256":hashlib.sha256(encoded).hexdigest(),"categories":{},"issue_urls":[],"urls_truncated":False}
    found = sorted(set(URL.findall(text)))
    return {"status":"ok" if text.strip() else "empty_changelog","bytes":len(encoded),
            "changelog_sha256":hashlib.sha256(encoded).hexdigest(),
            "categories":{k:min(999,len(p.findall(text))) for k,p in CATEGORIES.items() if p.search(text)},
            "issue_urls":found[:8],"urls_truncated":len(found)>8}

def cache_file(vid):
    if not ID.fullmatch(vid):
        raise ValueError("invalid version id")
    return CACHE / (vid + ".json")

def fetch(selected):
    CACHE.mkdir(parents=True,exist_ok=True)
    missing = sorted({r["version"] for r in selected if not cache_file(r["version"]).exists()})
    requested = 0
    by_version={}
    for row in selected: by_version.setdefault(row["version"],[]).append(row)
    for offset in range(0,len(missing),BATCH_SIZE):
        ids=missing[offset:offset+BATCH_SIZE]
        url="https://api.modrinth.com/v2/versions?"+urllib.parse.urlencode({"ids":json.dumps(ids,separators=(",",":"))})
        req=urllib.request.Request(url,headers={"User-Agent":"EOGResearch/1.0 contact https://github.com/HZK47/Epoch-of-Genesis"})
        with urllib.request.urlopen(req,timeout=20) as response:
            raw=response.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:
            raise ValueError("provider response too large")
        obj=json.loads(raw)
        if not isinstance(obj,list):
            raise ValueError("invalid provider response")
        ids_seen=set()
        now=datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        for version in obj:
            vid=version.get("id") if isinstance(version,dict) else None
            if vid not in ids or vid in ids_seen:
                raise ValueError("unexpected or duplicate provider version")
            ids_seen.add(vid)
            if not any(matches(row,version) for row in by_version[vid]):
                print("Provider identity or checksum mismatch for",vid,flush=True)
                continue
            content=json.dumps({"version":version,"request_url":url,"observed_at":now},sort_keys=True,ensure_ascii=False)
            if len(content.encode("utf-8"))>MAX_RELEASE:
                print("Provider object too large for",vid,flush=True)
                continue
            path=cache_file(vid)
            with path.open("x",encoding="utf-8",newline="\n") as handle:
                handle.write(content+"\n")
        requested += len(ids)
        print("Fetched",requested,"of",len(missing),"version IDs",flush=True)
    return len(missing)

def build(selected,held,identities,policy,not_eligible=0):
    results=[];overlays={};archive_total=0;missing=0;mismatch=0
    for row in selected:
        artifact_rights.assert_allowed(row,policy)
        path=(ROOT/row["path"]).resolve()
        if not path.is_relative_to((ROOT/".cache/mod-research/artifacts").resolve()) or not path.is_file():
            raise ValueError("candidate path outside artifact cache")
        archive_total+=path.stat().st_size
        if archive_total>MAX_ARCHIVE_TOTAL:
            raise ValueError("aggregate archive byte limit exceeded")
        with path.open("rb") as handle:
            if hashlib.file_digest(handle,"sha256").hexdigest()!=row["sha256"]:
                raise ValueError("candidate SHA-256 mismatch: "+row["record_id"])
        path=cache_file(row["version"])
        if not path.exists():
            missing+=1
            results.append(dict(type="candidate",**row,status="cache_missing"))
            continue
        if path.stat().st_size>MAX_RELEASE:
            raise ValueError("cached provider object too large")
        cached=json.loads(path.read_text(encoding="utf-8"))
        version=cached.get("version")
        if not matches(row,version):
            mismatch+=1
            results.append(dict(type="candidate",**row,status="provider_identity_or_sha512_mismatch"))
            continue
        note=cues(version.get("changelog") or "")
        info=dict(type="candidate",**row,version_number=version.get("version_number"),
                  source_url="https://api.modrinth.com/v2/version/"+row["version"],
                  observed_at=cached["observed_at"],request_url=cached["request_url"],**note)
        results.append(info)
        if note["categories"] or note["issue_urls"]:
            rid=row["record_id"]
            original=identities[rid]
            out=overlays.setdefault(rid,{k:original[k] for k in ("record_id","name","research_list","source_link","status")} | {"attempts":[],"findings":[]})
            aid="release-cues-"+row["version"]+"-"+row["sha256"][:12]
            out["attempts"].append(dict(attempt_id=aid,method="provider_batch_release_note_screen",target=cached["request_url"],observed_at=cached["observed_at"],outcome="success",evidence="Provider returned this exact version and a file SHA-512 matching the recorded, locally SHA-256-verified candidate."))
            summary="Exact unselected provider release "+str(version.get("version_number"))+" (version ID "+row["version"]+", SHA-256 "+row["sha256"]+") has lexical release-note cues "+json.dumps(note["categories"],sort_keys=True,separators=(",",":"))+" and linked issue or pull URLs "+json.dumps(note["issue_urls"],separators=(",",":"))+". These are navigation leads, not verified defects or behavior."
            out["findings"].append(dict(attempt_id=aid,field="creator_release_note_cues",source_url=info["source_url"],observed_at=cached["observed_at"],scope="Exact candidate provider note; keyword matches and linked URLs are not independently verified, selected, or runtime-tested.",summary=summary))
    coverage={"type":"coverage","schema":"eog-creator-release-cues/v1","eligible_candidates":len(selected),
              "rights_held_skipped":held,"not_eligible_candidates":not_eligible,"catalog_manifest_candidates":len(selected)+held+not_eligible,"cache_missing":missing,"provider_mismatch":mismatch,
              "candidate_rows":len(results),"records_with_cues":len(overlays),
              "scope":"Only hash-matched Modrinth releases with SHA-512 in the catalog. Lexical matches may be false positives; no selected version, compatibility or runtime behavior is established by keyword detection.",
              "scan_incomplete":bool(held or not_eligible or missing or mismatch or any(r.get("status")=="changelog_too_large" for r in results))}
    return [coverage]+results, [overlays[k] for k in sorted(overlays)]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument("--fetch",action="store_true");g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true")
    a=p.parse_args()
    try:
        rows=read_jsonl(CATALOG);policy=artifact_rights.load_current_policy();selected,held=select(rows,policy)
        if a.fetch:
            print("Fetched missing provider IDs:",fetch(selected));return 0
        identities={r["record_id"]:r for r in read_jsonl(RESEARCH)}
        manifest_count=sum(1 for row in rows if row.get("record_id","").startswith("manifest:"))
        report,batch=build(selected,held,identities,policy,manifest_count-len(selected)-held)
        encode=lambda rows:"".join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n" for r in rows)
        report_text,batch_text=encode(report),encode(batch)
        if a.write:
            REPORT.write_text(report_text,encoding="utf-8",newline="\n");BATCH.write_text(batch_text,encoding="utf-8",newline="\n")
            print("Wrote",len(report)-1,"candidate cues and",len(batch),"research records.")
        else:
            if REPORT.read_text(encoding="utf-8").replace("\r\n","\n")!=report_text or BATCH.read_text(encoding="utf-8").replace("\r\n","\n")!=batch_text:
                raise ValueError("Release cue outputs missing or stale")
            print("Release cue report and batch match cached provider inputs.")
        return 0
    except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":
    raise SystemExit(main())
