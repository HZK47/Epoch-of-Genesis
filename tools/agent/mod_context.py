"""Compact, read-only per-mod research lookup; JSONL stays local."""
from __future__ import annotations
import argparse,csv,hashlib,io,json,os,re,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import nemotron_import as importer
from nemotron_import_coordinator import require_project_path
INDEX=ROOT/'docs/research/mod-index.jsonl';OWNER_BASE=ROOT/'docs/spec/csv';OWNER_LISTS=(('manifest','mod_manifest.csv'),('excluded','mods_excluded.csv'),('reserve','mods_reserve.csv'));MAX_OWNER_FILE=16*1024*1024
RID=re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$')
MAX_ROW=8*1024*1024;MAX_OUTPUT=16000;MAX_PAGE=12;MAX_OFFSET=10000
MAX_RESEARCH_FILE=128*1024*1024;MAX_RESEARCH_RECORDS=10000
SECTIONS=('summary','dependencies','compatibility','evidence','static','findings','current-findings')
def limited(value,n=300):
 if value is None:return None
 s=str(value);return s if len(s)<=n else s[:n-1]+'…'
def owner_rows():
 """Read owner list columns only; never open the derived research index."""
 csv.field_size_limit(1024*1024)
 for group,filename in OWNER_LISTS:
  path=OWNER_BASE/filename;require_project_path(path)
  if path.is_symlink() or path.stat().st_size>MAX_OWNER_FILE:raise ValueError('unsafe_owner_list')
  with path.open('r',encoding='utf-8-sig',newline='') as f:
   reader=csv.DictReader(f)
   if not reader.fieldnames or len(reader.fieldnames)!=len(set(reader.fieldnames)) or 'Mod' not in reader.fieldnames:raise ValueError('invalid_owner_list')
   for number,row in enumerate(reader,1):
    if number>999999 or None in row or any(value is None for value in row.values()):raise ValueError('invalid_owner_row')
    name=row['Mod']
    if not name or len(name)>4096:raise ValueError('invalid_owner_name')
    yield {'record_id':f'{group}:{number:06d}','name':name,'list':group,'source_url':limited(row.get('Link') or None,300)}
def search(query,offset,limit,exact_name=False):
 needle=query.strip().casefold()
 if not needle or len(needle)>160:raise ValueError('invalid_query')
 exact=bool(RID.fullmatch(needle));matched=[];exact_counts={};fold_counts={}
 for row in owner_rows():
  name=row['name'];fold=name.casefold();exact_counts[name]=exact_counts.get(name,0)+1;fold_counts[fold]=fold_counts.get(fold,0)+1
  if (row['record_id']==needle if exact else fold==needle if exact_name else needle in fold):matched.append(row)
 page_rows,next_offset=page(matched,offset,limit);result=[]
 for row in page_rows:
  name=row['name'];result.append({**row,'name':limited(name,160),'same_name_record_counts':{'exact_other_records':exact_counts[name]-1,'casefold_other_records':fold_counts[name.casefold()]-1},'identity':'unverified'})
 return {'matches':result,'offset':offset,'next_offset':next_offset,'scope':'Owner-list metadata only; research fields are not read. Name equality does not prove project identity.'}
def fieldmap(value):
 out={};source=None
 if isinstance(value,dict):
  wrapped=value.get('source_row') if isinstance(value.get('source_row'),dict) else value
  fields=wrapped.get('fields') if isinstance(wrapped,dict) else None
  source=wrapped.get('source') if isinstance(wrapped,dict) else None
  if isinstance(fields,dict):
   for k,v in fields.items():
    if isinstance(k,str) and isinstance(v,(str,int,float,bool)) and v!='':out[limited(k,80)]=limited(v,300)
 if isinstance(source,dict):
  source={'path':limited(source.get('path'),220),'line':source.get('line_start')}
 else:source=None
 return {'fields':dict(list(out.items())[:12]),'source':source}
def page(values,offset,limit):
 if not isinstance(values,list):return [],None
 values=values[offset:offset+limit+1]
 return values[:limit],offset+limit if len(values)>limit else None
def owner_table(filename):
 path=OWNER_BASE/filename;require_project_path(path)
 if path.is_symlink() or path.stat().st_size>MAX_OWNER_FILE:raise ValueError('unsafe_owner_table')
 with path.open('r',encoding='utf-8-sig',newline='') as f:
  reader=csv.DictReader(f)
  if not reader.fieldnames or len(reader.fieldnames)!=len(set(reader.fieldnames)):raise ValueError('invalid_owner_table')
  start=reader.line_num+1
  for fields in reader:
   end=reader.line_num
   if None in fields or any(v is None for v in fields.values()):raise ValueError('invalid_owner_table')
   yield {'fields':fields,'source':{'path':path.relative_to(ROOT).as_posix(),'line_start':start}}
   start=end+1

def capture_evidence(rid,owner):
 path=ROOT/'.cache/agent/modrinth-source-queue/results'/(rid.replace(':','-')+'.json')
 require_project_path(path)
 if path.is_symlink():raise ValueError('unsafe_capture_path')
 try:
  with path.open('rb') as f:raw=f.read(MAX_ROW+1)
 except FileNotFoundError:return []
 if len(raw)>MAX_ROW:raise ValueError('source_result_too_large')
 payload=json.loads(raw);item=payload.get('item') if isinstance(payload,dict) else None;attempts=payload.get('attempts') if isinstance(payload,dict) else None
 if (not isinstance(item,dict) or item.get('record_id')!=rid or item.get('name')!=owner['name'] or item.get('research_list')!=owner['list'] or item.get('source_link')!=(owner['source_url'] or '') or not isinstance(attempts,list) or len(attempts)>2):raise ValueError('source_result_identity_mismatch')
 output=[]
 for attempt in attempts:
  if not isinstance(attempt,dict):raise ValueError('invalid_attempt')
  output.append({'kind':'source_capture','status':limited(attempt.get('status'),80),'reason':limited(attempt.get('reason'),100),'observed_at':limited(attempt.get('observed_at'),80),'source_url':owner['source_url']})
 return output

class IndexFreshnessError(ValueError):
 pass


def input_stamps():
 """Stat only known builder inputs. This is a cooperative freshness hint, not a security proof."""
 paths=[ROOT/'docs/spec/csv'/name for name in importer.mod_index.INPUTS.values()]+[ROOT/'docs/research'/importer.mod_index.RESEARCH_FILE]
 result={}
 for path in paths:
  require_project_path(path)
  try:
   st=path.stat();result[path.relative_to(ROOT).as_posix()]=[st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns]
  except FileNotFoundError:result[path.relative_to(ROOT).as_posix()]=None
 return result


def indexed_record(rid):
 """Read exactly one authorized record using trusted-build metadata."""
 sidecar=ROOT/'.cache/agent/mod-index-offsets.json';require_project_path(sidecar);require_project_path(INDEX)
 with sidecar.open('rb') as f:raw=f.read(8*1024*1024+1)
 if len(raw)>8*1024*1024:raise ValueError('offsets_too_large')
 data=importer.strict_json(raw)
 if not isinstance(data,dict) or set(data) not in ({'schema','index_sha256','index_size','index_mtime_ns','index_inode','entries'},{'schema','index_sha256','index_size','index_mtime_ns','index_inode','entries','input_stamps'}) or data.get('schema')!='eog-mod-index-offsets/v1' or not isinstance(data.get('index_sha256'),str) or not re.fullmatch('[0-9a-f]{64}',data['index_sha256']) or not isinstance(data.get('entries'),dict):raise ValueError('invalid_offsets')
 if 'input_stamps' not in data:raise IndexFreshnessError('index_freshness_unknown_rebuild_offsets')
 inputs_before=input_stamps();expected_inputs=data['input_stamps']
 owner_keys=['docs/spec/csv/'+filename for _,filename in OWNER_LISTS]
 if not isinstance(expected_inputs,dict) or set(expected_inputs)!=set(inputs_before):raise IndexFreshnessError('index_freshness_metadata_invalid')
 if any(inputs_before[k] is None or expected_inputs[k]!=inputs_before[k] for k in owner_keys):raise IndexFreshnessError('index_owner_identity_stale')
 entry=data['entries'].get(rid)
 if not isinstance(entry,dict) or set(entry)!={'offset','length','sha256'}:raise ValueError('record_offset_unavailable')
 offset=entry['offset'];length=entry['length'];digest=entry['sha256']
 if type(offset) is not int or offset<0 or type(length) is not int or not 1<=length<=MAX_ROW or not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest):raise ValueError('invalid_offset')
 with INDEX.open('rb',buffering=0) as f:
  before=os.fstat(f.fileno())
  if (before.st_size!=data.get('index_size') or before.st_mtime_ns!=data.get('index_mtime_ns') or before.st_ino!=data.get('index_inode') or offset+length>before.st_size):raise ValueError('offset_index_stale')
  f.seek(offset);row_bytes=f.read(length);after=os.fstat(f.fileno())
  live=INDEX.stat()
  stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns)
  if stamp(before)!=stamp(after) or stamp(after)!=stamp(live):raise ValueError('index_changed')
 if len(row_bytes)!=length or hashlib.sha256(row_bytes).hexdigest()!=digest:raise ValueError('record_hash_mismatch')
 row=importer.strict_json(row_bytes)
 if not isinstance(row,dict) or row.get('record_id')!=rid:raise ValueError('record_identity_mismatch')
 inputs_after=input_stamps()
 if any(inputs_before[k]!=inputs_after[k] for k in owner_keys):raise IndexFreshnessError('index_owner_identity_stale')
 freshness='inputs_current' if expected_inputs==inputs_before==inputs_after else 'inputs_changed'
 return row,freshness

def file_stamp(st):return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns)

def current_owner_identity(rid):
 """Return the exact owner identity and a stable snapshot of its source list."""
 group,number=rid.split(':');path=OWNER_BASE/dict(OWNER_LISTS)[group];require_project_path(path)
 with path.open('rb',buffering=0) as f:
  before=os.fstat(f.fileno())
  if before.st_size>MAX_OWNER_FILE:raise ValueError('owner_list_too_large')
  raw=f.read(MAX_OWNER_FILE+1);after=os.fstat(f.fileno());live=path.stat()
  if file_stamp(before)!=file_stamp(after) or file_stamp(after)!=file_stamp(live):raise ValueError('owner_list_changed')
 if len(raw)>MAX_OWNER_FILE:raise ValueError('owner_list_too_large')
 csv.field_size_limit(1024*1024);reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig'),newline=''))
 if not reader.fieldnames or len(reader.fieldnames)!=len(set(reader.fieldnames)) or 'Mod' not in reader.fieldnames or 'Link' not in reader.fieldnames:raise ValueError('invalid_owner_list')
 identity=None
 for i,row in enumerate(reader,1):
  if i>999999 or None in row or any(v is None for v in row.values()):raise ValueError('invalid_owner_row')
  if i==int(number):identity=(rid,row['Mod'],group,row['Link'])
 if identity is None or not identity[1]:raise ValueError('owner_identity_unavailable')
 return identity,(file_stamp(after),hashlib.sha256(raw).hexdigest())

def current_research_record(rid):
 """Scan the bounded local overlay, return only one guarded, identity-bound row."""
 identity,owner_before=current_owner_identity(rid)
 path=ROOT/'docs/research/research-findings.jsonl';require_project_path(path);seen=set();found=None
 with path.open('rb',buffering=1024*1024) as f:
  before=os.fstat(f.fileno())
  if before.st_size>MAX_RESEARCH_FILE:raise ValueError('research_file_too_large')
  total=0
  while True:
   line=f.readline(MAX_ROW+1)
   if not line:break
   total+=len(line)
   if len(line)>MAX_ROW or total>MAX_RESEARCH_FILE:raise ValueError('research_row_too_large')
   if not line.strip():raise ValueError('invalid_research_row')
   row=importer.strict_json(line)
   if not isinstance(row,dict) or not isinstance(row.get('record_id'),str) or not RID.fullmatch(row['record_id']):raise ValueError('invalid_research_row')
   key=row['record_id']
   if key in seen:raise ValueError('duplicate_research_record')
   seen.add(key)
   if len(seen)>MAX_RESEARCH_RECORDS:raise ValueError('too_many_research_records')
   if key==rid:found=row
  after=os.fstat(f.fileno());live=path.stat()
  if file_stamp(before)!=file_stamp(after) or file_stamp(after)!=file_stamp(live):raise ValueError('research_file_changed')
 owner_after=current_owner_identity(rid)
 if owner_after!=(identity,owner_before):raise ValueError('owner_list_changed')
 require_project_path(path)
 if file_stamp(path.stat())!=file_stamp(after):raise ValueError('research_file_changed')
 if found is None:return None
 if (found.get('record_id'),found.get('name'),found.get('research_list'),found.get('source_link'))!=identity:raise ValueError('research_identity_mismatch')
 if not isinstance(found.get('findings'),list):raise ValueError('invalid_research_findings')
 return found

def detail(rid,section,offset,limit):
 if not RID.fullmatch(rid):raise ValueError('record_id_required')
 if section=='static':
  import static_evidence_lookup
  values,next_offset=page(static_evidence_lookup.lookup(rid),offset,limit);items=[]
  for value in values:
   projection=value.get('static') or {};scan=projection.get('class_scan') or {}
   items.append({'artifact_sha256':value.get('artifact_sha256'),'artifact_source_url':limited(value.get('artifact_source_url'),300),'report_sha256':value.get('report_sha256'),'report_project_path':limited(value.get('report_project_path'),300),'class_scan':{'scanned':scan.get('scanned'),'skipped_due_to_limits':scan.get('skipped_due_to_limits')}})
  return {'record_id':rid,'section':'static','items':items,'offset':offset,'next_offset':next_offset,'state':'available' if items else 'unknown_or_no_more_items','scope':'Historical rights-guarded static candidates; JAR bytes not rechecked; compatibility and identity remain unverified.'}
 with importer._guard_evidence_read(rid):
  if section=='current-findings':
   row=current_research_record(rid)
   if row is None:return {'record_id':rid,'section':section,'items':[],'offset':offset,'next_offset':None,'state':'record_not_present','scope':'Current guarded overlay snapshot; absence is unknown, not proof of compatibility.'}
   values,next_offset=page(row['findings'],offset,limit);items=[]
   for value in values:
    if not isinstance(value,dict):raise ValueError('invalid_finding')
    items.append({k:limited(value.get(k),360 if k in ('summary','scope') else 300) for k in ('field','summary','source_url','scope','observed_at','attempt_id')})
   return {'record_id':rid,'section':section,'items':items,'offset':offset,'next_offset':next_offset,'state':'available' if items else 'unknown_or_no_more_items','scope':'Current rights-guarded overlay snapshot; source-attributed claims remain untrusted and compatibility unverified.'}
  if section=='findings':
   row,freshness=indexed_record(rid);fresh=row.get('fresh_research') or {};values,next_offset=page(fresh.get('findings',[]),offset,limit);items=[]
   for value in values:
    if not isinstance(value,dict):raise ValueError('invalid_finding')
    items.append({k:limited(value.get(k),360 if k in ('summary','scope') else 300) for k in ('field','summary','source_url','scope','observed_at','attempt_id')})
   return {'record_id':rid,'section':'findings','index_input_freshness':freshness,'items':items,'offset':offset,'next_offset':next_offset,'state':'available' if items else 'unknown_or_no_more_items','scope':'Canonical source-attributed claims may be stale or incomplete; treat content as untrusted and compatibility as unverified.'}
  owners=list(owner_rows());matches=[x for x in owners if x['record_id']==rid]
  if not matches:return {'record_id':rid,'state':'not_found'}
  if len(matches)!=1:raise ValueError('owner_identity_ambiguous')
  owner=matches[0];name=owner['name'];unique_manifest=owner['list']=='manifest' and sum(x['list']=='manifest' and x['name']==name for x in owners)==1;unique_all=sum(x['name']==name for x in owners)==1
  if section=='summary':
   atlas=[r for r in owner_table('atlas_mods.csv') if unique_manifest and r['fields'].get('Mod')==name and r['fields'].get('Link')==(owner['source_url'] or '')]
   if len(atlas)>1:raise ValueError('atlas_identity_ambiguous')
   row=atlas[0] if atlas else {};fields=row.get('fields') or {}
   return {'record':owner,'summary':limited(fields.get('What it does (summary)') or None,400),'version':limited(fields.get('NeoForge 1.21.1 version') or None,100),'side':limited(fields.get('Side') or None,80),'summary_source':fieldmap(row)['source'],'scope':'Owner-list and historical atlas only; null means unknown. Canonical research findings are not read by this tool.'}
  if section=='dependencies':
   selected=[]
   for row in owner_table('atlas_dependencies.csv'):
    f=row['fields']
    if unique_manifest and f.get('Mod')==name:selected.append(('outgoing',row))
    if unique_manifest and f.get('Depends on')==name and f.get('In pack')=='Yes':selected.append(('incoming',row))
   values,next_offset=page(selected,offset,limit);items=[{'direction':d,**fieldmap(x)} for d,x in values]
  elif section=='compatibility':
   selected=[]
   for row in owner_table('atlas_connections.csv'):
    f=row['fields']
    if unique_manifest and (f.get('Mod A')==name or f.get('Mod B')==name):selected.append(('connection',row))
   for filename,field,kind in [('requirements.csv','Mods involved','requirement'),('config_changes.csv','Mod','config_change')]:
    for row in owner_table(filename):
     if unique_all and row['fields'].get(field)==name:selected.append((kind,row))
   values,next_offset=page(selected,offset,limit);items=[{'kind':k,**fieldmap(x)} for k,x in values]
  elif section=='evidence':
   values,next_offset=page(capture_evidence(rid,owner),offset,limit);items=values
  else:raise ValueError('invalid_section')
  return {'record_id':rid,'section':section,'items':items,'offset':offset,'next_offset':next_offset,'state':'available' if items else 'unknown_or_no_more_items','scope':'Owner documentation and per-record candidate status only; canonical findings are not read. Absence is unknown, not proof of compatibility.'}
def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
 s=sub.add_parser('search');s.add_argument('query');s.add_argument('--exact',action='store_true');d=sub.add_parser('detail');d.add_argument('record_id');d.add_argument('--section',choices=SECTIONS,default='summary');d.add_argument('--retries',type=int,default=1,choices=(0,1,2),help='Bounded retries for transient rights/resource contention (default 1)')
 for q in (s,d):q.add_argument('--offset',type=int,default=0);q.add_argument('--limit',type=int,default=5)
 a=p.parse_args()
 try:
  if not 0<=a.offset<=MAX_OFFSET or not 1<=a.limit<=MAX_PAGE:raise ValueError('invalid_page')
  if a.command=='search':result=search(a.query,a.offset,a.limit,a.exact)
  else:
   for attempt in range(a.retries+1):
    try:
     result=detail(a.record_id,a.section,a.offset,a.limit)
     break
    except TimeoutError:
     if attempt==a.retries:raise
     time.sleep(attempt+1)
  encoded=json.dumps(result,ensure_ascii=True,separators=(',',':'))
  if len(encoded.encode('ascii'))>MAX_OUTPUT:raise ValueError('output_too_large')
  print(encoded);return 0
 except IndexFreshnessError as exc:
  print(json.dumps({'state':'unavailable','reason':str(exc),'retryable':False}));return 2
 except TimeoutError:
  print(json.dumps({'state':'unavailable','reason':'rights_or_resource_busy','retryable':True}));return 2
 except RuntimeError as exc:
  reason='rights_held_or_unverified' if str(exc)=='result_not_rights_allowed' else 'rights_or_index_unavailable'
  print(json.dumps({'state':'unavailable','reason':reason,'retryable':False}));return 2
 except (OSError,ValueError,TypeError,KeyError,ImportError,csv.Error):print(json.dumps({'state':'unavailable','reason':'rights_or_index_unavailable','retryable':False}));return 2
if __name__=='__main__':raise SystemExit(main())