"""Non-sensitive byte offsets from index bytes already produced by mod_index.generate."""
import hashlib,json,os,re,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
SIDECAR=ROOT/'.cache/agent/mod-index-offsets.json'
RID=re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$')
MAX_ROW=8*1024*1024

def entries_from_generated(payload):
 if not isinstance(payload,bytes):raise ValueError('invalid_generated_index')
 entries={};offset=0
 for line in payload.splitlines(keepends=True):
  if not line.endswith(b'\n') or len(line)>MAX_ROW:raise ValueError('invalid_generated_row')
  row=json.loads(line);rid=row.get('record_id') if isinstance(row,dict) else None
  if not isinstance(rid,str) or not RID.fullmatch(rid) or rid in entries:raise ValueError('invalid_generated_identity')
  entries[rid]={'offset':offset,'length':len(line),'sha256':hashlib.sha256(line).hexdigest()}
  offset+=len(line)
 return entries

def safe(path):
 path=Path(path);resolved=path.resolve(strict=False);root=ROOT.resolve(strict=True)
 if not resolved.is_relative_to(root):raise ValueError('path_outside_project')
 for part in (path,*path.parents):
  if part==ROOT:break
  try:st=part.lstat()
  except FileNotFoundError:continue
  if part.is_symlink() or getattr(st,'st_file_attributes',0)&0x400:raise ValueError('unsafe_path')
 return path

def publish_generated(payload,index_path,expected_stamp=None,input_stamps=None):
 """Call only after existing index build has succeeded under its research lock."""
 index_path=safe(index_path);sidecar=safe(SIDECAR);before=index_path.stat()
 if expected_stamp is not None and (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=expected_stamp:raise ValueError('index_changed')
 if before.st_size!=len(payload):return False
 entries=entries_from_generated(payload);after=index_path.stat()
 if (before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):raise ValueError('index_changed')
 data={'schema':'eog-mod-index-offsets/v1','index_sha256':hashlib.sha256(payload).hexdigest(),'index_size':len(payload),'index_mtime_ns':after.st_mtime_ns,'index_inode':after.st_ino,'entries':entries}
 if input_stamps is not None:data['input_stamps']=input_stamps
 sidecar.parent.mkdir(parents=True,exist_ok=True);safe(sidecar.parent);safe(sidecar)
 fd,name=tempfile.mkstemp(prefix='.mod-offsets-',suffix='.tmp',dir=sidecar.parent)
 try:
  with os.fdopen(fd,'w',encoding='ascii',newline='\n') as f:json.dump(data,f,ensure_ascii=True,sort_keys=True,separators=(',',':'));f.write('\n');f.flush();os.fsync(f.fileno())
  safe(sidecar);safe(Path(name));os.replace(name,sidecar)
 finally:
  if os.path.exists(name):os.unlink(name)
 return True