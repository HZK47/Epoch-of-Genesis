"""Summarize bounded prior bytecode audit signals; never inspect held artifacts or execute code."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import artifact_catalog_ingest as ingest
import artifact_rights

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
OUTPUT=ROOT/'docs/research/artifact-audit-signals.jsonl'
MAX_AUDIT_BYTES=4*1024*1024
MAX_TOTAL_AUDIT_BYTES=128*1024*1024
MAX_CANDIDATES=10_000
MAX_CLASSES_PER_CATEGORY=3
MAX_REFERENCES_PER_CLASS=2
CATEGORIES=('mixin','event_hooks','registry_references','networking','world_or_chunk',
            'entities','commands','client_references','filesystem_references',
            'process_references','reflection_references')


def build(rows):
    if len(rows)>MAX_CANDIDATES:raise ValueError('Candidate count exceeds limit')
    policy=artifact_rights.load_policy_with_backlog(rows)
    seen=set();output=[];used=0
    held=artifact_rights.held_refs(rows,policy)
    for r in sorted(rows,key=lambda x:(x['record_id'],x['sha256'])):
        key=(r['record_id'],r['sha256'])
        if key in seen:raise ValueError('Duplicate catalog identity')
        seen.add(key)
        ref={'record_id':r['record_id'],'sha256':r['sha256'],'source_url':r['source_url']}
        if artifact_rights.is_held(r,policy):
            output.append(dict(ref,inspection_status='rights_review_hold',scan_incomplete=True,categories=None))
            continue
        try:
            path=ingest.under(ROOT,Path(r['inspection_report']),ingest.CACHE)
            if not path.name.endswith('.audit.json'):raise ValueError('Expected audit JSON')
            size=path.stat().st_size
            if size>MAX_AUDIT_BYTES or used+size>MAX_TOTAL_AUDIT_BYTES:raise ValueError('Audit size or aggregate read limit exceeded')
            used+=size
            audit=json.loads(path.read_text(encoding='utf-8-sig'))
            artifact=audit['artifact']
            if (audit.get('schema')!='eog-static-jar-audit/v1' or artifact.get('record_id_supplied')!=r['record_id']
                or artifact.get('sha256')!=r['sha256'] or artifact.get('size_bytes')!=r['size_bytes']):
                raise ValueError('Audit identity does not match catalog')
            source=artifact.get('source_url_supplied')
            source_status=('matching' if source==r['source_url'] else 'not_supplied' if source is None else 'different')
            counts=audit['counts'];indicators=audit['indicators'];scan=audit['class_scan'];errors=audit['errors']
            if not isinstance(counts,dict) or not isinstance(indicators,dict) or not isinstance(scan,dict) or not isinstance(errors,list):
                raise ValueError('Malformed audit fields')
            categories={}
            for category in CATEGORIES:
                count=counts.get('bytecode_classes:'+category,0)
                samples=indicators.get('bytecode:'+category,[])
                if not isinstance(count,int) or count<0 or not isinstance(samples,list):
                    raise ValueError('Malformed bytecode evidence')
                examples=[]
                for sample in samples[:MAX_CLASSES_PER_CATEGORY]:
                    if not isinstance(sample,dict) or not isinstance(sample.get('class'),str) or not isinstance(sample.get('references'),list):
                        raise ValueError('Malformed bytecode example')
                    refs=sample['references']
                    if any(not isinstance(v,str) for v in refs):raise ValueError('Malformed bytecode reference')
                    examples.append({'class':sample['class'],'references':refs[:MAX_REFERENCES_PER_CLASS],
                                     'references_truncated':len(refs)>MAX_REFERENCES_PER_CLASS})
                categories[category]={'observed_class_count':count,'examples':examples,
                                      'examples_truncated':count>len(examples)}
            incomplete=bool(source_status!='matching' or errors or scan.get('skipped_due_to_limits',0) or
                            indicators.get('nested_archives') or indicators.get('uninspected_native_bundles') or
                            indicators.get('uninspected_bulk_data'))
            output.append(dict(ref,inspection_status='summarized_prior_audit',scan_incomplete=incomplete,
                               class_scan=scan,audit_source_url_supplied=source,audit_source_status=source_status,outer_audit_error_count=len(errors),
                               uninspected_nested_archives=len(indicators.get('nested_archives',[])),
                               uninspected_native_bundles=len(indicators.get('uninspected_native_bundles',[])),
                               uninspected_bulk_data=len(indicators.get('uninspected_bulk_data',[])),
                               categories=categories))
        except (OSError,ValueError,KeyError,TypeError,RecursionError) as exc:
            output.append(dict(ref,inspection_status='audit_unavailable',scan_incomplete=True,categories=None,error=str(exc)))
    counts={}
    for r in output:counts[r['inspection_status']]=counts.get(r['inspection_status'],0)+1
    header={'type':'coverage','schema':'eog-audit-signals/v1','catalog_artifacts':len(rows),
            'rights_hold_skipped':held,'status_counts':counts,'audit_bytes_read':used,
            'scan_incomplete':any(r['scan_incomplete'] for r in output),
            'limits':{'max_candidates':MAX_CANDIDATES,'max_audit_bytes':MAX_AUDIT_BYTES,
                      'max_total_audit_bytes':MAX_TOTAL_AUDIT_BYTES,'max_classes_per_category':MAX_CLASSES_PER_CATEGORY,
                      'max_references_per_class':MAX_REFERENCES_PER_CLASS},
            'scope':'Prior bounded outer-class constant-pool observations only. Counts are not loaded registries or executed behavior; class reachability, sides, nested contents, selection, APIs and runtime remain unresolved. Missing, held and incomplete audits are explicit; audit source-URL mismatches are retained. Original audits limit samples to 20 classes per category, five references per class and 240 characters per reference. Cached JAR bytes are not reverified by this summary.'}
    return [header]+output


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--write',action='store_true');mode.add_argument('--check',action='store_true')
    args=parser.parse_args()
    try:
        rows=[json.loads(x) for x in CATALOG.read_text(encoding='utf8').splitlines() if x]
        report=build(rows)
        text=''.join(json.dumps(r,sort_keys=True,ensure_ascii=False,separators=(',',':'))+'\n' for r in report)
        if args.write:
            OUTPUT.write_text(text,encoding='utf8',newline='\n')
            print('Wrote',len(rows),'prior-audit signal summaries.')
        elif not OUTPUT.exists() or OUTPUT.read_text(encoding='utf8').replace('\r\n','\n')!=text:
            print('Audit signal inventory is missing or stale.',file=sys.stderr);return 1
        else:print('Audit signal inventory matches available prior audits and policy.')
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print('ERROR:',exc,file=sys.stderr);return 1


if __name__=='__main__':raise SystemExit(main())
