"""Rights-aware source discovery for unprofiled main and reserve records.

Project links and filtered provider releases are unselected leads, not artifact
identity or runtime compatibility evidence. No mod archive is downloaded.
"""
from __future__ import annotations
import argparse,collections,contextlib,json,re,sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights
import excluded_project_discovery as shared
import release_signal_index as release

RESEARCH=ROOT/"docs/research/research-findings.jsonl"
CATALOG=ROOT/"docs/research/artifact-catalog.jsonl"
REPORT=ROOT/"docs/research/listed-project-discovery.jsonl"
BATCH=ROOT/"docs/research/inspections/listed-project-discovery-20261214.jsonl"

# Modrinth accepts dots in some established slugs (for example 1.21.1).
# Reject separators, leading/trailing dots and double dots before any cache path.
SLUG=re.compile(r"^(?=.{3,64}$)(?!\.)(?!.*\.\.)(?!.*\.$)[A-Za-z0-9_.-]+$")
SOURCE=re.compile(r"^https://modrinth\.com/(?:mod|datapack|resourcepack|shader|plugin)/([A-Za-z0-9_.-]{3,64})/?$",re.I)

@contextlib.contextmanager
def safe_slug_support():
    old=shared.SLUG
    shared.SLUG=SLUG
    try: yield
    finally: shared.SLUG=old



def select(records,policy):
    held_slugs=set()
    for row in records:
        if row.get("record_id") in policy["record_ids"]:
            match=SOURCE.fullmatch(row.get("source_link",""))
            if match and SLUG.fullmatch(match.group(1)): held_slugs.add(match.group(1).lower())
    eligible=[]
    for row in records:
        if row.get("research_list") not in ("manifest","reserve") or row.get("record_id") in policy["record_ids"]:
            continue
        if any(f.get("field")=="provider_project_discovery_profile" for f in row.get("findings",[])):
            continue
        match=SOURCE.fullmatch(row.get("source_link",""))
        if not match or not SLUG.fullmatch(match.group(1)) or match.group(1).lower() in held_slugs:
            continue
        eligible.append((row,match.group(1).lower()))
    return eligible


def build(cache,eligible,denied):
    report,batch=shared.build(cache,eligible,denied)
    summary=report[0]
    summary["schema"]="eog-listed-project-discovery/v1"
    summary["records_by_list"]=dict(sorted(collections.Counter(r["research_list"] for r,_ in eligible).items()))
    summary["scope"]="Original direct Modrinth project links from unprofiled manifest or reserve entries; project identity, provider-filtered releases and dependency references only. No download, artifact verification, historical identity, selection or runtime test. Held project IDs filtered before metadata requests."
    for record in batch:
        for item in record["attempts"]:
            item["attempt_id"]=item["attempt_id"].replace("excluded-","listed-",1)
            item["evidence"]=item["evidence"].replace("original excluded-list source slug","original listed source slug")
        for item in record["findings"]:
            item["attempt_id"]=item["attempt_id"].replace("excluded-","listed-",1)
            item["field"]=item["field"].replace("excluded_","listed_",1)
            item["scope"]=item["scope"].replace("excluded-list source slug","record's source slug").replace("or excluded mod selected","or listed mod selected")
    return report,batch


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root",default="C:/EoG")
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--fetch",action="store_true")
    group.add_argument("--write",action="store_true")
    group.add_argument("--check",action="store_true")
    args=parser.parse_args()
    try:
        base=Path(args.input_root).resolve(strict=True)
        if not ROOT.is_relative_to(base) or not (base/".git").exists():
            raise ValueError("Input root must contain this worktree and its Git repository")
        artifact_rights.POLICY_PATH=base/"docs/research/artifact-rights-hold.json"
        artifact_rights.CATALOG_PATH=base/"docs/research/artifact-catalog.jsonl"
        artifact_rights.BACKLOG_PATH=base/"docs/research/artifact-acquisition-backlog.jsonl"
        policy=artifact_rights.load_current_policy()
        catalog=release.read_jsonl(CATALOG)+release.read_jsonl(artifact_rights.BACKLOG_PATH)
        records=release.read_jsonl(RESEARCH)
        denied=shared.held_projects(catalog,policy,records)
        eligible=select(records,policy)
        cache=base/".cache/mod-research/listed-discovery"
        with safe_slug_support():
            if args.fetch:
                shared.fetch_checks(cache,eligible)
                ids=shared.allowed_projects(cache,eligible,denied)
                shared.fetch_profiles(cache,ids)
                shared.fetch_versions(cache,ids)
                shared.fetch_details(cache,ids)
                return 0
            report,batch=build(cache,eligible,denied)
        encode=lambda rows:"".join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n" for r in rows)
        report_text,batch_text=encode(report),encode(batch)
        if args.write:
            REPORT.write_text(report_text,encoding="utf-8",newline="\n")
            BATCH.write_text(batch_text,encoding="utf-8",newline="\n")
            print("Wrote",len(report)-1,"report rows and",len(batch),"research records.")
        else:
            if REPORT.read_text(encoding="utf-8").replace("\r\n","\n")!=report_text or BATCH.read_text(encoding="utf-8").replace("\r\n","\n")!=batch_text:
                raise ValueError("Listed discovery outputs missing or stale")
            print("Listed discovery outputs match cached provider inputs.")
        return 0
    except (OSError,ValueError,TypeError,KeyError) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
