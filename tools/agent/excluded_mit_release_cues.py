"""Screen exact excluded-candidate release notes as unverified research leads."""
from __future__ import annotations
import argparse, datetime, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights, excluded_mit_acquire as acquire, release_signal_index as release

REPORT=ROOT/"docs/research/excluded-mit-release-cues.jsonl"
BATCH=ROOT/"docs/research/inspections/excluded-mit-release-cues-20261214.jsonl"


def verified_candidates():
    policy,denied,held512,identities,in_review,rows=acquire.load_context()
    items=acquire.select(rows,policy,denied,held512,identities,in_review)
    verified=acquire.build(items,policy,identities)
    ids={row["record_id"] for row in verified}
    result=[]
    for item in items:
        rid=item["record_id"]
        if rid not in ids:continue
        marker=acquire.RECEIPTS/(rid.replace(":","-")+".json")
        marker_data=json.loads(marker.read_text(encoding="utf-8"))
        path=(ROOT/marker_data["receipt"]).resolve()
        if not path.is_relative_to(acquire.CACHE.resolve()) or not path.is_file():raise ValueError("receipt path outside cache")
        receipt=json.loads(path.read_text(encoding="utf-8"))
        if receipt["record_id"]!=rid or receipt["version_id"]!=item["version_id"] or receipt["project_id"]!=item["project_id"] or receipt["sha256"]!=marker_data["sha256"] or receipt["sha512"]!=item["file"]["sha512"]:
            raise ValueError("receipt identity mismatch")
        artifact_rights.assert_allowed(receipt,policy)
        result.append({"record_id":rid,"sha256":receipt["sha256"],"path":receipt["path"],
                       "project":item["project_id"],"version":item["version_id"],"sha512":receipt["sha512"]})
    if len(result)!=len(verified):raise ValueError("candidate count mismatch")
    return result,identities,policy


class SafeAPIRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        parts=urllib.parse.urlsplit(newurl)
        if parts.scheme!="https" or parts.hostname!="api.modrinth.com" or parts.username or parts.password or parts.fragment:
            raise ValueError("unsafe provider redirect")
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def fetch(rows,policy,client=None):
    release.CACHE.mkdir(parents=True,exist_ok=True)
    by_version={}
    for row in rows:
        artifact_rights.assert_allowed(row,policy)
        by_version.setdefault(row["version"],[]).append(row)
    missing=sorted(vid for vid in by_version if not release.cache_file(vid).exists())
    client=client or urllib.request.build_opener(SafeAPIRedirect())
    for start in range(0,len(missing),release.BATCH_SIZE):
        if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed")
        ids=missing[start:start+release.BATCH_SIZE]
        url="https://api.modrinth.com/v2/versions?"+urllib.parse.urlencode({"ids":json.dumps(ids,separators=(",",":"))})
        req=urllib.request.Request(url,headers={"User-Agent":"EOGResearch/1.0 contact https://github.com/HZK47/Epoch-of-Genesis"})
        for attempt in range(2):
            try:
                with client.open(req,timeout=25) as response:
                    final=urllib.parse.urlsplit(response.geturl())
                    if final.scheme!="https" or final.hostname!="api.modrinth.com":raise ValueError("unexpected provider redirect")
                    raw=response.read(release.MAX_RESPONSE+1)
                break
            except urllib.error.HTTPError as exc:
                if exc.code not in (429,500,502,503,504) or attempt==1:raise
            except (urllib.error.URLError,TimeoutError):
                if attempt==1:raise
            time.sleep(2)
        if len(raw)>release.MAX_RESPONSE:raise ValueError("provider response too large")
        values=json.loads(raw)
        if not isinstance(values,list):raise ValueError("invalid provider response")
        seen=set()
        observed=datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()
        for version in values:
            vid=version.get("id") if isinstance(version,dict) else None
            if vid not in ids or vid in seen:raise ValueError("unexpected or duplicate provider version")
            seen.add(vid)
            if not any(release.matches(row,version) for row in by_version[vid]):
                print("Provider identity or checksum mismatch for",vid,flush=True);continue
            content=json.dumps({"version":version,"request_url":url,"observed_at":observed},sort_keys=True,ensure_ascii=False)+"\n"
            if len(content.encode("utf-8"))>release.MAX_RELEASE:
                print("Provider object too large for",vid,flush=True);continue
            with release.cache_file(vid).open("x",encoding="utf-8",newline="\n") as out:out.write(content)
        print("Fetched",min(start+release.BATCH_SIZE,len(missing)),"of",len(missing),"version IDs",flush=True)


def build(rows,identities,policy):
    candidates=[];overlays={};missing=mismatch=too_large=0
    for row in rows:
        if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed")
        artifact_rights.assert_allowed(row,policy)
        path=release.cache_file(row["version"])
        if not path.exists():
            missing+=1;candidates.append({"type":"candidate","record_id":row["record_id"],"sha256":row["sha256"],"version":row["version"],"status":"cache_missing"});continue
        if path.stat().st_size>release.MAX_RELEASE:raise ValueError("provider version cache too large")
        cached=json.loads(path.read_text(encoding="utf-8"));version=cached.get("version")
        if not release.matches(row,version):
            mismatch+=1;candidates.append({"type":"candidate","record_id":row["record_id"],"sha256":row["sha256"],"version":row["version"],"status":"provider_identity_or_checksum_mismatch"});continue
        note=release.cues(version.get("changelog") or "")
        if note["status"]=="changelog_too_large":too_large+=1
        info={"type":"candidate","record_id":row["record_id"],"sha256":row["sha256"],"project":row["project"],"version":row["version"],
              "source_url":"https://api.modrinth.com/v2/version/"+row["version"],"observed_at":cached["observed_at"],"request_url":cached["request_url"],**note}
        candidates.append(info)
        if not note["categories"] and not note["issue_urls"]:continue
        rid=row["record_id"];original=identities[rid]
        out=overlays.setdefault(rid,{k:original[k] for k in ("record_id","name","research_list","source_link","status")} | {"attempts":[],"findings":[]})
        aid="excluded-mit-release-cues-"+row["version"]+"-"+row["sha256"][:12]
        out["attempts"].append({"attempt_id":aid,"method":"provider_batch_release_note_screen","target":cached["request_url"],"observed_at":cached["observed_at"],
                                "outcome":"success","evidence":"Provider project, version and file SHA-512 match the locally SHA-256/SHA-512-verified excluded candidate."})
        out["findings"].append({"attempt_id":aid,"field":"excluded_candidate_release_note_cues","source_url":info["source_url"],"observed_at":cached["observed_at"],
                                "scope":"Exact unselected excluded candidate; lexical matches and linked URLs are unverified navigation leads, not defects, selection or runtime evidence.",
                                "summary":"Provider release "+str(version.get("version_number"))+" for SHA-256 "+row["sha256"]+" has lexical cue counts "+json.dumps(note["categories"],sort_keys=True,separators=(",",":"))+" and issue/pull URLs "+json.dumps(note["issue_urls"],separators=(",",":"))+". Verify each lead in context."})
    summary={"type":"coverage","schema":"eog-excluded-mit-release-cues/v1","eligible_candidates":len(rows),"cache_missing":missing,
             "provider_mismatch":mismatch,"changelog_too_large":too_large,"records_with_cues":len(overlays),
             "rights_held_record_ids":sorted(policy["record_ids"]),"rights_held_sha256":sorted(policy["sha256"]),
             "scan_incomplete":bool(missing or mismatch or too_large),
             "scope":"Only the verified excluded MIT-declared candidate set; no other catalog or uncatalogued records. Lexical matches and linked issues are leads, not verified defects or runtime results."}
    if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed")
    return [summary]+candidates,[overlays[rid] for rid in sorted(overlays)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--fetch",action="store_true");g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true")
    args=p.parse_args()
    try:
        rows,identities,policy=verified_candidates()
        if args.fetch:
            fetch(rows,policy);return 0
        report,batch=build(rows,identities,policy)
        encode=lambda a:"".join(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n" for x in a)
        rt,bt=encode(report),encode(batch)
        if args.write:
            REPORT.write_text(rt,encoding="utf-8",newline="\n");BATCH.write_text(bt,encoding="utf-8",newline="\n")
            print("Wrote",len(report)-1,"candidate cues and",len(batch),"research records.")
        else:
            if REPORT.read_text(encoding="utf-8").replace("\r\n","\n")!=rt or BATCH.read_text(encoding="utf-8").replace("\r\n","\n")!=bt:
                raise ValueError("release-cue report or batch missing or stale")
            print("Excluded release cues match the verified candidate caches.")
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
