"""Create a per-record research batch from a rights-matched Mixin selector screen."""
from __future__ import annotations
import argparse, collections, datetime, hashlib, json, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights, artifact_mixin_method_overlaps as screen
import release_signal_index as research

REPORT=screen.OUTPUT
BATCH=ROOT/"docs/research/inspections/mixin-method-leads-20261214.jsonl"
MAX_REPORT=64*1024*1024


def timestamp(value):
    try: parsed=datetime.datetime.strptime(value,"%Y-%m-%dT%H:%M:%SZ")
    except ValueError as exc: raise ValueError("observed-at must be UTC YYYY-MM-DDTHH:MM:SSZ") from exc
    return parsed.strftime("%Y-%m-%dT%H:%M:%SZ")


def build(report,catalog,identities,policy,catalog_hash,report_hash,observed):
    if not report or report[0].get("type")!="scan_summary": raise ValueError("missing method-screen summary")
    head=report[0]
    if head.get("catalog_sha256_lf_canonical")!=catalog_hash: raise ValueError("stale method-screen catalog")
    if head.get("rights_held_record_ids")!=sorted(policy.get("record_ids",[])) or head.get("rights_held_sha256")!=sorted(policy.get("sha256",[])):
        raise ValueError("method-screen rights policy changed")
    candidates={(row["record_id"],row["sha256"]):row for row in catalog}
    grouped=collections.defaultdict(lambda:{"pairs":set(),"kinds":set()})
    for row in report[1:]:
        if row.get("type")!="possible_method_overlap": raise ValueError("unexpected method-screen row")
        pair=(row["target_symbol"],row["selector"])
        for part in row["participants"]:
            key=(part["record_id"],part["sha256"])
            if key not in candidates: raise ValueError("overlap candidate absent from catalog")
            artifact_rights.assert_allowed(candidates[key],policy)
            grouped[key]["pairs"].add(pair)
            grouped[key]["kinds"].add(part["kind"])
    overlays={}
    for (rid,sha),detail in sorted(grouped.items()):
        original=identities[rid]; candidate=candidates[(rid,sha)]
        out=overlays.setdefault(rid,{k:original[k] for k in ("record_id","name","research_list","source_link","status")} | {"attempts":[],"findings":[]})
        aid="mixin-method-screen-20261214-"+sha[:12]
        if any(item["attempt_id"]==aid for item in out["attempts"]): raise ValueError("attempt ID collision")
        out["attempts"].append({"attempt_id":aid,"method":"static_mixin_selector_screen","target":candidate["source_url"],"observed_at":observed,"outcome":"success",
                                "evidence":"Rights-checked, SHA-256-verified candidate was included in bounded static annotation screening; report SHA-256 "+report_hash+"."})
        pairs=sorted(detail["pairs"])
        samples=[{"target":target,"selector":selector} for target,selector in pairs[:3]]
        out["findings"].append({"attempt_id":aid,"field":"literal_mixin_method_overlap_screen","source_url":candidate["source_url"],"observed_at":observed,
            "scope":"Exact unselected candidate; shared literal selectors are unverified navigation leads. Baseline coverage is incomplete; mapping, side, plugin decisions, injection points/order, selection and runtime remain unresolved.",
            "summary":"Candidate SHA-256 "+sha+" has "+str(len(pairs))+" distinct literal target-class/method-selector pairs shared with other candidate records. Injection types "+json.dumps(sorted(detail["kinds"]),separators=(",",":"))+"; first sorted pairs "+json.dumps(samples,ensure_ascii=False,sort_keys=True,separators=(",",":"))+". Details and limits: docs/research/artifact-mixin-method-overlaps.jsonl. This is not proof of a conflict."})
    return [overlays[rid] for rid in sorted(overlays)]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true")
    p.add_argument("--observed-at",required=True)
    args=p.parse_args()
    try:
        observed=timestamp(args.observed_at)
        catalog,catalog_hash=screen.read_rows(screen.CATALOG,screen.MAX_CATALOG_BYTES)
        if REPORT.stat().st_size>MAX_REPORT: raise ValueError("method report size limit exceeded")
        policy=artifact_rights.load_current_policy()
        with REPORT.open("rb") as stream:
            header=stream.readline(1024*1024)
            if not header.endswith(b"\n"): raise ValueError("missing or oversized method report header")
            summary=json.loads(header)
            if summary.get("catalog_sha256_lf_canonical")!=catalog_hash: raise ValueError("stale method-screen catalog")
            if summary.get("rights_held_record_ids")!=sorted(policy.get("record_ids",[])) or summary.get("rights_held_sha256")!=sorted(policy.get("sha256",[])):
                raise ValueError("method-screen rights policy changed")
            raw=header+stream.read(MAX_REPORT+1)
        if len(raw)>MAX_REPORT: raise ValueError("method report size limit exceeded")
        raw=raw.replace(b"\r\n",b"\n")
        report=[json.loads(line) for line in raw.decode("utf-8-sig").splitlines() if line.strip()]
        identities={r["record_id"]:r for r in research.read_jsonl(research.RESEARCH)}
        result=build(report,catalog,identities,policy,catalog_hash,hashlib.sha256(raw).hexdigest(),observed)
        text="".join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n" for r in result)
        if args.write:
            BATCH.write_text(text,encoding="utf-8",newline="\n")
            print("Wrote",len(result),"research records.")
        else:
            if BATCH.read_text(encoding="utf-8").replace("\r\n","\n")!=text: raise ValueError("Mixin research batch is missing or stale")
            print("Mixin method research batch matches the report and catalog.")
        return 0
    except (OSError,ValueError,KeyError,TypeError,artifact_rights.RightsHoldError) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
