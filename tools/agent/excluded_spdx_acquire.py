"""Acquire excluded-list open-license candidates with the existing guarded downloader."""
from __future__ import annotations
import argparse, copy, datetime, hashlib, json, sys, zipfile
from pathlib import Path

OUT_ROOT=Path(__file__).resolve().parents[2]
BASE=Path("C:/EoG").resolve()
BATCH=OUT_ROOT/"docs/research/inspections/excluded-spdx-artifacts-20261214.jsonl"
RECEIPTS=BASE/".cache/mod-research/excluded-spdx"
ALLOWED=frozenset({"Apache-2.0","BSD-2-Clause","BSD-3-Clause","CC0-1.0","MPL-2.0",
                   "GPL-3.0-only","GPL-3.0-or-later","LGPL-3.0-only","LGPL-3.0-or-later",
                   "LGPL-2.1-only","LGPL-2.1-or-later","AGPL-3.0-only","AGPL-3.0-or-later"})

HELPER_HASHES={
    "excluded_mit_acquire.py":"fad734832885bc36b174d3518f1e9dc0e909dae4d11fd10828006d25d9dde96b",
    "excluded_project_discovery.py":"6a09c12119eacaa6d24fd0e58902fe0802f2c0d98be605d5bf7a66d47a7e6750",
    "artifact_rights.py":"f5663234831011dbdfee09718d2883a2204fa7aec3da5821da63edca0d7961a5",
    "jar_audit.py":"e9e9fd6b7b0c58f7dd93e72355c12b9dbce16aca5d5e30ff8be2feb7290aa964",
    "release_signal_index.py":"8289bc61f2a93d1bf79a14406c2367bc3e48a84d4fb1d4f2e37c8f052bf49792",
    "provider_project_profiles.py":"f722936cf8e1232f665926821e47af698ea5eaee37ae6046d3e62776d2804b23",
}


def verify_toolchain():
    for name,expected in HELPER_HASHES.items():
        source=BASE/"tools/agent"/name
        if not source.is_file():raise ValueError("required acquisition helper missing")
        digest=hashlib.sha256(source.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
        if digest!=expected:raise ValueError("acquisition helper differs from pinned version: "+name)


verify_toolchain()
sys.path.insert(0,str(BASE/"tools/agent"))
import excluded_mit_acquire as core
import artifact_rights, jar_audit


def select(rows,policy,denied,held512,identities,in_review,cache=None):
    eligible=[];licenses={}
    for row in rows:
        profile=row.get("profile",{})
        license_id=profile.get("license_id") if isinstance(profile,dict) else None
        if license_id not in ALLOWED:continue
        item=copy.deepcopy(row)
        item["profile"]["license_id"]="MIT"
        eligible.append(item)
        licenses[item["record_id"]]=license_id
    with_receipts=core.RECEIPTS
    try:
        core.RECEIPTS=RECEIPTS
        selected=core.select(eligible,policy,denied,held512,identities,in_review,cache=cache or core.CACHE)
    finally:
        core.RECEIPTS=with_receipts
    for item in selected:item["provider_license_id"]=licenses[item["record_id"]]
    return selected


def audit_and_record(item,identities,path,sha,size):
    rid=item["record_id"]; source=item["file"]["url"]; stem=rid.replace(":","-")+"--"+sha
    auditpath=core.CACHE/(stem+".audit.json"); receiptpath=core.CACHE/(stem+".json")
    if receiptpath.exists() or auditpath.exists():raise ValueError("refusing existing audit or receipt")
    policy=artifact_rights.load_current_policy()
    artifact_rights.assert_allowed({"record_id":rid,"sha256":sha},policy)
    now=datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    try:
        audit=jar_audit.inspect(path,source_url=source,record_id=rid,max_classes=10000)
        if audit["artifact"]["sha256"]!=sha:raise ValueError("audit digest mismatch")
        if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed during audit")
        status="complete" if not audit["errors"] and not audit["class_scan"]["skipped_due_to_limits"] and not audit["counts"].get("mixin_configs_skipped_due_to_limits",0) else "partial"
        error=None
        with auditpath.open("x",encoding="utf-8",newline="\n") as out:
            json.dump(audit,out,sort_keys=True,ensure_ascii=False);out.write("\n")
        summary=core.compact_audit(audit)
    except artifact_rights.RightsHoldError:raise
    except (OSError,ValueError,KeyError,zipfile.BadZipFile,NotImplementedError,RuntimeError,RecursionError) as exc:
        status="unavailable";error=str(exc)[:300];summary={}
    license_id=item["provider_license_id"]
    receipt={"record_id":rid,"name":identities[rid]["name"],"project_id":item["project_id"],"version_id":item["version_id"],
             "version":item["version_number"],"source_url":source,"checksum_source":"https://api.modrinth.com/v2/version/"+item["version_id"],
             "sha256":sha,"sha512":item["file"]["sha512"],"size_bytes":size,"path":path.relative_to(BASE).as_posix(),
             "provider_project_license_id":license_id,"observed_at":now,"audit_observed_at":now,"audit_status":status,"audit_error":error,
             "audit_path":auditpath.relative_to(BASE).as_posix() if status!="unavailable" else None,
             "audit_sha256":hashlib.sha256(auditpath.read_bytes()).hexdigest() if status!="unavailable" else None,
             "summary":summary,"scope":"Excluded, unselected research candidate; current provider project license is "+license_id+", exact-release and asset terms remain independently unverified. Static outer scan only."}
    with receiptpath.open("x",encoding="utf-8",newline="\n") as out:
        json.dump(receipt,out,ensure_ascii=False,sort_keys=True,indent=2);out.write("\n")
    RECEIPTS.mkdir(parents=True,exist_ok=True)
    if not RECEIPTS.resolve().is_relative_to(BASE):raise ValueError("receipt cache escapes project")
    marker=RECEIPTS/(rid.replace(":","-")+".json")
    with marker.open("x",encoding="utf-8",newline="\n") as out:
        json.dump({"receipt":receiptpath.relative_to(BASE).as_posix(),"sha256":sha,"version_id":item["version_id"]},out,sort_keys=True);out.write("\n")
    return receipt


def license_finding(receipt,aid):
    label=receipt.get("summary",{}).get("declared_license")
    expected=receipt["provider_project_license_id"]
    if isinstance(label,str) and label.strip().casefold()==expected.casefold():return None
    if label is None:
        summary="Provider project lists "+expected+"; the bounded outer audit did not establish a JAR license label. Review exact-release terms before distribution."
    else:
        summary="Provider project lists "+expected+"; the JAR metadata license label is "+json.dumps(label,ensure_ascii=False)+". The labels are not identical; review exact-release and asset terms. This comparison is not a legal conclusion."
    return {"attempt_id":aid,"field":"provider_jar_license_label_review","source_url":receipt["source_url"],
            "observed_at":receipt.get("audit_observed_at",receipt["observed_at"]),
            "scope":"Provider project and exact JAR metadata labels only; no license interpretation or distribution grant established.","summary":summary}


def build(items,policy,identities):
    for item in items:
        marker=RECEIPTS/(item["record_id"].replace(":","-")+".json")
        if not marker.exists():continue
        if marker.is_symlink():raise ValueError("refusing symlink marker")
        obj=json.loads(marker.read_text(encoding="utf-8"))
        path=(BASE/obj["receipt"]).resolve()
        if not path.is_relative_to(core.CACHE.resolve()) or not path.is_file():raise ValueError("receipt path invalid")
        receipt=json.loads(path.read_text(encoding="utf-8"))
        if receipt.get("provider_project_license_id")!=item["provider_license_id"]:raise ValueError("provider license mismatch")
    old_receipts,old_review=core.RECEIPTS,core.license_review_finding
    try:
        core.RECEIPTS=RECEIPTS
        core.license_review_finding=lambda receipt,aid:None
        result=core.build(items,policy,identities)
    finally:
        core.RECEIPTS=old_receipts;core.license_review_finding=old_review
    item_by_id={item["record_id"]:item for item in items}
    for row in result:
        item=item_by_id[row["record_id"]]
        marker=json.loads((RECEIPTS/(row["record_id"].replace(":","-")+".json")).read_text(encoding="utf-8"))
        receipt=json.loads((BASE/marker["receipt"]).read_text(encoding="utf-8"))
        mapping={a["attempt_id"]:a["attempt_id"].replace("excluded-mit-","excluded-spdx-",1) for a in row["attempts"]}
        for attempt in row["attempts"]:attempt["attempt_id"]=mapping[attempt["attempt_id"]]
        for finding in row["findings"]:
            finding["attempt_id"]=mapping[finding["attempt_id"]]
            if finding["field"]=="excluded_mit_artifact_static_audit":finding["field"]="excluded_spdx_artifact_static_audit"
        review=license_finding(receipt,row["findings"][0]["attempt_id"])
        if review is not None:row["findings"].append(review)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fetch",action="store_true");group.add_argument("--write",action="store_true");group.add_argument("--check",action="store_true")
    parser.add_argument("--limit",type=int,default=30);parser.add_argument("--after",default=None)
    args=parser.parse_args()
    try:
        if not 1<=args.limit<=core.MAX_BATCH:raise ValueError("batch limit outside bounds")
        if args.after is not None and (not args.fetch or not core.ID.fullmatch(args.after)):raise ValueError("invalid --after")
        verify_toolchain()
        policy,denied,held512,identities,in_review,rows=core.load_context()
        items=select(rows,policy,denied,held512,identities,in_review)
        if args.fetch:
            old_receipts,old_audit=core.RECEIPTS,core.audit_and_record
            try:
                core.RECEIPTS=RECEIPTS;core.audit_and_record=audit_and_record
                core.fetch([x for x in items if args.after is None or x["record_id"]>args.after],policy,denied,held512,identities,args.limit)
            finally:
                core.RECEIPTS=old_receipts;core.audit_and_record=old_audit
            return 0
        data=build(items,policy,identities)
        text="".join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n" for r in data)
        if args.write:BATCH.write_text(text,encoding="utf-8",newline="\n");print("Wrote",len(data),"research records.")
        else:
            if BATCH.read_text(encoding="utf-8").replace("\r\n","\n")!=text:raise ValueError("SPDX batch missing or stale")
            print("SPDX batch matches rights-checked cached JARs.")
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
