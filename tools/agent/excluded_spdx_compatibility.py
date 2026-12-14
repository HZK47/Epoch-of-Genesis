"""Screen audited SPDX-labeled excluded candidates against catalog dependency metadata."""
from __future__ import annotations
import argparse, collections, datetime, hashlib, json, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import excluded_mit_compatibility as existing
import excluded_spdx_acquire as spdx

REPORT=ROOT/"docs/research/excluded-spdx-compatibility.jsonl"
BATCH=ROOT/"docs/research/inspections/excluded-spdx-compatibility-20261214.jsonl"

def make_batch(rows,new,identities,observed):
    result=existing.make_batch(rows,new,identities,observed)
    for entry in result:
        for attempt in entry["attempts"]:
            attempt["attempt_id"]=attempt["attempt_id"].replace("excluded-mit-dependency-screen-","excluded-spdx-dependency-screen-",1)
        for finding in entry["findings"]:
            finding["attempt_id"]=finding["attempt_id"].replace("excluded-mit-dependency-screen-","excluded-spdx-dependency-screen-",1)
            finding["field"]="excluded_spdx_dependency_screen"
            finding["summary"]=finding["summary"].replace("excluded-mit-compatibility.jsonl","excluded-spdx-compatibility.jsonl")
    return result

def filter_unowned(row):
    """Do not treat a table under another ID as this JAR's dependency declaration."""
    owners=set(row["declared_mod_versions"])
    unowned=[{"record_id":row["record_id"],"declaring_mod_id":key,"dependency_count":len(value)}
             for key,value in sorted(row["declared_dependencies"].items()) if key not in owners]
    filtered=dict(row)
    filtered["declared_dependencies"]={key:value for key,value in row["declared_dependencies"].items() if key in owners}
    return filtered,unowned

def calculate(base,observed):
    base=existing.point_to(base)
    if base!=spdx.BASE:
        raise ValueError("SPDX acquisition base differs from input root")
    spdx.verify_toolchain()
    core=spdx.core
    if core is not existing.acquire:
        raise ValueError("acquisition helper identity differs")
    policy,denied,held512,identities,in_review,records=core.load_context()
    items=spdx.select(records,policy,denied,held512,identities,in_review)
    verified=spdx.build(items,policy,identities)
    verified_ids={r["record_id"] for r in verified}
    if len(verified_ids)!=len(verified):
        raise ValueError("duplicate verified record")
    new=[]; skipped=[]; unowned=[]
    for item in items:
        rid=item["record_id"]
        if rid not in verified_ids:continue
        if existing.artifact_rights.load_current_policy()!=policy:
            raise existing.artifact_rights.RightsHoldError("rights policy changed")
        marker=spdx.RECEIPTS/(rid.replace(":","-")+".json")
        obj=json.loads(marker.read_text(encoding="utf8"))
        receipt_path=(base/obj["receipt"]).resolve()
        if not receipt_path.is_relative_to(core.CACHE.resolve()) or not receipt_path.is_file():
            raise ValueError("receipt path invalid")
        receipt=json.loads(receipt_path.read_text(encoding="utf8"))
        if (receipt["record_id"]!=rid or receipt["sha256"]!=obj["sha256"] or
            receipt["project_id"]!=item["project_id"] or receipt["version_id"]!=item["version_id"] or
            receipt["source_url"]!=item["file"]["url"] or receipt["sha512"]!=item["file"]["sha512"] or
            receipt["provider_project_license_id"]!=item["provider_license_id"]):
            raise ValueError("receipt identity changed")
        row,reason=existing.metadata_row(base,receipt,policy)
        if reason:skipped.append({"record_id":rid,"sha256":receipt["sha256"],"reason":reason})
        else:
            filtered,discarded=filter_unowned(row)
            new.append(filtered);unowned.extend(discarded)
    raw_catalog=core.research.read_jsonl(core.research.CATALOG)
    catalog=[];catalog_unowned=[]
    for row in raw_catalog:
        if existing.artifact_rights.is_held(row,policy):continue
        filtered,discarded=filter_unowned(row)
        catalog.append(filtered);catalog_unowned.extend(discarded)
    lock_bytes=(base/"tools/toolchain/lock.json").read_bytes().replace(b"\r\n",b"\n")
    lock=json.loads(lock_bytes);lock_sha=hashlib.sha256(lock_bytes).hexdigest()
    rows=existing.compare(catalog,new,lock["neoforge_mdk"],lock_sha)
    if spdx.build(items,policy,identities)!=verified:
        raise ValueError("acquisition inputs changed during comparison")
    if existing.artifact_rights.load_current_policy()!=policy:
        raise existing.artifact_rights.RightsHoldError("rights policy changed during comparison")
    coverage={"type":"coverage","schema":"eog-excluded-spdx-compatibility/v1","verified_receipts":len(verified_ids),
              "candidates_with_neoforge_metadata":len(new),"skipped":skipped,"unowned_dependency_tables":unowned,
              "catalog_unowned_dependency_tables":catalog_unowned,
              "pairwise_rows":sum(r["type"]=="pairwise" for r in rows),
              "baseline_rows":sum(r["type"]=="baseline" for r in rows),
              "statuses":dict(sorted(collections.Counter(r["status"] for r in rows).items())),
              "catalog_sha256_lf_canonical":hashlib.sha256((base/"docs/research/artifact-catalog.jsonl").read_bytes().replace(b"\r\n",b"\n")).hexdigest(),
              "baseline_lock_sha256":lock_sha,
              "rights_held_record_ids":sorted(policy["record_ids"]),"rights_held_sha256":sorted(policy["sha256"]),
              "scan_incomplete":True,"scope":"Only audited outer NeoForge metadata and non-held catalog candidates. All excluded candidates and alternatives remain unselected; numeric range handling is limited. Nested mods, effective sides, load order, selected versions and runtime remain unresolved."}
    return [coverage]+rows,make_batch(rows,new,identities,observed)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root",default="C:/EoG")
    p.add_argument("--observed-at",required=True)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true")
    args=p.parse_args()
    try:
        observed=datetime.datetime.strptime(args.observed_at,"%Y-%m-%dT%H:%M:%SZ").strftime("%Y-%m-%dT%H:%M:%SZ")
        report,batch=calculate(args.input_root,observed)
        encode=lambda rows:"".join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n" for r in rows)
        rt,bt=encode(report),encode(batch)
        if args.write:
            REPORT.write_text(rt,encoding="utf8",newline="\n");BATCH.write_text(bt,encoding="utf8",newline="\n")
            print("Wrote",len(report)-1,"comparisons and",len(batch),"research records")
        elif REPORT.read_text(encoding="utf8").replace("\r\n","\n")!=rt or BATCH.read_text(encoding="utf8").replace("\r\n","\n")!=bt:
            raise ValueError("compatibility report or batch missing or stale")
        else:print("SPDX candidate compatibility report matches verified local inputs")
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
