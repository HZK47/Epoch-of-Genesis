"""Audit pinned, researched wrapper candidates outside the mod-ID catalog.

Only one nested JAR level is inspected; no archive is extracted or executed.
"""
from __future__ import annotations
import argparse, hashlib, json, os, tempfile
from pathlib import Path
import sys
import artifact_catalog_ingest as ingest
import jar_audit
import nested_jar_audit as nested
import research_fetch

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = Path('docs/research/uncatalogued-container-inventory.jsonl')
PINNED = (
 ('excluded:000003','e548d26d582c5f84bf46e11c74288c54c17badbac3d5de9a98738c29912fbbc2'),
 ('excluded:000009','ca70b57df3a7a4e8d211fea7ff3ae77e768482af374f26bf953ff5fd755564f0'),
 ('excluded:000012','c8769a38b3cc1da2a7b2f5827d1a53a24cd1ef6d0784b1eb545569f5882a2ffb'),
 ('excluded:000016','340116c57f1aee1d8f69e8c120ae996c3057026b12e44ca960b1c2ee984a02ee'),
 ('manifest:001046','c3085a8ab45025ff581dbdeba334514611b68d41995cb8685264a595029de969'),
 ('manifest:000920','a66a3e25d4f9029eb4d9c044bba5718e0aa1b35269e7ece308f509143385150e'),
 ('reserve:000021','f653c453d12e9b6b4db0a2abbac1fd1de25753950167b9bbf5b1f695f2cafb91'),
 ('reserve:000104','082f181eac3d4b65a50a071605ca80174fea4262e1b2c0562a00c5ed05140507'),
)


def inspect_one(root, record_id, sha256, index, catalog_ids):
    """Verify a pinned receipt against cached bytes, audit and source-linked research."""
    root = root.resolve()
    stem = record_id.replace(':','-') + '--' + sha256
    receipt_path = ingest.under(root, ingest.CACHE / (stem + '.json'), ingest.CACHE)
    receipt = ingest.read_json(receipt_path)
    if receipt.get('record_id') != record_id or receipt.get('sha256') != sha256:
        raise ValueError('pinned receipt identity mismatch')
    jar = ingest.under(root, receipt['path'], ingest.CACHE)
    if jar.name != stem + '.jar' or jar.stat().st_size != receipt.get('size_bytes') or jar.stat().st_size > ingest.MAX_JAR:
        raise ValueError('pinned JAR path or size mismatch')
    record = index.get(record_id)
    if not record or record.get('name') != receipt.get('name'):
        raise ValueError('pinned record identity mismatch')
    source = research_fetch.https_url(receipt.get('source_url'))
    research_fetch.https_url(receipt.get('checksum_source'))
    findings = record.get('fresh_research',{}).get('findings',[])
    if not any(f.get('field') in ('artifact_candidate','alternative_candidate') and f.get('source_url') == source and sha256 in f.get('summary','') for f in findings):
        raise ValueError('matching source-linked candidate research missing')
    expected512 = receipt.get('upstream_checksum')
    if receipt.get('upstream_checksum_algorithm') != 'sha512' or not isinstance(expected512,str) or len(expected512)!=128 or any(c not in '0123456789abcdef' for c in expected512):
        raise ValueError('upstream SHA-512 receipt unavailable')
    h256, h512 = hashlib.sha256(), hashlib.sha512()
    with jar.open('rb') as handle:
        for block in iter(lambda: handle.read(1024*1024), b''):
            h256.update(block); h512.update(block)
    if h256.hexdigest()!=sha256 or h512.hexdigest()!=expected512:
        raise ValueError('cached bytes do not match receipt hashes')
    audit_path=ingest.under(root,ingest.CACHE/(stem+'.audit.json'),ingest.CACHE)
    audit=ingest.read_json(audit_path);artifact=audit.get('artifact',{})
    if (audit.get('schema')!='eog-static-jar-audit/v1' or artifact.get('record_id_supplied')!=record_id or
        artifact.get('sha256')!=sha256 or artifact.get('size_bytes')!=jar.stat().st_size or
        ingest.under(root,artifact['path'],ingest.CACHE)!=jar):
        raise ValueError('outer audit identity mismatch')
    result=nested.inspect_parent(receipt)
    result.update(type='candidate',outer_metadata=audit.get('loader_metadata',{}),
                  outer_services=audit.get('indicators',{}).get('services',[]),
                  outer_class_scan=audit.get('class_scan',{}),
                  outer_audit_errors=audit.get('errors',[]),
                  present_in_mod_id_catalog=(record_id,sha256) in catalog_ids,
                  scope='Pinned research candidate only; no selection, installation, loader negotiation or runtime conclusion.')
    return result


def build(root=ROOT,pinned=PINNED):
    if len(pinned)>100: raise ValueError('pinned candidate limit exceeded')
    rows=[json.loads(x) for x in (root/ingest.INDEX).read_text(encoding='utf-8-sig').splitlines() if x]
    index={r['record_id']:r for r in rows}
    if len(index)!=len(rows):raise ValueError('duplicate research identity')
    catalog=[json.loads(x) for x in (root/ingest.CATALOG).read_text(encoding='utf-8-sig').splitlines() if x]
    catalog_ids={(r['record_id'],r['sha256']) for r in catalog}
    if len(catalog_ids)!=len(catalog):raise ValueError('duplicate catalog identity')
    records=[inspect_one(root,rid,sha,index,catalog_ids) for rid,sha in pinned]
    summary={'type':'coverage','schema':'eog-uncatalogued-wrapper-inventory/v1',
             'pinned_candidates':len(records),'embedded_jars':sum(len(r['nested']) for r in records),
             'incomplete_candidates':sum(bool(r['scan_incomplete']) for r in records),
             'limitations':['Pinned candidates only, not all uncatalogued artifacts.',
                'Recorded SHA-512 comparisons verify cached bytes against receipts; source authentication relies on prior provider evidence.',
                'One nested level only, with class-count and byte limits; deeper JARs, native code and runtime are unverified.',
                'Observed embedded metadata does not establish loader selection, dependency closure, or pack approval.']}
    return [summary]+records


def main():
    parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group();g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true');args=parser.parse_args()
    try:
        report=build();text=''.join(json.dumps(r,sort_keys=True,ensure_ascii=True,default=str,separators=(',',':'))+'\n' for r in report);out=ROOT/OUTPUT
        if args.write:
            tmp=None
            try:
                with tempfile.NamedTemporaryFile(mode='w',encoding='utf-8',newline='\n',dir=out.parent,delete=False) as handle:
                    tmp=Path(handle.name);handle.write(text)
                os.replace(tmp,out)
            finally:
                if tmp and tmp.exists():tmp.unlink()
            print('Wrote pinned uncatalogued container inventory for',len(report)-1,'candidates.')
        elif args.check:
            if not out.is_file() or out.read_text(encoding='utf-8').replace('\r\n','\n')!=text:
                print('ERROR: uncatalogued container inventory missing or stale',file=sys.stderr);return 1
            print('Uncatalogued container inventory matches research and local JARs.')
        else:print(text,end='')
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print('ERROR: '+str(exc),file=sys.stderr);return 1

if __name__=='__main__':raise SystemExit(main())
