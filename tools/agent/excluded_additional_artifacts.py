"""Fetch two explicit excluded research candidates through guarded project helpers."""
import argparse, copy, json, sys
from pathlib import Path

OUT=Path(__file__).resolve().parents[2]
BASE=Path("C:/EoG").resolve()
sys.path.insert(0,str(BASE/"tools/agent"))
import excluded_spdx_acquire as spdx
from excluded_spdx_acquire import core, artifact_rights

BATCH=OUT/"docs/research/inspections/excluded-additional-artifacts-20261214.jsonl"
TARGETS={"excluded:000244":("6VWXftgW","FcMxaAkU","MIT"),"excluded:000272":("dxTydNDF","l3xdSjQl","GPL-2.0-only")}
RECEIPTS=BASE/".cache/mod-research/excluded-additional"

def candidates(rows, policy, denied, held512, identities, in_review):
    subset=[]
    for row in rows:
        spec=TARGETS.get(row.get("record_id"))
        if not spec:continue
        project, version, license_id=spec
        if row.get("project_id")!=project or row.get("profile",{}).get("license_id")!=license_id:
            raise ValueError("provider project identity or license changed")
        matching=[v for v in row.get("versions",[]) if v.get("id")==version]
        if len(matching)!=1:raise ValueError("exact selected release absent")
        modified=copy.deepcopy(row)
        modified["versions"]=matching
        subset.append(modified)
    if len(subset)!=len(TARGETS):raise ValueError("target record missing or duplicated")
    old_allowed,old_receipts=spdx.ALLOWED,spdx.RECEIPTS
    try:
        spdx.ALLOWED=frozenset({"MIT","GPL-2.0-only"})
        spdx.RECEIPTS=RECEIPTS
        items=spdx.select(subset,policy,denied,held512,identities,in_review)
    finally:
        spdx.ALLOWED,spdx.RECEIPTS=old_allowed,old_receipts
    if len(items)!=len(TARGETS):raise ValueError("candidate blocked by selection or rights policy")
    return items

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action",choices=["fetch","write","check"])
    args=parser.parse_args()
    spdx.verify_toolchain()
    policy,denied,held512,identities,in_review,rows=core.load_context()
    items=candidates(rows,policy,denied,held512,identities,in_review)
    old_receipts,old_audit,old_spdx_receipts=core.RECEIPTS,core.audit_and_record,spdx.RECEIPTS
    try:
        core.RECEIPTS=RECEIPTS
        spdx.RECEIPTS=RECEIPTS
        if args.action=="fetch":
            core.audit_and_record=spdx.audit_and_record
            core.fetch(items,policy,denied,held512,identities,len(TARGETS))
            return
        result=spdx.build(items,policy,identities)
        if len(result)!=len(TARGETS):raise ValueError("candidate receipts missing")
        for row in result:
            for attempt in row["attempts"]:
                attempt["attempt_id"]=attempt["attempt_id"].replace("excluded-spdx-","excluded-additional-",1)
            for finding in row["findings"]:
                finding["attempt_id"]=finding["attempt_id"].replace("excluded-spdx-","excluded-additional-",1)
                if finding["field"]=="excluded_spdx_artifact_static_audit":
                    finding["field"]="excluded_additional_artifact_static_audit"
        text="".join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n" for r in result)
        if args.action=="write":BATCH.write_text(text,encoding="utf-8",newline="\n");print("Wrote",len(result),"records")
        elif not BATCH.exists() or BATCH.read_text(encoding="utf-8")!=text:raise ValueError("batch mismatch")
        else:print("Checked",len(result),"records")
    finally:
        core.RECEIPTS,core.audit_and_record,spdx.RECEIPTS=old_receipts,old_audit,old_spdx_receipts

if __name__=="__main__":main()
