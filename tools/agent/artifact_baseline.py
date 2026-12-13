"""Compare observed JAR declarations against the project's pinned development baseline."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
from artifact_compat import in_range, NEOFORGE_METADATA

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
LOCK = ROOT / 'tools/toolchain/lock.json'
OUTPUT = ROOT / 'docs/research/artifact-baseline-compatibility.jsonl'


def build(rows, baseline, lock_sha256):
    versions = {'minecraft': baseline['minecraft'], 'neoforge': baseline['neoforge']}
    result = []
    for source in rows:
        for declaring, deps in source.get('declared_dependencies', {}).items():
            for dep in deps:
                name = dep.get('modId')
                if name not in versions:
                    continue
                kind = str(dep.get('type', 'required')).lower()
                matched = in_range(versions[name], dep.get('versionRange'))
                if source.get('dependency_metadata_source') != NEOFORGE_METADATA:
                    status = 'loader_scope_unknown'
                elif kind not in ('required','optional','incompatible','discouraged'):
                    status = 'dependency_type_unknown'
                elif matched is None:
                    status = 'range_unknown'
                elif kind in ('required','optional'):
                    status = 'within_baseline_range' if matched else 'outside_baseline_range'
                elif kind == 'incompatible':
                    status = 'declared_incompatible_with_baseline' if matched else 'range_does_not_apply'
                else:
                    status = 'discouraged_with_baseline' if matched else 'range_does_not_apply'
                result.append({'source_record_id':source['record_id'], 'source_sha256':source['sha256'],
                    'source_url':source['source_url'], 'source_metadata':source.get('dependency_metadata_source'),
                    'declaring_mod_id':declaring, 'dependency_mod_id':name, 'dependency_type':kind,
                    'declared_range':dep.get('versionRange'), 'declared_side':dep.get('side','BOTH'),
                    'declared_reason':dep.get('reason'), 'baseline_version':versions[name],
                    'baseline_source':'tools/toolchain/lock.json', 'baseline_source_sha256':lock_sha256,
                    'status':status, 'scope':'Static candidate declaration against pinned development baseline only; artifact identity, side applicability, final pack selection and runtime remain unverified.'})
    return sorted(result,key=lambda x:(x['source_record_id'],x['source_sha256'],x['declaring_mod_id'],x['dependency_mod_id']))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(); group.add_argument('--write',action='store_true'); group.add_argument('--check',action='store_true')
    args=parser.parse_args(); rows=[json.loads(s) for s in CATALOG.read_text(encoding='utf-8').splitlines() if s]
    raw=LOCK.read_bytes(); lock=json.loads(raw); results=build(rows,lock['neoforge_mdk'],hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest())
    text=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for r in results)
    if args.write:
        OUTPUT.write_text(text,encoding='utf-8',newline='\n'); print('Wrote',len(results),'baseline comparisons.'); return 0
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n') != text:
            print('Baseline comparison is missing or stale.',file=sys.stderr); return 1
        print('Baseline comparison matches catalog and lock.'); return 0
    print(text,end=''); return 0


if __name__=='__main__':
    raise SystemExit(main())
