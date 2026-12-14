"""Inventory candidate class headers against Java 21, without loading mod code.

This is an outer-JAR byte-header scan only; no runtime class selection is inferred.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zipfile
import zlib
import lzma
import jar_audit
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
OUTPUT = ROOT / 'docs/research/artifact-java-headers.jsonl'
JAVA_MAJOR = 65  # Java SE 21
LIMITS = {'catalog_bytes': 32 * 1024 * 1024, 'catalog_candidates': 10000,
          'archive_bytes_total': 8 * 1024 * 1024 * 1024,
          'zip_entries_total': 2200000, 'classes_per_candidate': 20000,
          'class_headers_total': 500000, 'class_member_bytes': jar_audit.MAX_CLASS,
          'examples_per_candidate': 30}
VERSIONED = re.compile(r'^META-INF/versions/([1-9][0-9]*)/(.+\.class)$')
ERRORS = (ValueError, OSError, zipfile.BadZipFile, EOFError, RuntimeError,
          NotImplementedError, zlib.error, lzma.LZMAError, KeyError)


def header_findings(data):
    if len(data) != 8:
        return None, None, ['truncated_header']
    if data[:4] != b'\xca\xfe\xba\xbe':
        return None, None, ['invalid_magic']
    minor, major = struct.unpack('>HH', data[4:])
    issues = []
    if major > JAVA_MAJOR: issues.append('newer_than_java_21')
    if major < 45: issues.append('unsupported_old_major')
    if major >= 56 and minor not in (0, 65535): issues.append('invalid_minor_for_major')
    if major >= 56 and minor == 65535:
        issues.append('preview_java_21' if major == JAVA_MAJOR else 'preview_other_java_release')
    return major, minor, issues


def scan(rows, digest):
    policy = artifact_rights.load_policy_with_backlog(rows)
    if len(rows) > LIMITS['catalog_candidates']:
        raise ValueError('catalog candidate limit exceeded')
    totals = Counter()
    budget = Counter()
    records = []
    for row in sorted(rows, key=lambda r:(r['record_id'], r['sha256'], r['path'])):
        ref = {k: row.get(k) for k in ('record_id','name','sha256','source_url')}
        item = {'type':'candidate', 'artifact':ref, 'class_entries':0, 'headers_attempted':0,
                'headers_inspected':0, 'classes_skipped':0, 'versions':{}, 'issue_counts':{},
                'issue_examples':[], 'examples_truncated':False, 'nested_jars_uninspected':0,
                'scan_incomplete':False, 'archive_error':None}
        versions, issues = Counter(), Counter()
        def example(path, flags, major=None, minor=None):
            if len(item['issue_examples']) >= LIMITS['examples_per_candidate']:
                item['examples_truncated'] = True
                return
            match = VERSIONED.fullmatch(path)
            directory_version = int(match.group(1)) if match and len(match.group(1)) <= 4 else None
            item['issue_examples'].append({'path':path, 'major':major, 'minor':minor, 'issues':flags,
                'versioned_directory':directory_version,
                'path_scope':'versioned_directory' if directory_version is not None and directory_version >= 9 else 'ordinary_or_unknown'})
        try:
            artifact_rights.assert_allowed(row, policy)
            path=jar_audit.local_path(row['path'])
            jar_audit.validate_url(row.get('source_url'))
            before=path.stat()
            if budget['archive_bytes'] + before.st_size > LIMITS['archive_bytes_total']:
                raise ValueError('aggregate archive byte limit exceeded')
            budget['archive_bytes'] += before.st_size
            with path.open('rb') as handle:
                if hashlib.file_digest(handle,'sha256').hexdigest() != row['sha256']:
                    raise ValueError('cached JAR digest differs from catalog')
                handle.seek(0)
                with zipfile.ZipFile(handle) as archive:
                    infos=archive.infolist()
                    jar_audit.validate_entries(infos)
                    if budget['zip_entries'] + len(infos) > LIMITS['zip_entries_total']:
                        raise ValueError('aggregate ZIP entry limit exceeded')
                    budget['zip_entries'] += len(infos)
                    item['nested_jars_uninspected']=sum(not i.is_dir() and i.filename.endswith('.jar') for i in infos)
                    if item['nested_jars_uninspected']: item['scan_incomplete']=True
                    for info in sorted(infos, key=lambda i:i.filename):
                        if info.is_dir() or not info.filename.endswith('.class'): continue
                        item['class_entries'] += 1
                        if (item['headers_attempted'] >= LIMITS['classes_per_candidate'] or
                            budget['headers_attempted'] >= LIMITS['class_headers_total'] or
                            info.file_size > LIMITS['class_member_bytes']):
                            item['classes_skipped'] += 1
                            item['scan_incomplete'] = True
                            continue
                        item['headers_attempted'] += 1
                        budget['headers_attempted'] += 1
                        try:
                            with archive.open(info) as stream:
                                data=stream.read(8)
                            major,minor,flags=header_findings(data)
                            item['headers_inspected'] += 1
                            if major is not None: versions[f'{major}.{minor}'] += 1
                            if 'invalid_magic' in flags or 'truncated_header' in flags:
                                item['scan_incomplete'] = True
                            if flags:
                                issues.update(flags)
                                example(info.filename,flags,major,minor)
                        except ERRORS as exc:
                            item['scan_incomplete'] = True
                            issues['header_read_error'] += 1
                            example(info.filename,['header_read_error: '+str(exc)])
            after=path.stat()
            if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):
                raise ValueError('cached JAR changed during inspection')
        except ERRORS as exc:
            item['scan_incomplete']=True
            item['archive_error']=str(exc)
            # Partial observations cannot be relied on if the archive changed or failed.
            item['class_entries']=item['headers_attempted']=item['headers_inspected']=item['classes_skipped']=0
            item['issue_examples']=[];item['examples_truncated']=False;item['nested_jars_uninspected']=0
            versions.clear();issues.clear()
        item['versions']=dict(sorted(versions.items()))
        item['issue_counts']=dict(sorted(issues.items()))
        totals.update({'candidates':1,'incomplete_candidates':int(item['scan_incomplete']),
            'archive_errors':int(item['archive_error'] is not None),'class_entries':item['class_entries'],
            'headers_attempted':item['headers_attempted'],'headers_inspected':item['headers_inspected'],
            'classes_skipped':item['classes_skipped'],'nested_jars_uninspected':item['nested_jars_uninspected']})
        for flag,count in issues.items():totals['issue:'+flag] += count
        records.append(item)
    coverage={'type':'coverage','schema':'eog-java-class-headers/v1',
        'catalog_sha256_lf_canonical':digest,'java_runtime_baseline':'21','max_standard_class_major':JAVA_MAJOR,
        'totals':dict(sorted(totals.items())),'budget_used':dict(sorted(budget.items())),
        'limits':LIMITS,'scan_incomplete':bool(totals['incomplete_candidates']),
        'spec_sources':['https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html',
                        'https://docs.oracle.com/en/java/javase/21/docs/specs/jar/jar.html'],
        'limitations':['Only the first eight bytes of outer class entries are read; class bodies, API availability, reachability and runtime are not verified.',
          'Candidates include excluded and alternative artifacts and are not selected or installed.',
          'Versioned directories are labeled only by path: manifest activation, loader handling and which entry a JVM actually loads are unresolved.',
          'Nested JARs, native binaries, skipped files and failed archives are not inspected.',
          'A newer or preview class version is a conditional investigation lead, not proof of a startup failure.']}
    coverage['rights_hold_skipped'] = artifact_rights.held_refs(rows, policy)
    return [coverage]+records


def strict_pairs(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate catalog JSON key')
        d[k]=v
    return d


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    g=parser.add_mutually_exclusive_group();g.add_argument('--write',action='store_true');g.add_argument('--check',action='store_true')
    args=parser.parse_args()
    try:
        if CATALOG.stat().st_size > LIMITS['catalog_bytes']:raise ValueError('catalog byte limit exceeded')
        raw=CATALOG.read_bytes()
        if len(raw)>LIMITS['catalog_bytes']:raise ValueError('catalog byte limit exceeded')
        canonical=raw.replace(b'\r\n',b'\n')
        rows=[]
        for line in canonical.decode('utf-8-sig').splitlines():
            if not line.strip():continue
            row=json.loads(line,object_pairs_hook=strict_pairs)
            if not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k] for k in ('record_id','path','sha256')):
                raise ValueError('invalid catalog identity')
            rows.append(row)
            if len(rows)>LIMITS['catalog_candidates']:raise ValueError('catalog candidate limit exceeded')
        output=scan(rows,hashlib.sha256(canonical).hexdigest())
        text=''.join(json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n' for x in output)
        if args.write:
            tmp=OUTPUT.with_name(OUTPUT.name+'.tmp')
            with tmp.open('x',encoding='utf-8',newline='\n') as f:f.write(text)
            tmp.replace(OUTPUT)
            print('Wrote Java class-header inventory for',len(rows),'candidates.')
        elif args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:
                print('ERROR: Java class-header report missing or stale',file=sys.stderr);return 1
            print('Java class-header report matches catalog and local JARs.')
        else:print(text,end='')
        return 0
    except ERRORS+(TypeError,UnicodeError) as exc:
        print('ERROR:',str(exc),file=sys.stderr);return 1

if __name__=='__main__':raise SystemExit(main())
