"""Read-only, rights-guarded static-evidence lookup; never executes or opens JARs."""
from __future__ import annotations
import argparse,csv,hashlib,io,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import nemotron_import as importer
import static_jar_batch as batch

OWNER_BASE=ROOT/'docs/spec/csv'
OWNER_FILES={'manifest':'mod_manifest.csv','reserve':'mods_reserve.csv','excluded':'mods_excluded.csv'}
MAX_OWNER=16*1024*1024

def owner_snapshot(rid):
 """Read only the requested owner list and bind the ordinal to exact name and link."""
 group,number=rid.split(':');path=batch.safe(OWNER_BASE/OWNER_FILES[group])
 with path.open('rb',buffering=0) as f:
  before=os.fstat(f.fileno());raw=f.read(MAX_OWNER+1);after=os.fstat(f.fileno())
  live=path.stat();stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns)
  if stamp(before)!=stamp(after) or stamp(after)!=stamp(live):raise ValueError('owner_list_changed')
 if len(raw)>MAX_OWNER:raise ValueError('owner_list_too_large')
 csv.field_size_limit(1024*1024)
 reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''))
 if not reader.fieldnames or len(reader.fieldnames)!=len(set(reader.fieldnames)) or 'Mod' not in reader.fieldnames or 'Link' not in reader.fieldnames:raise ValueError('owner_list_invalid')
 found=None
 for i,row in enumerate(reader,1):
  if None in row or any(value is None for value in row.values()):raise ValueError('owner_list_invalid')
  if i==int(number):found=row
 if not found or not found['Mod'] or not found['Link']:raise ValueError('owner_identity_missing')
 return (group,found['Mod'],found['Link'],hashlib.sha256(raw).hexdigest())

def validate_owner(rid,snapshot):
 rows=[r for r in batch.read_rows(batch.RESEARCH) if isinstance(r,dict) and r.get('record_id')==rid]
 if len(rows)!=1 or (rows[0].get('research_list'),rows[0].get('name'),rows[0].get('source_link'))!=snapshot[:3]:raise ValueError('owner_identity_changed')

def lookup(rid):
 if not isinstance(rid,str) or not batch.RID.fullmatch(rid):raise ValueError('invalid_record_id')
 result=[];seen=set();directory=batch.STATE/'results';prefix=rid.replace(':','-')+'--'
 with importer._guard_evidence_read(rid):
  owner=owner_snapshot(rid);validate_owner(rid,owner)
  files=sorted(directory.glob(prefix+'*.json')) if directory.is_dir() else []
  if len(files)>16:raise ValueError('too_many_results')
  for path in files:
   payload=batch.parse(batch.raw(batch.safe(path),4*1024*1024))
   if not isinstance(payload,dict) or set(payload)!={'item','attempts'}:raise ValueError('result_invalid')
   item=payload['item'];attempts=payload['attempts']
   if not batch.valid_item(item) or item['record_id']!=rid or path.name!=batch.item_key(item)+'.json' or not isinstance(attempts,list) or len(attempts)>batch.MAX_ATTEMPTS:raise ValueError('result_identity_invalid')
   if not attempts or not isinstance(attempts[-1],dict) or attempts[-1].get('status')!='audited_static_candidate':continue
   a=attempts[-1];report_sha=a.get('report_sha256');receipt_sha=a.get('receipt_sha256')
   if not isinstance(report_sha,str) or not batch.SHA.fullmatch(report_sha) or not isinstance(receipt_sha,str) or not batch.SHA.fullmatch(receipt_sha):raise ValueError('result_digest_invalid')
   report=batch.safe(batch.STATE/'reports'/(batch.item_key(item)+'--'+report_sha+'.json'))
   if a.get('report')!=report.relative_to(ROOT).as_posix():raise ValueError('report_path_invalid')
   if batch.evidence_binding(item)!=receipt_sha:raise ValueError('receipt_binding_changed')
   content=batch.raw(report,batch.MAX_REPORT)
   if batch.digest(content)!=report_sha:raise ValueError('report_hash_mismatch')
   data=batch.parse(content);artifact=data.get('artifact',{}) if isinstance(data,dict) else {}
   if (not isinstance(data,dict) or data.get('schema')!='eog-static-jar-audit/v1' or data.get('errors')!=[] or artifact.get('record_id_supplied')!=rid or artifact.get('sha256')!=item['sha256'] or artifact.get('source_url_supplied')!=item['source_url'] or artifact.get('size_bytes')!=item['size_bytes'] or artifact.get('path')!=item['path']):raise ValueError('report_identity_mismatch')
   projection=importer.literal_metadata(data)
   if projection!=a.get('projection'):raise ValueError('projection_mismatch')
   key=(rid,item['sha256'],report_sha,receipt_sha)
   if key in seen:continue
   seen.add(key);result.append({'record_id':rid,'name':item['name'],'artifact_sha256':item['sha256'],'artifact_source_url':item['source_url'],'artifact_size_bytes':item['size_bytes'],'report_sha256':report_sha,'receipt_sha256':receipt_sha,'report_project_path':a['report'],'static':projection,'scope':'Historical source-linked static candidate; JAR bytes not rechecked by lookup. Mod identity, release selection, nested archives, runtime and compatibility remain unverified.'})
  if owner_snapshot(rid)!=owner:raise ValueError('owner_list_changed')
 return result

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--record-id',required=True);args=parser.parse_args()
 try:
  result=lookup(args.record_id);output=json.dumps({'schema':'eog-static-evidence-lookup/v1','results':result},ensure_ascii=True,sort_keys=True)
  if len(output)>1024*1024:raise ValueError('output_too_large')
  print(output);return 0
 except (OSError,ValueError,RuntimeError,TypeError,KeyError):print(json.dumps({'schema':'eog-static-evidence-lookup/v1','state':'deferred','reason':'rights_or_evidence_unavailable'}));return 2
if __name__=='__main__':raise SystemExit(main())