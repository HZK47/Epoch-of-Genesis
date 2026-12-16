"""Locate preserved mod downloads using the original lists and local receipts.

Reads CSV, catalog and receipt metadata only. It never opens JAR contents,
selects a version, downloads a file, or claims compatibility.
"""
from __future__ import annotations
import argparse,csv,json,re
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[2]
LISTS={'manifest':'mod_manifest.csv','reserve':'mods_reserve.csv','excluded':'mods_excluded.csv'}
RID=re.compile(r'^(manifest|reserve|excluded):([0-9]{6})$')
JAR=re.compile(r'^(manifest|reserve|excluded)-([0-9]{6})--([0-9a-f]{64})[.]jar$')

def load_lists(root=ROOT):
 records={}
 for group,name in LISTS.items():
  with (root/'docs/spec/csv'/name).open(encoding='utf-8-sig',newline='') as f:
   reader=csv.DictReader(f)
   if not reader.fieldnames or len(reader.fieldnames)!=len(set(reader.fieldnames)) or 'Mod' not in reader.fieldnames:raise ValueError('invalid_mod_list')
   for index,row in enumerate(reader,1):
    if index>999999 or not row.get('Mod'):raise ValueError('invalid_mod_row')
    rid=f'{group}:{index:06d}';records[rid]={'record_id':rid,'name':row['Mod'],'list':group,'link':row.get('Link',''),'recorded_build':row.get('NeoForge 1.21.1 build','')}
 return records

def public_url(value):
 if not isinstance(value,str):return None
 try:
  parts=urlsplit(value)
  return value if parts.scheme=='https' and parts.hostname and not (parts.username or parts.password or parts.query or parts.fragment) else None
 except ValueError:return None

def inventory(root=ROOT):
 root=root.resolve();records=load_lists(root);candidates=defaultdict(list);unmatched=0
 folder=root/'.cache/mod-research/artifacts'
 for jar in sorted(folder.glob('*.jar')) if folder.is_dir() else ():
  match=JAR.fullmatch(jar.name)
  if not match or jar.is_symlink() or not jar.resolve().is_relative_to(folder.resolve()):unmatched+=1;continue
  rid=match.group(1)+':'+match.group(2);digest=match.group(3);subject=records.get(rid)
  if subject is None:unmatched+=1;continue
  receipt=jar.with_suffix('.json');data=None
  try:
   if receipt.is_symlink() or not receipt.resolve().is_relative_to(folder.resolve()) or receipt.stat().st_size>1024*1024:raise ValueError('unsafe_receipt')
   data=json.loads(receipt.read_text(encoding='utf-8-sig'))
  except (OSError,ValueError,UnicodeError):pass
  valid=(isinstance(data,dict) and data.get('record_id')==rid and data.get('name')==subject['name'] and data.get('sha256')==digest and (not isinstance(data.get('size_bytes'),int) or data['size_bytes']==jar.stat().st_size))
  candidate={'path':jar.relative_to(root).as_posix(),'size_bytes':jar.stat().st_size,'sha256_from_filename':digest,'receipt_matches':valid}
  if valid:candidate.update(version=data.get('version'),source_url=public_url(data.get('source_url')))
  candidates[rid].append(candidate)
 catalog=root/'docs/research/artifact-catalog.jsonl'
 if catalog.is_file():
  if catalog.stat().st_size>64*1024*1024:raise ValueError('catalog_too_large')
  known={x['path'] for values in candidates.values() for x in values}
  with catalog.open(encoding='utf-8-sig') as f:
   for number,line in enumerate(f,1):
    if number>10000:raise ValueError('catalog_too_large')
    if not line.strip():continue
    data=json.loads(line);rid=data.get('record_id');rel=data.get('path');digest=data.get('sha256')
    if rid not in records or not isinstance(rel,str) or not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest):continue
    path=root/rel
    if rel in known or path.is_symlink() or not path.resolve().is_relative_to(folder.resolve()) or not path.is_file() or path.suffix.lower()!='.jar':continue
    if not path.name.startswith(rid.replace(':','-')+'-') or (data.get('name') is not None and data['name']!=records[rid]['name']):continue
    if isinstance(data.get('size_bytes'),int) and data['size_bytes']!=path.stat().st_size:continue
    candidates[rid].append({'path':path.relative_to(root).as_posix(),'size_bytes':path.stat().st_size,'sha256_recorded':digest,'receipt_matches':False,'catalog_matches':True,'version':data.get('version'),'source_url':public_url(data.get('source_url'))});known.add(rel)
 return records,candidates,unmatched

def summary(records,candidates,unmatched,group):
 ids=[rid for rid,value in records.items() if value['list']==group]
 present=sum(bool(candidates.get(rid)) for rid in ids)
 receipt=sum(any(x.get('receipt_matches') for x in candidates.get(rid,())) for rid in ids)
 documented=sum(any(x.get('receipt_matches') or x.get('catalog_matches') for x in candidates.get(rid,())) for rid in ids)
 return {'list':group,'records':len(ids),'with_named_candidate':present,'with_matching_receipt':receipt,'with_receipt_or_catalog':documented,'without_named_candidate':len(ids)-present,'unmatched_artifact_filenames':unmatched,'scope':'File names, sizes and receipts only; hashes, version selection, compatibility and licenses are not verified.'}

def main():
 parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
 a=sub.add_parser('summary');a.add_argument('--list',choices=tuple(LISTS),default='manifest')
 a=sub.add_parser('search');a.add_argument('query');a.add_argument('--limit',type=int,default=10)
 a=sub.add_parser('detail');a.add_argument('record_id')
 args=parser.parse_args();records,candidates,unmatched=inventory()
 if args.command=='summary':out=summary(records,candidates,unmatched,args.list)
 elif args.command=='search':
  if not 1<=args.limit<=50:parser.error('limit must be 1..50')
  q=args.query.casefold();hits=[{'record_id':rid,'name':value['name'],'list':value['list'],'candidate_count':len(candidates.get(rid,()))} for rid,value in records.items() if q in rid.casefold() or q in value['name'].casefold()]
  out={'matches':hits[:args.limit],'total_matches':len(hits)}
 else:
  if not RID.fullmatch(args.record_id) or args.record_id not in records:parser.error('unknown record id')
  items=candidates.get(args.record_id,[]);out={'record':records[args.record_id],'candidates':items[:20],'candidate_count':len(items),'scope':'Receipts and filenames only; hashes and compatibility are not verified.'}
 print(json.dumps(out,ensure_ascii=True,sort_keys=True))
if __name__=='__main__':main()
