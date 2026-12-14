"""Inventory source-linked, hash-verified JAR receipts without opening held content."""
from __future__ import annotations
import argparse, collections, hashlib, itertools, json, re, sys, urllib.parse, zipfile
from pathlib import Path, PurePosixPath

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"tools/agent"))
import artifact_rights

OUTPUT=ROOT/"docs/research/artifact-cache-coverage.jsonl"
CANONICAL=re.compile(r"^(manifest|excluded|reserve)-([0-9]{6})--([a-f0-9]{64})\.(json|jar)$")
SHA512=re.compile(r"^[a-f0-9]{128}$")
MAX_INPUT=64*1024*1024
MAX_RECEIPT=2*1024*1024
MAX_FILES=10000
MAX_ARCHIVE=512*1024*1024
MAX_TOTAL=12*1024*1024*1024
MAX_ERRORS=100

class BudgetExceeded(Exception): pass

def read_jsonl(path,limit=MAX_INPUT):
    if path.stat().st_size>limit:raise ValueError("input file exceeds size limit")
    raw=path.read_bytes()
    if len(raw)>limit:raise ValueError("input file exceeds size limit")
    raw=raw.replace(b"\r\n",b"\n")
    return [json.loads(line) for line in raw.decode("utf-8-sig").splitlines() if line.strip()],hashlib.sha256(raw).hexdigest()

def load_policy(base):
    artifact_rights.POLICY_PATH=base/"docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH=base/"docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH=base/"docs/research/artifact-acquisition-backlog.jsonl"
    return artifact_rights.load_current_policy()

def fingerprint(paths):
    return tuple((p.stat().st_size,p.stat().st_mtime_ns) for p in paths)

def source_linked(record,source,digest):
    return any(isinstance(f,dict) and f.get("source_url")==source and isinstance(f.get("summary"),str) and digest in f["summary"] for f in record.get("findings",[]))

def allowed_url(value):
    if not isinstance(value,str) or len(value)>4096:return False
    try: parts=urllib.parse.urlsplit(value)
    except ValueError:return False
    return parts.scheme=="https" and bool(parts.hostname) and not parts.username and not parts.password and not parts.query and not parts.fragment

def verify_candidate(base,cache,receipt_path,rid,digest,record,policy,budget):
    """Return a checked candidate, or a bounded error category without opening held JARs."""
    artifact_rights.assert_allowed({"record_id":rid,"sha256":digest},policy)
    if receipt_path.is_symlink() or not receipt_path.is_file():return None,"receipt_not_regular"
    if receipt_path.stat().st_size>MAX_RECEIPT:return None,"receipt_too_large"
    try: receipt=json.loads(receipt_path.read_text(encoding="utf-8-sig"))
    except (OSError,ValueError,UnicodeError):return None,"receipt_unreadable"
    if not isinstance(receipt,dict) or receipt.get("record_id")!=rid or receipt.get("sha256")!=digest:
        return None,"receipt_identity_mismatch"
    if any(isinstance(receipt.get(key),str) and receipt[key].lower().endswith(".zip") for key in ("path","filename")):
        return None,"non_jar_receipt"
    if receipt.get("name")!=record.get("name"):return None,"receipt_name_mismatch"
    source=receipt.get("source_url")
    if not allowed_url(source):return None,"receipt_source_invalid"
    if not source_linked(record,source,digest):return None,"receipt_source_not_linked"
    expected=cache/(receipt_path.stem+".jar")
    if expected.is_symlink():return None,"jar_symlink"
    try:
        resolved=expected.resolve(strict=True)
        expected_rel=expected.relative_to(base).as_posix()
        if not isinstance(receipt.get("path"),str) or receipt["path"].replace(chr(92),"/")!=expected_rel:
            return None,"jar_path_mismatch"
        supplied=(base/receipt["path"]).resolve(strict=True)
        if not resolved.is_relative_to(cache.resolve()) or supplied!=resolved or not resolved.is_file():
            return None,"jar_path_mismatch"
        size=resolved.stat().st_size
    except (OSError,KeyError,TypeError,ValueError):return None,"jar_missing_or_path_invalid"
    if isinstance(receipt.get("size_bytes"),bool) or receipt.get("size_bytes")!=size:
        return None,"jar_size_mismatch"
    if size>MAX_ARCHIVE:return None,"jar_too_large"
    if budget["archive_bytes_hashed"]+size>MAX_TOTAL:raise BudgetExceeded("total archive byte budget exceeded")
    upstream=receipt.get("sha512")
    if upstream is None and receipt.get("upstream_checksum_algorithm")=="sha512":
        upstream=receipt.get("upstream_checksum")
    if upstream is not None and (not isinstance(upstream,str) or not SHA512.fullmatch(upstream)):
        return None,"receipt_sha512_invalid"
    before=resolved.stat()
    budget["archive_bytes_hashed"]+=size
    sha256=hashlib.sha256();sha512=hashlib.sha512() if upstream else None
    try:
        with resolved.open("rb") as stream:
            for block in iter(lambda:stream.read(1024*1024),b""):
                sha256.update(block)
                if sha512:sha512.update(block)
        after=resolved.stat()
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):return None,"jar_changed_during_hash"
        if sha256.hexdigest()!=digest:return None,"jar_sha256_mismatch"
        if sha512 and sha512.hexdigest()!=upstream:return None,"jar_sha512_mismatch"
        if not zipfile.is_zipfile(resolved):return None,"jar_not_zip"
        after_zip=resolved.stat()
        if (before.st_size,before.st_mtime_ns)!=(after_zip.st_size,after_zip.st_mtime_ns):return None,"jar_changed_during_hash"
    except OSError:return None,"jar_unreadable"
    return {"sha256":digest,"source_url":source,"path":resolved.relative_to(base).as_posix(),"size_bytes":size,
            "checksum_validation":"local_sha256_and_receipt_sha512" if upstream else "local_sha256_only",
            "receipt_reported_audit_status":receipt.get("audit_status","not_assessed_by_this_report"),"evidence_kind":"canonical_receipt"},None

def verify_direct(base,cache,row,record,policy,budget):
    rid=row.get("record_id");digest=row.get("sha256")
    artifact_rights.assert_allowed({"record_id":rid,"sha256":digest},policy)
    source=row.get("source_url")
    if not allowed_url(source):return None,"direct_source_invalid"
    if not source_linked(record,source,digest):return None,"direct_source_not_linked"
    raw=row.get("path")
    if not isinstance(raw,str) or not raw:return None,"direct_path_invalid"
    normalized=raw.replace(chr(92),"/")
    parts=PurePosixPath(normalized)
    if parts.is_absolute() or any(p in ("",".","..") or ":" in p for p in normalized.split("/")):
        return None,"direct_path_invalid"
    target=base.joinpath(*parts.parts)
    if target.suffix.lower()!=".jar" or target.is_symlink():return None,"direct_path_invalid"
    try:
        resolved=target.resolve(strict=True)
        if not resolved.is_relative_to(cache.resolve()) or not resolved.is_file():return None,"direct_path_outside_cache"
        before=resolved.stat();size=before.st_size
    except (OSError,ValueError):return None,"direct_jar_missing"
    expected_size=row.get("size_bytes")
    if expected_size is not None and (isinstance(expected_size,bool) or expected_size!=size):return None,"direct_jar_size_mismatch"
    if size>MAX_ARCHIVE:return None,"direct_jar_too_large"
    upstream=row.get("upstream_checksum") if row.get("upstream_checksum_algorithm")=="sha512" else None
    if upstream is not None and (not isinstance(upstream,str) or not SHA512.fullmatch(upstream)):return None,"direct_sha512_invalid"
    if budget["archive_bytes_hashed"]+size>MAX_TOTAL:raise BudgetExceeded("total archive byte budget exceeded")
    budget["archive_bytes_hashed"]+=size
    sha256=hashlib.sha256();sha512=hashlib.sha512() if upstream else None
    try:
        with resolved.open("rb") as stream:
            for block in iter(lambda:stream.read(1024*1024),b""):
                sha256.update(block)
                if sha512:sha512.update(block)
        if sha256.hexdigest()!=digest:return None,"direct_sha256_mismatch"
        if sha512 and sha512.hexdigest()!=upstream:return None,"direct_sha512_mismatch"
        if not zipfile.is_zipfile(resolved):return None,"direct_jar_not_zip"
        after=resolved.stat()
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):return None,"direct_jar_changed"
    except OSError:return None,"direct_jar_unreadable"
    return {"sha256":digest,"source_url":source,"path":resolved.relative_to(base).as_posix(),"size_bytes":size,
            "checksum_validation":"local_sha256_and_catalog_sha512" if upstream else "local_sha256_only",
            "receipt_reported_audit_status":"not_assessed_by_this_report","evidence_kind":"catalog_or_backlog"},None

def build(base,policy,records,catalog,backlog,hashes,policy_paths):
    base=base.resolve(strict=True)
    cache=(base/".cache/mod-research/artifacts").resolve(strict=True)
    if not cache.is_relative_to(base) or not cache.is_dir():raise ValueError("cache escapes project")
    fingerprints=fingerprint(policy_paths)
    by_id={r["record_id"]:r for r in records}
    if len(by_id)!=len(records):raise ValueError("duplicate research record")
    catalog_ids={r["record_id"] for r in catalog}; backlog_ids={r["record_id"] for r in backlog}
    catalog_keys={(r["record_id"],r["sha256"]) for r in catalog};backlog_keys={(r["record_id"],r["sha256"]) for r in backlog}
    candidates=collections.defaultdict(list); issues=collections.Counter();details=[];held_aliases=set();verified_keys=set()
    receipts=collections.Counter(); jars=collections.Counter(); budget={"archive_bytes_hashed":0}
    files=list(itertools.islice(cache.iterdir(),MAX_FILES+1))
    if len(files)>MAX_FILES:raise BudgetExceeded("cache entry count exceeded")
    files.sort(key=lambda p:p.name)
    for p in files:
        match=CANONICAL.fullmatch(p.name)
        if not match:continue
        rid=match.group(1)+":"+match.group(2);digest=match.group(3);ext=match.group(4)
        if rid in policy["record_ids"] or digest in policy["sha256"]:
            if rid not in policy["record_ids"]:held_aliases.add(rid)
            issues["held_canonical_"+ext]+=1;continue
        if ext=="jar":
            jars[(rid,digest)]+=1;continue
        receipts[(rid,digest)]+=1
        if fingerprint(policy_paths)!=fingerprints:raise ValueError("rights inputs changed during scan")
        if rid not in by_id:
            issues["receipt_unknown_record"]+=1;continue
        candidate,error=verify_candidate(base,cache,p,rid,digest,by_id[rid],policy,budget)
        if error:
            issues[error]+=1
            if len(details)<MAX_ERRORS:details.append({"record_id":rid,"sha256":digest,"reason":error})
            continue
        candidate["cataloged"]=(rid,digest) in catalog_keys
        candidate["in_backlog"]=(rid,digest) in backlog_keys
        candidates[rid].append(candidate);verified_keys.add((rid,digest))
    for row in catalog+backlog:
        rid=row.get("record_id");digest=row.get("sha256")
        if not isinstance(rid,str) or not isinstance(digest,str) or not artifact_rights.SHA.fullmatch(digest):
            raise ValueError("invalid catalog or backlog candidate identity")
        if rid in policy["record_ids"] or digest in policy["sha256"]:
            if rid not in policy["record_ids"]:held_aliases.add(rid)
            issues["held_catalog_or_backlog"]+=1;continue
        if (rid,digest) in verified_keys:continue
        if fingerprint(policy_paths)!=fingerprints:raise ValueError("rights inputs changed during scan")
        if rid not in by_id:
            issues["direct_unknown_record"]+=1;continue
        candidate,error=verify_direct(base,cache,row,by_id[rid],policy,budget)
        if error:
            issues[error]+=1
            if len(details)<MAX_ERRORS:details.append({"record_id":rid,"sha256":digest,"reason":error})
            continue
        candidate["cataloged"]=(rid,digest) in catalog_keys
        candidate["in_backlog"]=(rid,digest) in backlog_keys
        candidates[rid].append(candidate);verified_keys.add((rid,digest))
    if fingerprint(policy_paths)!=fingerprints:raise ValueError("rights inputs changed during scan")
    orphan=sum(1 for key in jars if key not in receipts)
    results=[]
    for record in sorted(records,key=lambda r:r["record_id"]):
        rid=record["record_id"]
        held=rid in policy["record_ids"]
        rows=sorted(candidates.get(rid,[]),key=lambda r:(r["sha256"],r["source_url"]))
        results.append({"type":"record","record_id":rid,"research_list":record["research_list"],
                        "status":"rights_held" if held else ("verified_source_linked_candidate" if rows else "rights_held_alias" if rid in held_aliases else "no_verified_candidate_in_scope"),
                        "held_alias_candidate":rid in held_aliases,
                        "cataloged_record":rid in catalog_ids,"backlog_record":rid in backlog_ids,
                        "candidate_count":len(rows),"candidates":rows})
    found=[r for r in results if r["status"]=="verified_source_linked_candidate"]
    per_list=collections.Counter(r["research_list"] for r in found)
    verified=sum(r["candidate_count"] for r in found)
    noncatalog=sum(not c["cataloged"] for r in found for c in r["candidates"])
    summary={"type":"coverage","schema":"eog-cache-coverage/v1",**hashes,
             "record_count":len(records),"verified_record_count":len(found),"verified_records_by_list":dict(sorted(per_list.items())),
             "verified_candidate_count":verified,"verified_uncatalogued_candidates":noncatalog,
             "rights_held_record_ids":sorted(policy["record_ids"]),"rights_held_sha256":sorted(policy["sha256"]),"held_alias_record_ids":sorted(held_aliases),
             "records_without_verified_candidate_in_scope":sum(r["status"]=="no_verified_candidate_in_scope" for r in results),
             "canonical_jars_without_receipt":orphan,"receipt_issues":dict(sorted(issues.items())),"issue_details":details,
             "issue_details_truncated":sum(v for k,v in issues.items() if not k.startswith("held_"))>len(details),
             "budget_used":{"archive_bytes_hashed":budget["archive_bytes_hashed"],"cache_entries":len(files)},
             "limits":{"archive_bytes":MAX_TOTAL,"per_archive_bytes":MAX_ARCHIVE,"cache_entries":MAX_FILES,"receipt_bytes":MAX_RECEIPT,"issue_details":MAX_ERRORS},
             "scan_incomplete":True,
             "scope":"Canonical receipts plus source-linked catalog/backlog paths under the project artifact cache. A SHA-256-matched ZIP/JAR is evidence of a cached candidate, not authentication of the provider, selection, legal redistribution, complete code analysis, loader behavior or runtime compatibility. Other cache locations and noncanonical files without catalog/backlog entries are outside scope; held IDs and hashes are not opened. Any receipt-reported audit status is not independently validated here."}
    return [summary]+results

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input-root",default="C:/EoG")
    g=p.add_mutually_exclusive_group(required=True);g.add_argument("--write",action="store_true");g.add_argument("--check",action="store_true")
    args=p.parse_args()
    try:
        base=Path(args.input_root).resolve(strict=True)
        if not ROOT.is_relative_to(base) or not (base/".git").exists():raise ValueError("input root must contain worktree and Git repository")
        policy=load_policy(base)
        paths=[base/"docs/research/artifact-rights-hold.json",base/"docs/research/artifact-catalog.jsonl",base/"docs/research/artifact-acquisition-backlog.jsonl"]
        before=fingerprint(paths)
        records,rh=read_jsonl(base/"docs/research/research-findings.jsonl")
        catalog,ch=read_jsonl(paths[1]);backlog,bh=read_jsonl(paths[2])
        policy_hash=hashlib.sha256(paths[0].read_bytes().replace(b"\r\n",b"\n")).hexdigest()
        rows=build(base,policy,records,catalog,backlog,{"research_sha256_lf_canonical":rh,"catalog_sha256_lf_canonical":ch,"backlog_sha256_lf_canonical":bh,"policy_sha256_lf_canonical":policy_hash},paths)
        if fingerprint(paths)!=before:raise ValueError("rights inputs changed during scan")
        if read_jsonl(base/"docs/research/research-findings.jsonl")[1]!=rh:raise ValueError("research input changed during scan")
        encoded="".join(json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n" for row in rows)
        if args.write:OUTPUT.write_text(encoded,encoding="utf-8",newline="\n");print("Wrote",len(rows)-1,"coverage records.")
        else:
            if OUTPUT.read_text(encoding="utf-8").replace("\r\n","\n")!=encoded:raise ValueError("cache coverage report is missing or stale")
            print("Cache coverage report matches source-linked local JAR receipts.")
        return 0
    except (OSError,ValueError,KeyError,TypeError,BudgetExceeded) as exc:
        print("ERROR:",exc,file=sys.stderr);return 1

if __name__=="__main__":raise SystemExit(main())
