"""Acquire bounded, MIT-declared excluded research candidates; never install mods."""
from __future__ import annotations
import argparse, datetime, hashlib, json, os, re, sys, tempfile, time, urllib.error, urllib.parse, urllib.request, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights, excluded_project_discovery as discovery, jar_audit, release_signal_index as research

REPORT=ROOT/"docs/research/excluded-project-discovery.jsonl"
BATCH=ROOT/"docs/research/inspections/excluded-mit-artifacts-20261214.jsonl"
CACHE=ROOT/".cache/mod-research/artifacts"
RECEIPTS=ROOT/".cache/mod-research/excluded-mit"
MAX_FILE=64*1024*1024
MAX_TOTAL=512*1024*1024
MAX_BATCH=50
MAX_REPORT=32*1024*1024
VID=re.compile(r"^[A-Za-z0-9]{8}$")
SHA512=re.compile(r"^[a-f0-9]{128}$")
ID=re.compile(r"^excluded:[0-9]{6}$")


def load_context():
    catalog=research.read_jsonl(artifact_rights.CATALOG_PATH)
    backlog=research.read_jsonl(artifact_rights.BACKLOG_PATH)
    records=research.read_jsonl(research.RESEARCH)
    policy=artifact_rights.load_current_policy()
    denied=discovery.held_projects(catalog+backlog,policy,records)
    held512={r.get("upstream_checksum") for r in catalog+backlog
             if (r["record_id"] in policy["record_ids"] or r.get("sha256") in policy["sha256"])
             and r.get("upstream_checksum_algorithm")=="sha512"}
    expected,_=discovery.build(ROOT/".cache/mod-research/excluded-discovery",discovery.select(records,policy),denied)
    expected_text="".join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n" for r in expected)
    if REPORT.read_text(encoding="utf-8").replace("\r\n","\n")!=expected_text:
        raise ValueError("excluded project discovery report is stale")
    identities={r["record_id"]:r for r in records}
    in_review={r["record_id"] for r in catalog+backlog}
    rows=research.read_jsonl(REPORT,MAX_REPORT)
    if not rows or rows[0].get("schema")!="eog-excluded-project-discovery/v1":
        raise ValueError("provider discovery report is invalid")
    return policy,denied,held512,identities,in_review,rows[1:]


def select(rows,policy,denied,held512,identities,in_review,cache=CACHE):
    result=[]
    for row in rows:
        rid=row.get("record_id",""); pid=row.get("project_id")
        if row.get("status")!="ok" or not ID.fullmatch(rid): continue
        if rid not in identities or identities[rid]["research_list"]!="excluded": raise ValueError("unknown excluded record")
        if rid in policy["record_ids"] or pid in denied or rid in in_review: continue
        if not isinstance(pid,str) or not VID.fullmatch(pid): raise ValueError("invalid project ID")
        if row.get("profile",{}).get("id")!=pid or row["profile"].get("license_id")!="MIT": continue
        versions=row.get("versions")
        if not isinstance(versions,list) or not versions: continue
        version=versions[0]
        vid=version.get("id")
        if not isinstance(vid,str) or not VID.fullmatch(vid): continue
        if "neoforge" not in version.get("loaders",[]) or "1.21.1" not in version.get("game_versions",[]): continue
        files=[f for f in version.get("files",[]) if isinstance(f,dict) and f.get("primary") is True and isinstance(f.get("filename"),str) and f["filename"].lower().endswith(".jar")]
        if len(files)!=1: continue
        file=files[0]; sha=file.get("sha512"); url=file.get("url")
        if not isinstance(sha,str) or not SHA512.fullmatch(sha) or sha in held512: continue
        if not isinstance(url,str): continue
        parts=urllib.parse.urlsplit(url)
        if parts.scheme!="https" or parts.hostname!="cdn.modrinth.com" or parts.username or parts.password or parts.query or parts.fragment: continue
        if not parts.path.startswith("/data/"+pid+"/versions/"+vid+"/"): continue
        marker=RECEIPTS/(rid.replace(":","-")+".json")
        if marker.is_symlink(): raise ValueError("refusing symlink marker")
        if marker.exists():
            result.append({"record_id":rid,"project_id":pid,"version_id":vid,"version_number":version.get("version_number"),"file":file})
            continue
        if cache.exists() and any(cache.glob(rid.replace(":","-")+"--*.jar")): continue
        result.append({"record_id":rid,"project_id":pid,"version_id":vid,"version_number":version.get("version_number"),"file":file})
    return sorted(result,key=lambda r:r["record_id"])


def verify_provider(item,data):
    if not isinstance(data,dict) or data.get("id")!=item["version_id"] or data.get("project_id")!=item["project_id"]: raise ValueError("provider version identity mismatch")
    if discovery.profiles.clean_text(data.get("version_number"),200)!=item["version_number"]: raise ValueError("provider version label mismatch")
    if "neoforge" not in data.get("loaders",[]) or "1.21.1" not in data.get("game_versions",[]): raise ValueError("provider version filter mismatch")
    f=item["file"]
    matches=[x for x in data.get("files",[]) if isinstance(x,dict) and x.get("primary") is True and isinstance(x.get("filename"),str) and " ".join(x["filename"].split())==f["filename"] and x.get("url")==f["url"] and isinstance(x.get("hashes"),dict) and x["hashes"].get("sha512")==f["sha512"]]
    if len(matches)!=1: raise ValueError("provider primary file mismatch")
    size=matches[0].get("size")
    if isinstance(size,bool) or not isinstance(size,int) or not 0<size<=MAX_FILE: raise ValueError("provider file size unavailable or exceeds bound")
    return size


class SafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        target=urllib.parse.urlsplit(newurl)
        if target.scheme!="https" or target.hostname!="cdn.modrinth.com" or target.username or target.password or target.query or target.fragment:
            raise ValueError("unsafe download redirect")
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def compact_audit(audit):
    metadata=audit["loader_metadata"]
    neo=metadata.get("META-INF/neoforge.mods.toml")
    legacy=metadata.get("META-INF/mods.toml")
    selected=neo if isinstance(neo,dict) else legacy if isinstance(legacy,dict) else {}
    mods=selected.get("mods",[])
    if not isinstance(mods,list):mods=[]
    compact_mods=[{k:m[k][:200] for k in ("modId","version","displayName") if isinstance(m.get(k),str)} for m in mods[:30] if isinstance(m,dict)]
    dependencies=selected.get("dependencies",{})
    dependency_text=json.dumps(dependencies,ensure_ascii=False,sort_keys=True,separators=(",",":"))
    counts=audit["counts"]
    keys=sorted(counts)
    errors=audit["errors"]
    declared=selected.get("license")
    return {"archive_entries":audit["archive"]["entries"],"metadata_files":sorted(metadata),
            "declared_license":declared[:200] if isinstance(declared,str) else None,
            "mods":compact_mods,"mods_truncated":len(mods)>30,
            "dependencies_excerpt":dependency_text[:3000],"dependencies_truncated":len(dependency_text)>3000,
            "counts":{key:counts[key] for key in keys[:100]},"counts_truncated":len(keys)>100,
            "nested_archives_uninspected":len(audit["indicators"].get("nested_archives",[])),
            "class_scan":audit["class_scan"],
            "audit_errors":[{"entry":str(e.get("entry",""))[:512],"error":str(e.get("error",""))[:512]} for e in errors[:10]],
            "audit_errors_truncated":len(errors)>10}


def download(item,expected_size,policy,denied,held512,opener=None):
    rid=item["record_id"]; file=item["file"]
    if rid in policy["record_ids"] or item["project_id"] in denied or file["sha512"] in held512:
        raise artifact_rights.RightsHoldError("held record, project or SHA-512 alias")
    CACHE.mkdir(parents=True,exist_ok=True)
    if not CACHE.resolve().is_relative_to(ROOT): raise ValueError("cache escapes project")
    client=opener or urllib.request.build_opener(SafeRedirect())
    request=urllib.request.Request(file["url"],headers={"User-Agent":"EOGResearch/1.0 contact https://github.com/HZK47/Epoch-of-Genesis"})
    fd,name=tempfile.mkstemp(prefix=".excluded-mit-",suffix=".part",dir=CACHE)
    temp=Path(name)
    try:
        sha256=hashlib.sha256(); sha512=hashlib.sha512(); total=0; deadline=time.monotonic()+90
        with os.fdopen(fd,"wb") as out,client.open(request,timeout=25) as response:
            final=urllib.parse.urlsplit(response.geturl())
            if final.scheme!="https" or final.hostname!="cdn.modrinth.com" or final.username or final.password or final.query or final.fragment: raise ValueError("unexpected download redirect")
            while True:
                if time.monotonic()>deadline: raise TimeoutError("download deadline")
                block=response.read(min(1024*1024,MAX_FILE+1-total))
                if not block: break
                total+=len(block)
                if total>MAX_FILE: raise ValueError("file byte limit exceeded")
                sha256.update(block); sha512.update(block); out.write(block)
        if total!=expected_size or sha512.hexdigest()!=file["sha512"]: raise ValueError("provider size or SHA-512 mismatch")
        digest=sha256.hexdigest()
        live_policy=artifact_rights.load_current_policy()
        if live_policy!=policy:raise ValueError("rights policy changed during download")
        artifact_rights.assert_allowed({"record_id":rid,"sha256":digest},live_policy)
        if not zipfile.is_zipfile(temp): raise ValueError("provider file is not a ZIP/JAR")
        dest=CACHE/(rid.replace(":","-")+"--"+digest+".jar")
        if dest.is_symlink(): raise ValueError("refusing symlink destination")
        if dest.exists():
            raise ValueError("destination already exists; refusing overwrite")
        os.replace(temp,dest)
        return dest,digest,total
    finally:
        if temp.exists():temp.unlink()


def audit_and_record(item,identities,path,sha,size):
    rid=item["record_id"]; source=item["file"]["url"]; stem=rid.replace(":","-")+"--"+sha
    auditpath=CACHE/(stem+".audit.json")
    receiptpath=CACHE/(stem+".json")
    if receiptpath.exists() or auditpath.exists():raise ValueError("refusing existing audit or receipt")
    now=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    policy=artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id":rid,"sha256":sha},policy)
    try:
        audit=jar_audit.inspect(path,source_url=source,record_id=rid,max_classes=10000)
        if audit["artifact"]["sha256"]!=sha:raise ValueError("audit digest mismatch")
        if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed during audit")
        audit_status="complete" if not audit["errors"] and not audit["class_scan"]["skipped_due_to_limits"] and not audit["counts"].get("mixin_configs_skipped_due_to_limits",0) else "partial"
        error=None
        with auditpath.open("x",encoding="utf-8",newline="\n") as out:json.dump(audit,out,sort_keys=True,ensure_ascii=False);out.write("\n")
        summary=compact_audit(audit)
    except artifact_rights.RightsHoldError:
        raise
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,NotImplementedError,RuntimeError,RecursionError) as exc:
        audit_status="unavailable";error=str(exc)[:300];summary={}
    receipt={"record_id":rid,"name":identities[rid]["name"],"project_id":item["project_id"],"version_id":item["version_id"],
             "version":item["version_number"],"source_url":source,"checksum_source":"https://api.modrinth.com/v2/version/"+item["version_id"],
             "sha256":sha,"sha512":item["file"]["sha512"],"size_bytes":size,"path":path.relative_to(ROOT).as_posix(),
             "provider_project_license_id":"MIT","observed_at":now,"audit_observed_at":now,"audit_status":audit_status,"audit_error":error,
             "audit_path":auditpath.relative_to(ROOT).as_posix() if audit_status!="unavailable" else None,
             "audit_sha256":hashlib.sha256(auditpath.read_bytes()).hexdigest() if audit_status!="unavailable" else None,
             "summary":summary,"scope":"Excluded, unselected research candidate; current provider project license is MIT, exact-release terms and distribution rights remain independently unverified. Static outer scan only."}
    with receiptpath.open("x",encoding="utf-8",newline="\n") as out:json.dump(receipt,out,ensure_ascii=False,sort_keys=True,indent=2);out.write("\n")
    RECEIPTS.mkdir(parents=True,exist_ok=True)
    marker=RECEIPTS/(rid.replace(":","-")+".json")
    with marker.open("x",encoding="utf-8",newline="\n") as out:json.dump({"receipt":receiptpath.relative_to(ROOT).as_posix(),"sha256":sha,"version_id":item["version_id"]},out,sort_keys=True);out.write("\n")
    return receipt


def fetch(items,policy,denied,held512,identities,limit):
    RECEIPTS.mkdir(parents=True,exist_ok=True)
    if not RECEIPTS.resolve().is_relative_to(ROOT):raise ValueError("receipt cache escapes project")
    downloaded=0; processed=0; total=0
    for item in items:
        marker=RECEIPTS/(item["record_id"].replace(":","-")+".json")
        if marker.exists():continue
        if processed>=limit:break
        processed+=1
        if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed")
        if item["file"]["sha512"] in held512:raise artifact_rights.RightsHoldError("held SHA-512 alias")
        if item["record_id"] in policy["record_ids"]:raise artifact_rights.RightsHoldError("held record")
        url="https://api.modrinth.com/v2/version/"+item["version_id"]
        data,error=discovery.get_json(url)
        if error:
            print(item["record_id"],"provider unavailable:",error,flush=True);continue
        try:
            size=verify_provider(item,data)
            if total+size>MAX_TOTAL:
                print("Aggregate download budget reached",flush=True);break
            total+=size
            for attempt in range(2):
                try:
                    path,sha,actual=download(item,size,policy,denied,held512)
                    break
                except urllib.error.HTTPError as exc:
                    if exc.code not in (429,500,502,503,504) or attempt==1:raise
                except (urllib.error.URLError,TimeoutError):
                    if attempt==1:raise
                time.sleep(2)
            receipt=audit_and_record(item,identities,path,sha,actual)
            downloaded+=1
            print(item["record_id"],"downloaded",actual,"bytes; outer audit",receipt["audit_status"],flush=True)
        except artifact_rights.RightsHoldError:
            raise
        except (OSError,ValueError,TimeoutError,KeyError,zipfile.BadZipFile) as exc:
            print(item["record_id"],"unresolved:",str(exc)[:200],flush=True)
    print("Verified downloads",downloaded,"bytes",total,flush=True)


def expand_audits(items,policy,identities,limit):
    improved=0; processed=0
    for item in items:
        rid=item["record_id"]; marker=RECEIPTS/(rid.replace(":","-")+".json")
        if not marker.exists():continue
        obj=json.loads(marker.read_text(encoding="utf-8"))
        receiptpath=(ROOT/obj["receipt"]).resolve()
        if not receiptpath.is_relative_to(CACHE.resolve()) or not receiptpath.is_file():raise ValueError("receipt path outside cache")
        receipt=json.loads(receiptpath.read_text(encoding="utf-8"))
        if receipt.get("audit_status")!="partial" or not receipt.get("summary",{}).get("class_scan",{}).get("skipped_due_to_limits"):continue
        if processed>=limit:break
        processed+=1
        if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed")
        build([item],policy,identities)
        jar=(ROOT/receipt["path"]).resolve()
        artifact_rights.assert_allowed({"record_id":rid,"sha256":receipt["sha256"]},policy)
        expanded=jar.with_suffix(".expanded.audit.json")
        if expanded.exists() or expanded.is_symlink():
            print(rid,"expanded audit already exists; preserving it",flush=True);continue
        audit=jar_audit.inspect(jar,source_url=receipt["source_url"],record_id=rid,max_classes=10000)
        if audit["artifact"]["sha256"]!=receipt["sha256"]:raise ValueError("expanded audit digest mismatch")
        if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed during audit")
        previous=receipt["summary"]
        new=compact_audit(audit)
        if new["class_scan"]["skipped_due_to_limits"]>=previous["class_scan"]["skipped_due_to_limits"] or len(audit["errors"])>len(previous["audit_errors"]):
            print(rid,"expanded audit did not improve coverage",flush=True);continue
        with expanded.open("x",encoding="utf-8",newline="\n") as out:json.dump(audit,out,sort_keys=True,ensure_ascii=False);out.write("\n")
        receipt["previous_audit_path"]=receipt["audit_path"];receipt["previous_audit_sha256"]=receipt["audit_sha256"]
        receipt["audit_path"]=expanded.relative_to(ROOT).as_posix()
        receipt["audit_sha256"]=hashlib.sha256(expanded.read_bytes()).hexdigest()
        receipt["audit_observed_at"]=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
        receipt["summary"]=new
        receipt["audit_status"]="complete" if not audit["errors"] and not audit["class_scan"]["skipped_due_to_limits"] and not audit["counts"].get("mixin_configs_skipped_due_to_limits",0) else "partial"
        fd,tmp=tempfile.mkstemp(prefix=".receipt-expanded-",suffix=".tmp",dir=CACHE)
        try:
            with os.fdopen(fd,"w",encoding="utf-8",newline="\n") as out:json.dump(receipt,out,ensure_ascii=False,sort_keys=True,indent=2);out.write("\n")
            os.replace(tmp,receiptpath)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
        improved+=1
        print(rid,"expanded audit",receipt["audit_status"],"skipped",new["class_scan"]["skipped_due_to_limits"],flush=True)
    print("Expanded audits",improved,flush=True)


def validate_previous_audit(receipt):
    previous_path=receipt.get("previous_audit_path")
    if not previous_path:return
    old=(ROOT/previous_path).resolve()
    if not old.is_relative_to(CACHE.resolve()) or not old.is_file() or old.stat().st_size>64*1024*1024:
        raise ValueError("previous audit path or size invalid")
    oldbytes=old.read_bytes()
    if hashlib.sha256(oldbytes).hexdigest()!=receipt.get("previous_audit_sha256"):
        raise ValueError("previous audit digest mismatch")
    audit=json.loads(oldbytes)
    if audit["artifact"]["sha256"]!=receipt["sha256"]:
        raise ValueError("previous audit candidate mismatch")
    if audit["class_scan"]["skipped_due_to_limits"]<=receipt["summary"]["class_scan"]["skipped_due_to_limits"]:
        raise ValueError("expanded audit did not improve class coverage")


def license_review_finding(receipt,attempt_id):
    label=receipt.get("summary",{}).get("declared_license")
    if isinstance(label,str) and label.strip().casefold() in ("mit","mit license","mit-license"):
        return None
    if label is None:
        summary="Provider project lists MIT; the bounded outer audit did not establish a JAR license label. Review exact-release terms before any distribution."
    else:
        summary="Provider project lists MIT; the JAR metadata license label is "+json.dumps(label,ensure_ascii=False)+". The label is not a simple MIT label; review exact-release and asset terms. This comparison is not a legal conclusion."
    return {"attempt_id":attempt_id,"field":"provider_jar_license_label_review","source_url":receipt["source_url"],
            "observed_at":receipt.get("audit_observed_at",receipt["observed_at"]),
            "scope":"Provider project and exact JAR metadata labels only; no license interpretation or distribution grant established.","summary":summary}


def build(items,policy,identities):
    result=[]
    for item in items:
        rid=item["record_id"]; marker=RECEIPTS/(rid.replace(":","-")+".json")
        if not marker.exists():continue
        if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed")
        obj=json.loads(marker.read_text(encoding="utf-8"))
        path=(ROOT/obj["receipt"]).resolve()
        if not path.is_relative_to(CACHE.resolve()) or not path.is_file():raise ValueError("receipt path outside cache")
        receipt=json.loads(path.read_text(encoding="utf-8"))
        if (receipt["record_id"]!=rid or receipt["project_id"]!=item["project_id"] or receipt["version_id"]!=item["version_id"]
            or receipt["version"]!=item["version_number"] or receipt["sha256"]!=obj["sha256"] or receipt["sha512"]!=item["file"]["sha512"]
            or receipt["source_url"]!=item["file"]["url"] or receipt["checksum_source"]!="https://api.modrinth.com/v2/version/"+item["version_id"]
            or receipt["name"]!=identities[rid]["name"]):raise ValueError("receipt identity mismatch")
        artifact_rights.assert_allowed({"record_id":rid,"sha256":receipt["sha256"]},policy)
        if receipt["audit_status"] not in ("complete","partial","unavailable"):raise ValueError("unknown audit status")
        if receipt["audit_status"]!="unavailable":
            auditpath=(ROOT/receipt["audit_path"]).resolve()
            if not auditpath.is_relative_to(CACHE.resolve()) or not auditpath.is_file() or auditpath.stat().st_size>64*1024*1024:
                raise ValueError("audit path or size invalid")
            auditbytes=auditpath.read_bytes()
            if hashlib.sha256(auditbytes).hexdigest()!=receipt["audit_sha256"]:raise ValueError("audit digest mismatch")
            audit=json.loads(auditbytes)
            if audit["artifact"]["sha256"]!=receipt["sha256"] or compact_audit(audit)!=receipt["summary"]:raise ValueError("audit summary mismatch")
            expected_status="complete" if not audit["errors"] and not audit["class_scan"]["skipped_due_to_limits"] and not audit["counts"].get("mixin_configs_skipped_due_to_limits",0) else "partial"
            if receipt["audit_status"]!=expected_status:raise ValueError("audit status mismatch")
        elif receipt["summary"] or receipt["audit_path"] or receipt["audit_sha256"]:
            raise ValueError("unavailable audit contains unverified summary")
        validate_previous_audit(receipt)
        jar=(ROOT/receipt["path"]).resolve()
        if not jar.is_relative_to(CACHE.resolve()) or not jar.is_file() or jar.stat().st_size!=receipt["size_bytes"]:raise ValueError("candidate path or size mismatch")
        sha256=hashlib.sha256();sha512=hashlib.sha512()
        with jar.open("rb") as stream:
            for block in iter(lambda:stream.read(1024*1024),b""):
                sha256.update(block);sha512.update(block)
        if sha256.hexdigest()!=receipt["sha256"] or sha512.hexdigest()!=receipt["sha512"]:raise ValueError("cached candidate digest mismatch")
        original=identities[rid]
        aid="excluded-mit-artifact-"+item["version_id"]+"-20261214"
        scope=receipt["scope"]+" The candidate is not selected, installed, runtime tested, or licensed for redistribution by this observation."
        summary="Provider project "+item["project_id"]+" version "+item["version_id"]+" ("+str(item["version_number"])+") downloaded from the official CDN; provider SHA-512 "+receipt["sha512"]+" verified and local SHA-256 "+receipt["sha256"]+" calculated. Cache "+receipt["path"]+"; outer audit "+receipt["audit_status"]+". Static summary: "+json.dumps(receipt["summary"],ensure_ascii=False,sort_keys=True,separators=(",",":"))+"."
        out={k:original[k] for k in ("record_id","name","research_list","source_link","status")}
        out["attempts"]=[{"attempt_id":aid,"method":"download_official_artifact","target":receipt["source_url"],"observed_at":receipt["observed_at"],"outcome":"success","evidence":"Provider version identity, primary file, size and SHA-512 verified; local SHA-256 recorded before bounded static outer audit."}]
        finding_aid=aid
        if receipt.get("previous_audit_path"):
            finding_aid="excluded-mit-expanded-audit-"+item["version_id"]+"-20261214"
            out["attempts"].append({"attempt_id":finding_aid,"method":"bounded_static_audit","target":receipt["source_url"],"observed_at":receipt["audit_observed_at"],"outcome":"success","evidence":"Rechecked both artifact hashes, retained the earlier audit, and expanded the bounded outer class scan to at most 10,000 classes."})
        out["findings"]=[{"attempt_id":finding_aid,"field":"excluded_mit_artifact_static_audit","source_url":receipt["source_url"],"observed_at":receipt.get("audit_observed_at",receipt["observed_at"]),"scope":scope,"summary":summary}]
        review=license_review_finding(receipt,finding_aid)
        if review is not None:out["findings"].append(review)
        result.append(out)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--fetch",action="store_true");g.add_argument("--expand-audits",action="store_true");g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true")
    p.add_argument("--limit",type=int,default=30)
    p.add_argument("--after",default=None,help="For fetch only, resume after this excluded record ID")
    args=p.parse_args()
    try:
        if not 1<=args.limit<=MAX_BATCH:raise ValueError("batch limit outside bounds")
        if args.after is not None and (not args.fetch or not ID.fullmatch(args.after)):raise ValueError("--after requires fetch and an excluded record ID")
        policy,denied,held512,identities,in_review,rows=load_context()
        items=select(rows,policy,denied,held512,identities,in_review)
        if args.fetch:
            fetch([x for x in items if args.after is None or x["record_id"]>args.after],policy,denied,held512,identities,args.limit);return 0
        if args.expand_audits:expand_audits(items,policy,identities,args.limit);return 0
        batch=build(items,policy,identities)
        text="".join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n" for r in batch)
        if args.write:BATCH.write_text(text,encoding="utf-8",newline="\n");print("Wrote",len(batch),"research records.")
        else:
            if BATCH.read_text(encoding="utf-8").replace("\r\n","\n")!=text:raise ValueError("excluded MIT batch missing or stale")
            print("Excluded MIT batch matches rights-checked cached JARs.")
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
