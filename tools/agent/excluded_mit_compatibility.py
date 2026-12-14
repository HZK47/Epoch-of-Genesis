"""Compare independently audited excluded candidates without promoting the catalog."""
from __future__ import annotations
import argparse, collections, datetime, hashlib, json, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights, artifact_compat, artifact_baseline, excluded_mit_acquire as acquire

REPORT=ROOT/"docs/research/excluded-mit-compatibility.jsonl"
BATCH=ROOT/"docs/research/inspections/excluded-mit-compatibility-20261214.jsonl"
MAX_AUDIT=64*1024*1024
MAX_PAIRS=200_000
MAX_MODS=1000
MAX_DEPS=10_000


def point_to(base):
    """Use the shared project cache and current policy from an isolated worktree."""
    base=Path(base).resolve(strict=True)
    if not ROOT.is_relative_to(base) or not (base/".git").exists():
        raise ValueError("input root must contain this worktree and its Git repository")
    expected=base/"tools/agent/excluded_mit_acquire.py"
    local=ROOT/"tools/agent/excluded_mit_acquire.py"
    if hashlib.sha256(expected.read_bytes()).digest()!=hashlib.sha256(local.read_bytes()).digest():
        raise ValueError("acquisition validator differs from input root")
    acquire.ROOT=base
    acquire.REPORT=base/"docs/research/excluded-project-discovery.jsonl"
    acquire.CACHE=base/".cache/mod-research/artifacts"
    acquire.RECEIPTS=base/".cache/mod-research/excluded-mit"
    acquire.research.CATALOG=base/"docs/research/artifact-catalog.jsonl"
    acquire.research.RESEARCH=base/"docs/research/research-findings.jsonl"
    artifact_rights.POLICY_PATH=base/"docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH=base/"docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH=base/"docs/research/artifact-acquisition-backlog.jsonl"
    return base


def metadata_row(base,receipt,policy):
    """Inspect a verified audit record only after the current rights gate."""
    artifact_rights.assert_allowed(receipt,policy)
    if receipt.get("audit_status") not in ("complete","partial"):
        return None,"audit_unavailable"
    audit_path=(base/receipt["audit_path"]).resolve()
    if not audit_path.is_relative_to((base/".cache/mod-research/artifacts").resolve()) or not audit_path.is_file() or audit_path.stat().st_size>MAX_AUDIT:
        raise ValueError("audit path or size invalid")
    raw=audit_path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=receipt["audit_sha256"]:
        raise ValueError("audit digest mismatch")
    audit=json.loads(raw)
    if audit.get("artifact",{}).get("sha256")!=receipt["sha256"]:
        raise ValueError("audit artifact identity mismatch")
    meta=audit.get("loader_metadata",{}).get(artifact_compat.NEOFORGE_METADATA)
    if not isinstance(meta,dict):return None,"neoforge_metadata_unavailable"
    mods=meta.get("mods")
    if not isinstance(mods,list) or not mods or len(mods)>MAX_MODS:return None,"invalid_mod_declarations"
    versions={}
    for mod in mods:
        if not isinstance(mod,dict) or not isinstance(mod.get("modId"),str) or not isinstance(mod.get("version"),str) or not mod["modId"] or mod["modId"] in versions:
            return None,"invalid_mod_declarations"
        versions[mod["modId"]]=mod["version"]
    deps=meta.get("dependencies",{})
    if not isinstance(deps,dict) or len(deps)>MAX_MODS:return None,"invalid_dependency_declarations"
    count=0; clean={}
    for owner,entries in deps.items():
        if not isinstance(owner,str) or not isinstance(entries,list):return None,"invalid_dependency_declarations"
        clean[owner]=[]
        for dep in entries:
            count+=1
            if count>MAX_DEPS or not isinstance(dep,dict):return None,"invalid_dependency_declarations"
            modid=dep.get("modId")
            if not isinstance(modid,str) or not modid:return None,"invalid_dependency_declarations"
            result={"modId":modid}
            if "type" not in dep and "mandatory" in dep:
                result["type"]="legacy_mandatory_unknown"
            for k in ("type","versionRange","side","ordering","reason"):
                value=dep.get(k)
                if value is not None:
                    if not isinstance(value,str) or len(value)>4096:return None,"invalid_dependency_declarations"
                    result[k]=value
            clean[owner].append(result)
    return {"record_id":receipt["record_id"],"sha256":receipt["sha256"],"source_url":receipt["source_url"],
            "dependency_metadata_source":artifact_compat.NEOFORGE_METADATA,
            "declared_mod_versions":versions,"declared_dependencies":clean},None


def compare(catalog,new,baseline,lock_sha):
    keys={(r["record_id"],r["sha256"]) for r in new}
    if len(keys)!=len(new):raise ValueError("duplicate new candidate")
    catalog_keys={(r["record_id"],r["sha256"]) for r in catalog}
    if keys & catalog_keys:raise ValueError("new candidate already in catalog")
    pairs=artifact_compat.build(catalog+new)
    chosen=[]
    for row in pairs:
        src=(row["source_record_id"],row["source_sha256"])
        target=row.get("target") or {}
        dst=(target.get("record_id"),target.get("sha256"))
        if src in keys or dst in keys:
            chosen.append({"type":"pairwise",**row})
    baseline_rows=[{"type":"baseline",**r} for r in artifact_baseline.build(new,baseline,lock_sha)]
    if len(chosen)+len(baseline_rows)>MAX_PAIRS:raise ValueError("comparison output limit exceeded")
    return chosen+baseline_rows


def make_batch(rows,catalog,identities,observed):
    grouped=collections.defaultdict(lambda:{"source":collections.Counter(),"target":collections.Counter(),"baseline":collections.Counter()})
    new={(r["record_id"],r["sha256"]):r for r in catalog}
    for row in rows:
        src=(row["source_record_id"],row["source_sha256"])
        if src in new:
            field="baseline" if row["type"]=="baseline" else "source"
            grouped[src][field][row["status"]]+=1
        if row["type"]=="pairwise":
            target=row.get("target") or {}
            dst=(target.get("record_id"),target.get("sha256"))
            if dst in new:
                grouped[dst]["target"][row["status"]]+=1
    out=[]
    for key in sorted(grouped):
        rid,sha=key; row=new[key]; original=identities[rid]; counts=grouped[key]
        aid="excluded-mit-dependency-screen-"+sha[:12]+"-20261214"
        summary="Exact excluded candidate SHA-256 "+sha+" static dependency comparisons: source "+json.dumps(dict(sorted(counts["source"].items())),separators=(",",":"))+", target "+json.dumps(dict(sorted(counts["target"].items())),separators=(",",":"))+", pinned baseline "+json.dumps(dict(sorted(counts["baseline"].items())),separators=(",",":"))+". Details: docs/research/excluded-mit-compatibility.jsonl. Candidate pairs are unselected; no runtime compatibility is established."
        entry={k:original[k] for k in ("record_id","name","research_list","source_link","status")}
        entry["attempts"]=[{"attempt_id":aid,"method":"static_dependency_range_screen","target":row["source_url"],"observed_at":observed,"outcome":"success",
                            "evidence":"Compared validated outer NeoForge metadata with observed candidate declarations and the pinned development baseline using the project's existing limited range model."}]
        entry["findings"]=[{"attempt_id":aid,"field":"excluded_mit_dependency_screen","source_url":row["source_url"],"observed_at":observed,
                            "scope":"Unselected excluded candidate; static numeric ranges only. Qualifiers, nested mods, aliasing, load order, side applicability, actual version selection and runtime remain unresolved.",
                            "summary":summary}]
        out.append(entry)
    return out


def calculate(base,observed):
    policy,denied,held512,identities,in_review,records=acquire.load_context()
    items=acquire.select(records,policy,denied,held512,identities,in_review)
    verified=acquire.build(items,policy,identities)
    verified_ids={r["record_id"] for r in verified}
    if len(verified_ids)!=len(verified):raise ValueError("duplicate acquisition record")
    new=[]; skipped=[]
    for item in items:
        rid=item["record_id"]
        if rid not in verified_ids:continue
        if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed")
        marker=acquire.RECEIPTS/(rid.replace(":","-")+".json")
        marker_data=json.loads(marker.read_text(encoding="utf-8"))
        receipt_path=(base/marker_data["receipt"]).resolve()
        if not receipt_path.is_relative_to(acquire.CACHE.resolve()) or not receipt_path.is_file():raise ValueError("receipt path invalid")
        receipt=json.loads(receipt_path.read_text(encoding="utf-8"))
        if (receipt["record_id"]!=rid or receipt["sha256"]!=marker_data["sha256"] or receipt["project_id"]!=item["project_id"]
            or receipt["version_id"]!=item["version_id"] or receipt["source_url"]!=item["file"]["url"] or receipt["sha512"]!=item["file"]["sha512"]):
            raise ValueError("receipt identity changed")
        row,reason=metadata_row(base,receipt,policy)
        if reason:skipped.append({"record_id":rid,"sha256":receipt["sha256"],"reason":reason})
        else:new.append(row)
    catalog=acquire.research.read_jsonl(acquire.research.CATALOG)
    lock_bytes=(base/"tools/toolchain/lock.json").read_bytes().replace(b"\r\n",b"\n")
    lock=json.loads(lock_bytes);lock_sha=hashlib.sha256(lock_bytes).hexdigest()
    rows=compare(catalog,new,lock["neoforge_mdk"],lock_sha)
    if acquire.build(items,policy,identities)!=verified:raise ValueError("acquisition inputs changed during comparison")
    if artifact_rights.load_current_policy()!=policy:raise artifact_rights.RightsHoldError("rights policy changed during comparison")
    statuses=collections.Counter(row["status"] for row in rows)
    coverage={"type":"coverage","schema":"eog-excluded-mit-compatibility/v1","verified_receipts":len(verified_ids),
              "candidates_with_neoforge_metadata":len(new),"skipped":skipped,"unowned_dependency_tables":artifact_compat.unowned_tables(new,policy),"pairwise_rows":sum(r["type"]=="pairwise" for r in rows),
              "baseline_rows":sum(r["type"]=="baseline" for r in rows),"statuses":dict(sorted(statuses.items())),
              "catalog_sha256_lf_canonical":hashlib.sha256((base/"docs/research/artifact-catalog.jsonl").read_bytes().replace(b"\r\n",b"\n")).hexdigest(),
              "baseline_lock_sha256":lock_sha,"rights_held_record_ids":sorted(policy["record_ids"]),"rights_held_sha256":sorted(policy["sha256"]),
              "scan_incomplete":True,"scope":"Only audited outer NeoForge metadata and observed non-held catalog candidates; excluded mods and alternatives are unselected. Numeric ranges are limited; qualifiers, nested mods, actual load order, selected versions, effective sides and runtime are not established."}
    return [coverage]+rows,make_batch(rows,new,identities,observed)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root",default="C:/EoG")
    p.add_argument("--observed-at",required=True)
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true")
    args=p.parse_args()
    try:
        observed=datetime.datetime.strptime(args.observed_at,"%Y-%m-%dT%H:%M:%SZ").strftime("%Y-%m-%dT%H:%M:%SZ")
        base=point_to(args.input_root);report,batch=calculate(base,observed)
        encode=lambda rows:"".join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(",",":"))+"\n" for r in rows)
        rt,bt=encode(report),encode(batch)
        if args.write:
            REPORT.write_text(rt,encoding="utf-8",newline="\n");BATCH.write_text(bt,encoding="utf-8",newline="\n")
            print("Wrote",len(report)-1,"comparisons and",len(batch),"research records.")
        else:
            if REPORT.read_text(encoding="utf-8").replace("\r\n","\n")!=rt or BATCH.read_text(encoding="utf-8").replace("\r\n","\n")!=bt:
                raise ValueError("compatibility report or batch is missing or stale")
            print("Excluded candidate compatibility report matches verified local inputs.")
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
