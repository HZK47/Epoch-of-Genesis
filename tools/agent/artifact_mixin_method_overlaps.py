"""Compare literal method selectors of overlapping declared Mixin classes.

This is a bounded static navigation screen, not a conflict or runtime test.
"""
from __future__ import annotations
import argparse, collections, hashlib, json, sys, zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights, artifact_mixin_targets as baseline, jar_audit, mixin_injection_parser

CATALOG=ROOT/"docs/research/artifact-catalog.jsonl"
INVENTORY=ROOT/"docs/research/artifact-mixin-targets.jsonl"
OUTPUT=ROOT/"docs/research/artifact-mixin-method-overlaps.jsonl"
MAX_INVENTORY_BYTES=64*1024*1024
MAX_CATALOG_BYTES=32*1024*1024
MAX_ARCHIVE_BYTES=8*1024*1024*1024
MAX_ENTRIES=2_200_000
MAX_CLASS_BYTES=2*1024*1024
MAX_READ_BYTES=256*1024*1024
MAX_CLASSES=100_000
MAX_SELECTORS=500_000
MAX_DETAILS=100
class BudgetExceeded(Exception):
    pass

ARCHIVE_ERRORS=(OSError,ValueError,KeyError,zipfile.BadZipFile,NotImplementedError,RuntimeError,EOFError,UnicodeError,RecursionError)


def read_rows(path,limit):
    raw=path.read_bytes()
    if len(raw)>limit: raise ValueError("input size limit exceeded")
    canonical=raw.replace(b"\r\n",b"\n")
    return [json.loads(line) for line in canonical.decode("utf-8-sig").splitlines() if line.strip()],hashlib.sha256(canonical).hexdigest()


def inputs(catalog,inventory,catalog_hash):
    if not inventory or inventory[0].get("type")!="scan_summary":
        raise ValueError("missing source inventory summary")
    if inventory[0].get("catalog_sha256_lf_canonical")!=catalog_hash:
        raise ValueError("source inventory was generated for a different catalog")
    by_artifact={}
    for row in catalog:
        key=(row["record_id"],row["sha256"])
        if key in by_artifact: raise ValueError("duplicate catalog identity")
        by_artifact[key]=row
    wanted=collections.defaultdict(dict)
    for group in inventory:
        if group.get("type")!="possible_target_overlap": continue
        target=group["target_symbol"]
        for part in group["participants"]:
            art=part["artifact"]; key=(art["record_id"],art["sha256"])
            if key not in by_artifact: raise ValueError("inventory participant not in catalog")
            name=part["class"]
            if not isinstance(name,str) or not name or "/" in name or "\\" in name or ".." in name:
                raise ValueError("invalid inventory class name")
            classmap=wanted[key]
            classmap.setdefault(name,[]).append({"target":target,"side":part.get("side"),"config":part.get("config"),"plugin":part.get("plugin")})
    return by_artifact,wanted


def build(catalog,inventory,catalog_hash,policy):
    by_artifact,wanted=inputs(catalog,inventory,catalog_hash)
    groups=collections.defaultdict(dict)
    budget={"archive_bytes":0,"zip_entries":0,"class_bytes":0,"classes_requested":0,"classes_parsed":0,"selectors":0}
    counts=collections.Counter(); details=[]; unavailable=[]; unresolved=[]
    for key,classmap in sorted(wanted.items()):
        row=by_artifact[key]
        try:
            artifact_rights.assert_allowed(row,policy)
        except artifact_rights.RightsHoldError:
            counts["rights_held"]+=1
            unavailable.append({"record_id":key[0],"sha256":key[1],"status":"rights_held"})
            continue
        try:
            path=jar_audit.local_path(row["path"])
            size=path.stat().st_size
            if size>jar_audit.MAX_ARCHIVE: raise ValueError("per-archive byte limit exceeded")
            if budget["archive_bytes"]+size>MAX_ARCHIVE_BYTES: raise BudgetExceeded("archive byte budget exceeded")
            budget["archive_bytes"]+=size
            with path.open("rb") as stream:
                if hashlib.file_digest(stream,"sha256").hexdigest()!=key[1]:
                    raise ValueError("archive SHA-256 mismatch")
                stream.seek(0)
                with zipfile.ZipFile(stream) as archive:
                    infos=archive.infolist()
                    budget["zip_entries"]+=len(infos)
                    if budget["zip_entries"]>MAX_ENTRIES: raise BudgetExceeded("ZIP entry budget exceeded")
                    jar_audit.validate_entries(infos)
                    names={item.filename:item for item in infos}
                    for name,occurrences in sorted(classmap.items()):
                        budget["classes_requested"]+=1
                        if budget["classes_requested"]>MAX_CLASSES: raise BudgetExceeded("class count budget exceeded")
                        filename=name.replace(".","/")+".class"
                        try:
                            info=names[filename]
                            if info.file_size>MAX_CLASS_BYTES: raise ValueError("per-class byte limit exceeded")
                            if budget["class_bytes"]+info.file_size>MAX_READ_BYTES: raise BudgetExceeded("class read-byte budget exceeded")
                            budget["class_bytes"]+=info.file_size
                            data=jar_audit.read_limited(archive,info,MAX_CLASS_BYTES)
                            methods=mixin_injection_parser.injections(data)
                            budget["classes_parsed"]+=1
                            for method in methods:
                                if not method["selectors"]:
                                    counts["annotations_without_literal_selectors"]+=1
                                    if len(unresolved)<MAX_DETAILS:
                                        unresolved.append({"record_id":key[0],"sha256":key[1],"class":name,"handler":method["handler"],"kind":method["kind"]})
                                for selector in method["selectors"]:
                                    budget["selectors"]+=1
                                    if budget["selectors"]>MAX_SELECTORS: raise BudgetExceeded("selector count budget exceeded")
                                    if len(selector)>4096: raise ValueError("selector text limit exceeded")
                                    for occ in occurrences:
                                        groupkey=(occ["target"],selector)
                                        ident=(key[0],key[1],name,occ["side"] or "",occ["config"] or "",method["handler"],method["handler_descriptor"],method["kind"])
                                        groups[groupkey][ident]={"record_id":key[0],"sha256":key[1],"class":name,
                                            "config":occ["config"],"side":occ["side"],"plugin":occ["plugin"],
                                            "handler":method["handler"],"handler_descriptor":method["handler_descriptor"],
                                            "kind":method["kind"],"at":method["at"],"cancellable":method["cancellable"]}
                        except ARCHIVE_ERRORS as exc:
                            counts["class_errors"]+=1
                            if len(details)<MAX_DETAILS: details.append({"record_id":key[0],"class":name,"error":str(exc)[:300]})
        except ARCHIVE_ERRORS as exc:
            counts["artifact_errors"]+=1
            unavailable.append({"record_id":key[0],"sha256":key[1],"status":"unavailable","error":str(exc)[:300]})
    overlaps=[]
    for (target,selector),members in sorted(groups.items()):
        values=[members[k] for k in sorted(members)]
        if len({m["record_id"] for m in values})<2: continue
        overlaps.append({"type":"possible_method_overlap","target_symbol":target,"selector":selector,
                         "participants":values,
                         "interpretation":"Same literal class target and method selector across candidate records only; mapping, signatures, side, selection, mixin plugins, injection order, application and runtime behavior are unresolved."})
    summary={"type":"scan_summary","schema":"eog-mixin-method-overlap/v1",
             "catalog_sha256_lf_canonical":catalog_hash,
             "source_inventory_sha256_lf_canonical":read_rows(INVENTORY,MAX_INVENTORY_BYTES)[1],
             "source_inventory_incomplete":bool(inventory[0].get("scan_incomplete")),
             "candidate_artifacts":len(wanted),"classes_in_overlap_inventory":sum(len(v) for v in wanted.values()),
             "budget_used":budget,"counts":dict(sorted(counts.items())),
             "limits":{"archive_bytes":MAX_ARCHIVE_BYTES,"zip_entries":MAX_ENTRIES,"read_bytes":MAX_READ_BYTES,"classes":MAX_CLASSES,"selectors":MAX_SELECTORS,"error_details":MAX_DETAILS},
             "error_details":details,"error_details_truncated":counts["class_errors"]>len(details),
             "unresolved_selector_details":unresolved,"unresolved_selector_details_truncated":counts["annotations_without_literal_selectors"]>len(unresolved),
             "rights_held_record_ids":sorted(policy.get("record_ids",[])),"rights_held_sha256":sorted(policy.get("sha256",[])),
             "unavailable_artifacts":unavailable,"possible_method_overlaps":len(overlaps),
             "scan_incomplete":bool(inventory[0].get("scan_incomplete") or counts["artifact_errors"] or counts["class_errors"] or counts["rights_held"] or counts["annotations_without_literal_selectors"]),
             "scope":"Only literal method strings in supported method-level injection annotations from classes already in the source overlap inventory. Nested JARs, implicit selectors, remapping, plugin decisions, applicable sides and actual injection behavior remain unresolved. Not proof of a conflict."}
    return [summary]+overlaps


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write",action="store_true"); group.add_argument("--check",action="store_true")
    args=parser.parse_args()
    try:
        catalog,catalog_hash=read_rows(CATALOG,MAX_CATALOG_BYTES)
        inventory,_=read_rows(INVENTORY,MAX_INVENTORY_BYTES)
        rows=build(catalog,inventory,catalog_hash,artifact_rights.load_current_policy())
        text="".join(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n" for row in rows)
        if args.write:
            OUTPUT.write_text(text,encoding="utf-8",newline="\n")
            print("Wrote",len(rows)-1,"possible literal method overlaps.")
        else:
            if OUTPUT.read_text(encoding="utf-8").replace("\r\n","\n")!=text:
                raise ValueError("Mixin method overlap report missing or stale")
            print("Mixin method overlap report matches guarded input archives.")
        return 0
    except (OSError,ValueError,KeyError,TypeError,BudgetExceeded) as exc:
        print("ERROR:",exc,file=sys.stderr); return 1

if __name__=="__main__": raise SystemExit(main())
