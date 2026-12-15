"""Report EOG appearance coverage against a supplied, versioned item registry.

Inputs are CSVs. The registry contains a required item_id column; the optional
coverage file contains item_id,status,texture_path,review_evidence. A registry
is an input, not generated or guessed here. Report only; no game launch.
"""
import argparse
import csv
import hashlib
import io
import json
import struct
import tomllib
import zlib
from urllib.parse import urlsplit
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
ITEM = re.compile(r"[a-z0-9_.-]+:[a-z0-9_./-]+\Z")
STATES = ("missing", "planned", "in_progress", "implemented", "reviewed")


def local(value):
    path = (ROOT / value).resolve()
    if not path.is_relative_to(ROOT): raise ValueError("Inputs and assets must stay inside the project")
    return path


def parse_rows(source, required):
    reader = csv.DictReader(source)
    if not reader.fieldnames or not set(required).issubset(reader.fieldnames):
        raise ValueError("Missing required CSV columns: " + ", ".join(required))
    rows = list(reader)
    seen = set()
    for row in rows:
        item = row["item_id"].strip()
        if not ITEM.fullmatch(item) or item in seen: raise ValueError("Invalid or duplicate item ID: " + item)
        row["item_id"] = item; seen.add(item)
    return rows


def read_rows(path, required):
    with path.open(newline="", encoding="utf-8-sig") as source:
        return parse_rows(source,required)


def report(registry, coverage=None, registry_version=None, provenance=None, *, _registry_rows=None, _coverage_rows=None):
    registry_rows = read_rows(registry, ("item_id",)) if _registry_rows is None else _registry_rows
    if not registry_rows: raise ValueError("Registry must be nonempty; do not infer coverage from an empty list")
    vanilla = {row["item_id"] for row in registry_rows if row["item_id"].startswith("minecraft:")}
    if not vanilla: raise ValueError("Registry has no minecraft: items")
    items = {row["item_id"] for row in registry_rows}
    coverage_rows = [] if coverage is None else (read_rows(coverage, ("item_id","status","texture_path","review_evidence")) if _coverage_rows is None else _coverage_rows)
    entries = {r["item_id"]: r for r in coverage_rows}
    unknown = sorted(set(entries) - items)
    if unknown: raise ValueError("Coverage entries absent from supplied registry: " + ", ".join(unknown[:10]))
    counts = {status: 0 for status in STATES}
    missing = []
    scoped_counts = {"vanilla": {state: 0 for state in STATES}, "other": {state: 0 for state in STATES}}
    for item in sorted(items):
        entry = entries.get(item, {})
        status = entry.get("status", "missing").strip() or "missing"
        if status not in STATES: raise ValueError("Unknown status for " + item)
        texture = entry.get("texture_path", "").strip()
        evidence = entry.get("review_evidence", "").strip()
        if status in ("implemented", "reviewed"):
            if not texture or local(texture).suffix.lower() != ".png" or not local(texture).is_file():
                raise ValueError("Implemented/reviewed item requires an existing project-local PNG: " + item)
        if status == "reviewed" and not evidence: raise ValueError("Reviewed item requires recorded review evidence: " + item)
        counts[status] += 1
        scoped_counts["vanilla" if item in vanilla else "other"][status] += 1
        if status == "missing": missing.append(item)
    return {"registry_version": registry_version or "UNRECORDED", "registry_provenance": provenance or "UNRECORDED", "registry_items": len(items), "vanilla_registry_items": len(vanilla), "other_registry_items": len(items - vanilla), "counts": counts, "counts_by_scope": scoped_counts, "missing_items": missing, "note": "Input-relative coverage only; non-vanilla IDs are limited to those actually supplied and are not evidence of complete pack enumeration. Asset paths and review claims are not proof of visual or in-game acceptance. Vanilla fallback uses installed Minecraft assets."}


MAX_PNG_BYTES = 32 * 1024 * 1024
MAX_PNG_INFLATED = 64 * 1024 * 1024
MAX_CSV_BYTES = 16 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def validate_png(path):
    """Bounded structural/decompression checks, not proof of in-game rendering."""
    with path.open('rb') as src:
        data = src.read(MAX_PNG_BYTES + 1)
    if len(data) > MAX_PNG_BYTES: raise ValueError('PNG exceeds byte limit')
    if not data.startswith(PNG_SIGNATURE): raise ValueError('invalid PNG signature')
    pos=8; header=None; idat=[]; ended=False; after_idat=False; palette=False; palette_entries=0
    while pos+12<=len(data):
        size=struct.unpack('>I',data[pos:pos+4])[0]; kind=data[pos+4:pos+8]; stop=pos+12+size
        if stop>len(data): raise ValueError('truncated PNG chunk')
        payload=data[pos+8:stop-4]
        if len(kind)!=4 or not all(65<=v<=90 or 97<=v<=122 for v in kind) or kind[2]&32:
            raise ValueError('invalid PNG chunk type')
        if zlib.crc32(kind+payload)&0xffffffff != struct.unpack('>I',data[stop-4:stop])[0]:
            raise ValueError('PNG chunk CRC mismatch')
        if pos==8 and kind!=b'IHDR': raise ValueError('PNG header missing')
        if kind==b'IHDR':
            if header is not None or size!=13: raise ValueError('invalid PNG header')
            header=struct.unpack('>IIBBBBB',payload)
        elif kind==b'PLTE':
            if palette or idat or not size or size>768 or size%3: raise ValueError('invalid PNG palette')
            palette=True; palette_entries=size//3
        elif kind==b'IDAT':
            if after_idat: raise ValueError('PNG IDAT chunks are not contiguous')
            idat.append(payload)
        elif kind==b'IEND':
            if size or not idat: raise ValueError('invalid PNG ending')
            ended=True; pos=stop; break
        else:
            if kind[0]&32==0: raise ValueError('unsupported critical PNG chunk')
            if idat: after_idat=True
        pos=stop
    if not header or not idat or not ended or pos!=len(data): raise ValueError('incomplete PNG')
    w,h,bits,color,compression,filter_method,interlace=header
    allowed={0:(1,2,4,8,16),2:(8,16),3:(1,2,4,8),4:(8,16),6:(8,16)}
    if not (0<w<=4096 and 0<h<=4096) or color not in allowed or bits not in allowed[color]: raise ValueError('invalid PNG dimensions or color format')
    if compression or filter_method or interlace: raise ValueError('unsupported PNG compression/filter/interlace method')
    if (color==3 and (not palette or palette_entries>2**bits)) or (color in (0,4) and palette): raise ValueError('invalid PNG palette for color format')
    channels={0:1,2:3,3:1,4:2,6:4}[color]
    stride=(w*channels*bits+7)//8; expected=h*(stride+1)
    if expected>MAX_PNG_INFLATED: raise ValueError('PNG decoded size exceeds limit')
    try:
        decoder=zlib.decompressobj(); decoded=decoder.decompress(b''.join(idat),expected+1)
    except zlib.error as exc: raise ValueError('invalid PNG compressed data') from exc
    if len(decoded)!=expected or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        raise ValueError('invalid PNG decoded size or trailing data')
    if any(decoded[offset] > 4 for offset in range(0,expected,stride+1)): raise ValueError('invalid PNG scanline filter')
    return {'width':w,'height':h,'sha256':hashlib.sha256(data).hexdigest()}


def valid_provenance(value):
    if not isinstance(value,str) or not value.strip(): return False
    value=value.strip()
    if value.startswith('project:'):
        name=value[len('project:'):]
        try: return bool(name) and local(name).is_file()
        except (ValueError,OSError): return False
    try:
        url=urlsplit(value)
        return url.scheme=='https' and bool(url.hostname) and not url.username and not url.password and not url.query and url.port in (None,443)
    except ValueError: return False


def strict_report(registry,coverage=None,registry_version=None,provenance=None,registry_sha256=None):
    """Check input integrity and artwork structurally, never claim full coverage."""
    def snapshot(path,required):
        resolved=path.resolve()
        if not resolved.is_relative_to(ROOT) or not resolved.is_file():
            raise ValueError('Strict CSV must be project-local')
        with resolved.open('rb') as source: raw=source.read(MAX_CSV_BYTES+1)
        if len(raw)>MAX_CSV_BYTES: raise ValueError('Strict CSV exceeds size limit')
        return raw,parse_rows(io.StringIO(raw.decode('utf-8-sig'),newline=''),required)
    registry_raw,registry_rows=snapshot(registry,('item_id',))
    coverage_rows=[] if coverage is None else snapshot(coverage,('item_id','status','texture_path','review_evidence'))[1]
    result=report(registry,coverage,registry_version,provenance,_registry_rows=registry_rows,_coverage_rows=coverage_rows)
    problems=[]; warnings=[]
    target=tomllib.loads((ROOT/'pack/pack.toml').read_text(encoding='utf-8')).get('versions',{}).get('minecraft')
    if not isinstance(target,str) or not target or registry_version != target:
        problems.append({'type':'registry_version_mismatch_or_missing','expected':target,'provided':registry_version})
    if not valid_provenance(provenance): problems.append({'type':'registry_provenance_missing_or_invalid'})
    registry_digest=hashlib.sha256(registry_raw).hexdigest()
    if not isinstance(registry_sha256,str) or not re.fullmatch(r'[0-9a-fA-F]{64}',registry_sha256):
        problems.append({'type':'registry_expected_sha256_missing_or_invalid'})
    elif registry_sha256.lower()!=registry_digest: problems.append({'type':'registry_sha256_mismatch','observed':registry_digest})
    entries=coverage_rows
    checked={}; by_digest={}
    for entry in entries:
        if entry.get('status','').strip() not in ('implemented','reviewed'): continue
        item=entry['item_id']; path=local(entry.get('texture_path','').strip())
        if path not in checked:
            try: checked[path]=(validate_png(path),None)
            except (ValueError,OSError,struct.error) as exc: checked[path]=(None,str(exc))
        info,error=checked[path]
        if error: problems.append({'type':'invalid_or_unsupported_png','item_id':item,'detail':error})
        else: by_digest.setdefault(info['sha256'],[]).append(item)
    for digest,items in sorted(by_digest.items()):
        if len(items)>1: warnings.append({'type':'identical_png_bytes_reused','sha256':digest,'item_ids':sorted(items)})
    result['strict']={'target_minecraft':target,'registry_sha256':registry_digest}
    result['strict'].update({'validation_pass':not problems,'issues':problems,'warnings':warnings,
        'registry_source_attribution':'provided_but_not_independently_verified' if valid_provenance(provenance) else 'missing_or_invalid',
        'all_supplied_items_marked_reviewed':result['counts']['reviewed']==result['registry_items'],
        'reviewed_coverage_complete':not problems and result['counts']['reviewed']==result['registry_items'],
        'reviewed_coverage_basis':'Supplied registry IDs and user-reported review claims only; reviews are not independently authenticated.',
        'complete_registry_or_visual_acceptance_proven':False,
        'limitations':['Registry provenance, completeness and review claims are not independently authenticated.',
                       'Byte-identical PNG files are warnings; shared art can be intentional and visually identical files with different bytes are not detected.',
                       'PNG checks are bounded structural checks, not a complete PNG specification or renderer; interlaced PNGs are unsupported.',
                       'CSV counts and hashes describe the captured snapshot, not later file changes; no game or visual acceptance is established.']})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("registry", help="Project-local authoritative item ID CSV")
    parser.add_argument("--coverage", help="Project-local coverage CSV")
    parser.add_argument("--registry-version", help="Exact Minecraft version")
    parser.add_argument("--provenance", help="Registry source and revision")
    parser.add_argument("--strict", action="store_true", help="Validate registry provenance, target version and bounded PNG structure")
    parser.add_argument("--registry-sha256", help="Expected SHA-256 of the supplied registry (required in strict mode)")
    args = parser.parse_args()
    registry=local(args.registry); coverage=local(args.coverage) if args.coverage else None
    result=(strict_report(registry,coverage,args.registry_version,args.provenance,args.registry_sha256)
            if args.strict else report(registry,coverage,args.registry_version,args.provenance))
    print(json.dumps(result, indent=2))
    if args.strict and not result['strict']['validation_pass']: raise SystemExit(2)


if __name__ == "__main__": main()
