"""Bounded Java class-header screening inside one level of candidate JARs.

Only hash-verified outer artifacts and direct embedded JARs are read. Archives
and class code are never extracted, imported, loaded, or executed.
"""
from __future__ import annotations
import argparse, copy, hashlib, io, json, lzma, re, sys, zipfile, zlib
from collections import Counter
from pathlib import Path
import artifact_java_headers as outer_headers
import jar_audit
import artifact_rights
import nested_jar_audit as nested_limits

ROOT=Path(__file__).resolve().parents[2]
CATALOG=ROOT/'docs/research/artifact-catalog.jsonl'
OUTPUT=ROOT/'docs/research/artifact-nested-java-headers.jsonl'
LIMITS={'catalog_bytes':32*1024*1024,'candidates':10000,'archive_bytes_total':8*1024*1024*1024,
        'outer_entries_total':2100000,'nested_archives_total':10000,
        'nested_archives_per_parent':nested_limits.MAX_MEMBERS,
        'nested_bytes_per_file':nested_limits.MAX_NESTED,'nested_bytes_per_parent':nested_limits.MAX_PARENT_NESTED,
        'nested_bytes_total':1024*1024*1024,'inner_entries_per_archive':nested_limits.MAX_INNER_ENTRIES,
        'inner_expanded_bytes':nested_limits.MAX_INNER_EXPANDED,'classes_per_nested':20000,
        'class_headers_total':500000,'class_member_bytes':jar_audit.MAX_CLASS,'examples_per_nested':30}
ERRORS=(ValueError,OSError,zipfile.BadZipFile,EOFError,RuntimeError,NotImplementedError,
        zlib.error,lzma.LZMAError,KeyError,UnicodeError)


def pairs(items):
 result={}
 for k,v in items:
  if k in result:raise ValueError('duplicate catalog JSON key')
  result[k]=v
 return result


def invalid_number(value):raise ValueError('non-finite catalog number: '+value)



# Narrow exceptions are keyed by the complete parent SHA-256, nested path and nested SHA-256. The
# named non-class members are listed, never opened or decompressed. They do not
# relax the project-wide archive auditor or apply to a different archive hash.
PINNED_BULK={
 ('4bb8d07079f95e3e963f07b4d8e44460ad093843dcace2cbee812de747944ac0','META-INF/jars/vosk-0.3.45.jar','376495abb2dd528873d54b2fb6b2704c2c784fc25c6844928184d88287a510fe'):{
  'linux-x86-64/libvosk.so','darwin/libvosk.dylib','win32-x86-64/libvosk.dll','win32-x86-64/libstdc++-6.dll'},
 ('d7e8c6fc7b16fd5f7df7058ebe80713d0eb622ba493fd83dad8952dec14f60bb','META-INF/jars/langchain4j-embeddings-all-minilm-l6-v2-q-1.0.0-beta5.jar','ff13d508b928e8911dd566a0af456001bc5ae5c3c6ebc5b1abd1733eb7ecd13a'):{'all-minilm-l6-v2-q.onnx'},
 ('d7e8c6fc7b16fd5f7df7058ebe80713d0eb622ba493fd83dad8952dec14f60bb','META-INF/jars/onnxruntime-1.20.0.jar','2b0c05126d71eeab4bcb82c9fd46c53570260f3431564cfc3469679de25fa112'):{'ai/onnxruntime/native/win-x64/onnxruntime.dll'},
 ('d7e8c6fc7b16fd5f7df7058ebe80713d0eb622ba493fd83dad8952dec14f60bb','META-INF/jars/tokenizers-0.31.1.jar','0f658f520ac160de9d5aa88b5deb4c39756df912876982998f89e9c1f4d518eb'):{'native/lib/win-x86_64/cpu/tokenizers.dll'},
}
PINNED_DUPLICATE_DIRS={('42f582333ffe61366e68a9320d3c205153f2fdc5b53ad715b01543f85828e6b0','META-INF/jarjar/app.jar','5cbea8d7739e699ca130fcaed7457ca34955f43fb2c8db52bcab60af50efdce1'):{'META-INF/versions/','META-INF/versions/9/'}}


def validate_inner(infos,parent_sha,nested_path,digest):
 """Apply the normal guard, with exact-hash skip-only exceptions if known."""
 key=(parent_sha,nested_path,digest);bulk=PINNED_BULK.get(key,set());duplicates=PINNED_DUPLICATE_DIRS.get(key,set())
 if not bulk and not duplicates:return jar_audit.validate_entries(infos),[],[]
 if len(infos)>jar_audit.MAX_ENTRIES:raise ValueError('Archive has too many entries')
 normalized=[];actual_expanded=0;skipped=[];dups=Counter()
 for info in infos:
  actual_expanded+=info.file_size
  if actual_expanded>jar_audit.MAX_TOTAL_UNPACKED:raise ValueError('Archive exceeds total expanded-size limit')
  if info.filename in bulk:
   if info.is_dir() or info.filename.endswith('.class') or info.file_size<=jar_audit.MAX_METADATA:raise ValueError('Pinned bulk path has unexpected type or size')
   if info.file_size>1024*1024 and info.file_size>max(1,info.compress_size)*jar_audit.MAX_RATIO:raise ValueError('Archive entry exceeds expansion-ratio limit')
   sanitized=copy.copy(info);sanitized.file_size=jar_audit.MAX_METADATA;normalized.append(sanitized)
   skipped.append({'path':info.filename,'size_bytes':info.file_size})
  elif info.filename in duplicates:
   if not info.is_dir():raise ValueError('Pinned duplicate directory is not a directory')
   dups[info.filename]+=1
   if dups[info.filename]==1:normalized.append(info)
   else:jar_audit.validate_entries([info])
  else:normalized.append(info)
 if {x['path'] for x in skipped}!=bulk or any(dups[name]!=2 for name in duplicates):raise ValueError('Pinned exception paths differ from expected entries')
 jar_audit.validate_entries(normalized)
 return actual_expanded,skipped,sorted(name for name in duplicates)


def scan(rows,digest):
 policy=artifact_rights.load_policy_with_backlog(rows)
 if len(rows)>LIMITS['candidates']:raise ValueError('candidate count limit exceeded')
 budget=Counter();totals=Counter();records=[];identities=set()
 for row in sorted(rows,key=lambda x:(x['record_id'],x['sha256'],x['path'])):
  identity=(row['record_id'],row['sha256'])
  if identity in identities:raise ValueError('duplicate candidate identity')
  identities.add(identity)
  ref={k:row.get(k) for k in ('record_id','name','sha256','source_url')}
  parent={'type':'candidate','artifact':ref,'nested':[],'archive_error':None,
          'scan_incomplete':False,'uninspected_due_to_parent_error':False}
  parent_bytes=0
  try:
   artifact_rights.assert_allowed(row,policy)
   path=jar_audit.local_path(row['path']);jar_audit.validate_url(row.get('source_url'));before=path.stat()
   if budget['archive_bytes']+before.st_size>LIMITS['archive_bytes_total']:raise ValueError('aggregate outer archive byte limit exceeded')
   budget['archive_bytes']+=before.st_size
   with path.open('rb') as handle:
    if hashlib.file_digest(handle,'sha256').hexdigest()!=row['sha256']:raise ValueError('cached JAR digest differs from catalog')
    handle.seek(0)
    with zipfile.ZipFile(handle) as archive:
     infos=archive.infolist();jar_audit.validate_entries(infos)
     if budget['outer_entries']+len(infos)>LIMITS['outer_entries_total']:raise ValueError('aggregate outer entry limit exceeded')
     budget['outer_entries']+=len(infos)
     members=sorted((i for i in infos if not i.is_dir() and i.filename.lower().endswith('.jar')),key=lambda i:i.filename)
     for number,member in enumerate(members):
      item={'path':member.filename,'size_bytes':member.file_size,'sha256':None,'class_entries':0,
            'headers_attempted':0,'headers_inspected':0,'classes_skipped':0,'versions':{},
            'issue_counts':{},'issue_examples':[],'examples_truncated':False,
            'nested_jars_uninspected':0,'uninspected_bulk_members':[],'duplicate_directories_ignored':[],
            'scan_incomplete':False,'skipped_due_to_limits':False,'error':None}
      parent['nested'].append(item)
      if (number>=LIMITS['nested_archives_per_parent'] or budget['nested_archives']>=LIMITS['nested_archives_total'] or
          member.file_size>LIMITS['nested_bytes_per_file'] or parent_bytes+member.file_size>LIMITS['nested_bytes_per_parent'] or
          budget['nested_bytes']+member.file_size>LIMITS['nested_bytes_total']):
       item['error']='nested archive count or byte limit exceeded';item['scan_incomplete']=True;item['skipped_due_to_limits']=True;parent['scan_incomplete']=True;continue
      parent_bytes+=member.file_size;budget['nested_bytes']+=member.file_size;budget['nested_archives']+=1
      versions=Counter();issues=Counter()
      try:
       raw=jar_audit.read_limited(archive,member,LIMITS['nested_bytes_per_file']);item['sha256']=hashlib.sha256(raw).hexdigest()
       artifact_rights.assert_allowed({'record_id':row['record_id'],'sha256':item['sha256']},policy)
       with zipfile.ZipFile(io.BytesIO(raw)) as inner:
        inner_infos=inner.infolist();expanded,bulk,duplicates=validate_inner(inner_infos,row['sha256'],member.filename,item['sha256'])
        item['uninspected_bulk_members']=bulk;item['duplicate_directories_ignored']=duplicates
        if bulk:item['scan_incomplete']=True
        if len(inner_infos)>LIMITS['inner_entries_per_archive'] or expanded>LIMITS['inner_expanded_bytes']:raise ValueError('nested archive expanded-size or entry limit exceeded')
        item['nested_jars_uninspected']=sum(not i.is_dir() and i.filename.lower().endswith('.jar') for i in inner_infos)
        if item['nested_jars_uninspected']:item['scan_incomplete']=True
        for entry in sorted(inner_infos,key=lambda i:i.filename):
         if entry.is_dir() or not entry.filename.endswith('.class'):continue
         item['class_entries']+=1
         if (item['headers_attempted']>=LIMITS['classes_per_nested'] or budget['headers_attempted']>=LIMITS['class_headers_total'] or entry.file_size>LIMITS['class_member_bytes']):
          item['classes_skipped']+=1;item['scan_incomplete']=True;continue
         item['headers_attempted']+=1;budget['headers_attempted']+=1
         try:
          with inner.open(entry) as stream:data=stream.read(8)
          major,minor,flags=outer_headers.header_findings(data);item['headers_inspected']+=1
          if major is not None:versions[f'{major}.{minor}']+=1
          if 'invalid_magic' in flags or 'truncated_header' in flags:item['scan_incomplete']=True
          if flags:
           issues.update(flags);match=outer_headers.VERSIONED.fullmatch(entry.filename)
           ex={'path':entry.filename,'major':major,'minor':minor,'issues':flags,
               'path_scope':'versioned_directory' if match and len(match.group(1))<=4 and int(match.group(1))>=9 else 'ordinary_or_unknown'}
           if len(item['issue_examples'])<LIMITS['examples_per_nested']:item['issue_examples'].append(ex)
           else:item['examples_truncated']=True;item['scan_incomplete']=True
         except ERRORS as exc:
          issues['header_read_error']+=1;item['scan_incomplete']=True
          if len(item['issue_examples'])<LIMITS['examples_per_nested']:item['issue_examples'].append({'path':entry.filename,'issues':['header_read_error'],'error':str(exc)})
          else:item['examples_truncated']=True
       item['versions']=dict(sorted(versions.items()));item['issue_counts']=dict(sorted(issues.items()))
      except ERRORS as exc:
       item['error']=str(exc);item['scan_incomplete']=True
       item.update(class_entries=0,headers_attempted=0,headers_inspected=0,classes_skipped=0,versions={},issue_counts={},issue_examples=[],examples_truncated=False,nested_jars_uninspected=0)
      if item['scan_incomplete']:parent['scan_incomplete']=True
   after=path.stat()
   if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('outer JAR changed during inspection')
  except ERRORS as exc:
   parent.update(archive_error=str(exc),scan_incomplete=True,uninspected_due_to_parent_error=True,nested=[])
  totals['candidates']+=1;totals['candidate_errors']+=int(parent['archive_error'] is not None)
  totals['incomplete_candidates']+=int(parent['scan_incomplete'])
  totals['embedded_seen']+=len(parent['nested'])
  for item in parent['nested']:
   totals['embedded_skipped']+=int(item['skipped_due_to_limits'])
   totals['embedded_errors']+=int(item['error'] is not None)
   for k in ('class_entries','headers_attempted','headers_inspected','classes_skipped','nested_jars_uninspected'):totals[k]+=item[k]
   for flag,count in item['issue_counts'].items():totals['issue:'+flag]+=count
  records.append(parent)
 summary={'type':'coverage','schema':'eog-nested-java-class-headers/v1','catalog_sha256_lf_canonical':digest,
          'java_runtime_baseline':'21','max_standard_class_major':outer_headers.JAVA_MAJOR,
          'totals':dict(sorted(totals.items())),'budget_used':dict(sorted(budget.items())),
          'limits':LIMITS,'scan_incomplete':bool(totals['incomplete_candidates']),
          'spec_sources':['https://docs.oracle.com/javase/specs/jvms/se21/html/jvms-4.html','https://docs.oracle.com/en/java/javase/21/docs/specs/jar/jar.html'],
          'limitations':['Direct embedded JARs only; deeper archives, native binaries and skipped or malformed entries remain uninspected.',
             'Four exact-parent-and-nested-hash archives list specified oversized non-class entries without reading them; one exact-parent-and-nested-hash archive allows only two known duplicate directory entries. The general archive guard is unchanged.',
             'Only the first eight class bytes are read; bodies, APIs, reachability and runtime are not established.',
             'Candidates include unselected, excluded and alternative artifacts; actual embedded selection and classloading are unresolved.',
             'Versioned directories are identified by path only; multi-release activation and loader handling are unverified.',
             'Newer or preview class versions are conditional investigation leads, not proof of startup failure.']}
 summary['rights_hold_skipped']=artifact_rights.held_refs(rows,policy)
 return [summary]+records


def main(argv=None):
 parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group();group.add_argument('--write',action='store_true');group.add_argument('--check',action='store_true');args=parser.parse_args(argv)
 try:
  if CATALOG.stat().st_size>LIMITS['catalog_bytes']:raise ValueError('catalog byte limit exceeded')
  raw=CATALOG.read_bytes()
  if len(raw)>LIMITS['catalog_bytes']:raise ValueError('catalog byte limit exceeded')
  canonical=raw.replace(b'\r\n',b'\n');rows=[]
  for line in canonical.decode('utf-8-sig').splitlines():
   if not line.strip():continue
   row=json.loads(line,object_pairs_hook=pairs,parse_constant=invalid_number)
   if not isinstance(row,dict) or not all(isinstance(row.get(k),str) and row[k] for k in ('record_id','path','sha256')):raise ValueError('invalid catalog identity')
   rows.append(row)
   if len(rows)>LIMITS['candidates']:raise ValueError('candidate count limit exceeded')
  report=scan(rows,hashlib.sha256(canonical).hexdigest())
  text=''.join(json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n' for x in report)
  if args.write:
   temp=OUTPUT.with_name(OUTPUT.name+'.tmp')
   with temp.open('x',encoding='utf-8',newline='\n') as h:h.write(text)
   temp.replace(OUTPUT);print('Wrote nested Java header inventory for',len(rows),'candidates.')
  elif args.check:
   if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:
    print('ERROR: nested Java header inventory missing or stale',file=sys.stderr);return 1
   print('Nested Java header inventory matches catalog and local JARs.')
  else:print(text,end='')
  return 0
 except ERRORS+(TypeError,) as exc:
  print('ERROR: '+str(exc),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
