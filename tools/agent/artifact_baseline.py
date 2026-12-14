"""Compare observed JAR declarations against the project's pinned development baseline."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import sys
import artifact_rights
from artifact_compat import in_range, NEOFORGE_METADATA, known_declared_owners, unowned_tables

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
LOCK = ROOT / 'tools/toolchain/lock.json'
OUTPUT = ROOT / 'docs/research/artifact-baseline-compatibility.jsonl'

# Official NeoForge 21.1.268 metadata depends on FML loader 4.0.45. Its
# checksum-verified VersionSupportMatrix bytecode retries these core-mod
# versions on Minecraft 1.21.1. This is a scoped static model, not a game run.
PINNED_MATRIX = {'minecraft': '1.21', 'neoforge': '21.0.166'}
MATRIX_SOURCE = 'https://github.com/neoforged/FancyModLoader/blob/44982c69cddbb01b27318dfcac0b3c707b3e94a9/loader/src/main/java/net/neoforged/fml/loading/VersionSupportMatrix.java'
MATRIX_LOADER_SHA256 = '8390398e67df23e72d85ed809685be2752c8ec545b7cbb6ad4b70fdc81e4dcd4'


def build(rows, baseline, lock_sha256):
    policy=artifact_rights.load_policy_with_backlog(rows)
    rows=[row for row in rows if not artifact_rights.is_held(row,policy)]
    versions = {'minecraft': baseline['minecraft'], 'neoforge': baseline['neoforge']}
    result = []
    for source in rows:
        for declaring, deps in source.get('declared_dependencies', {}).items():
            if declaring not in known_declared_owners(source):
                continue
            for dep in deps:
                name = dep.get('modId')
                if name not in versions:
                    continue
                kind = str(dep.get('type', 'required')).lower()
                direct_match = in_range(versions[name], dep.get('versionRange'))
                matrix_modeled = (baseline['minecraft'] == '1.21.1' and baseline['neoforge'] == '21.1.268'
                                  and source.get('dependency_metadata_source') == NEOFORGE_METADATA)
                fallback_version = PINNED_MATRIX[name] if matrix_modeled else None
                fallback_match = (in_range(fallback_version, dep.get('versionRange'))
                                  if direct_match is False and fallback_version is not None else None)
                fallback_applied = direct_match is False and fallback_match is True
                matched = True if fallback_applied else direct_match
                if source.get('dependency_metadata_source') != NEOFORGE_METADATA:
                    status = 'loader_scope_unknown'
                elif kind not in ('required','optional','incompatible','discouraged'):
                    status = 'dependency_type_unknown'
                elif matched is None:
                    status = 'range_unknown'
                elif kind in ('required','optional'):
                    status = ('within_loader_fallback_range' if fallback_applied else 'within_baseline_range') if matched else 'outside_baseline_range'
                elif kind == 'incompatible':
                    status = ('declared_incompatible_via_loader_fallback' if fallback_applied else 'declared_incompatible_with_baseline') if matched else 'range_does_not_apply'
                else:
                    status = ('discouraged_via_loader_fallback' if fallback_applied else 'discouraged_with_baseline') if matched else 'range_does_not_apply'
                result.append({'source_record_id':source['record_id'], 'source_sha256':source['sha256'],
                    'source_url':source['source_url'], 'source_metadata':source.get('dependency_metadata_source'),
                    'declaring_mod_id':declaring, 'dependency_mod_id':name, 'dependency_type':kind,
                    'declared_range':dep.get('versionRange'), 'declared_side':dep.get('side','BOTH'),
                    'declared_reason':dep.get('reason'), 'baseline_version':versions[name],
                    'baseline_source':'tools/toolchain/lock.json', 'baseline_source_sha256':lock_sha256,
                    'direct_baseline_match':direct_match, 'loader_fallback_version':fallback_version,
                    'loader_fallback_match':fallback_match, 'loader_fallback_applied':fallback_applied,
                    'loader_matrix_source':MATRIX_SOURCE if matrix_modeled else None,
                    'loader_matrix_jar_sha256':MATRIX_LOADER_SHA256 if matrix_modeled else None,
                    'status':status, 'scope':'Static limited range model against the pinned baseline; FML fallback is modeled only for the exact verified baseline. Loader execution, side applicability, selection and runtime remain unverified.'})
    return sorted(result,key=lambda x:(x['source_record_id'],x['source_sha256'],x['declaring_mod_id'],x['dependency_mod_id']))



def coverage(rows):
    policy=artifact_rights.load_policy_with_backlog(rows)
    held=artifact_rights.held_refs(rows,policy)
    unowned=unowned_tables(rows,policy)
    return {'type':'rights_hold_coverage','rights_hold_skipped':held,
            'unowned_dependency_tables':unowned,'scan_incomplete':bool(held or unowned),
            'scope':'Held candidate declarations and tables whose owners are not established are excluded from baseline comparisons.'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(); group.add_argument('--write',action='store_true'); group.add_argument('--check',action='store_true')
    args=parser.parse_args(); rows=[json.loads(s) for s in CATALOG.read_text(encoding='utf-8').splitlines() if s]
    raw=LOCK.read_bytes(); lock=json.loads(raw); results=build(rows,lock['neoforge_mdk'],hashlib.sha256(raw.replace(b'\r\n',b'\n')).hexdigest())
    coverage_row=coverage(rows)
    text=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for r in [coverage_row]+results)
    if args.write:
        OUTPUT.write_text(text,encoding='utf-8',newline='\n'); print('Wrote',len(results),'baseline comparisons.'); return 0
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n') != text:
            print('Baseline comparison is missing or stale.',file=sys.stderr); return 1
        print('Baseline comparison matches catalog and lock.'); return 0
    print(text,end=''); return 0


if __name__=='__main__':
    raise SystemExit(main())
