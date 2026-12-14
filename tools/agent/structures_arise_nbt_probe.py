"""Read five exact Structures Arise templates and pool links without running code."""
import argparse, gzip, hashlib, io, json, pathlib, struct, sys, zipfile
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import jar_audit
SHA='a98c1853a4a3ab2b845f19617b8ed6aed682aa77e818c13bae4ab95ebff8bd6e'
SOURCE='https://api.modrinth.com/maven/maven/modrinth/9enMEvoc/bSLlGvYn/9enMEvoc-bSLlGvYn.jar'
JAR=ROOT/'.cache/mod-research/artifacts'/('manifest-001112--'+SHA+'.jar')
OUTPUT=ROOT/'docs/research/structures-arise-nbt-evidence.json'
NAMES=['create_arise_fluittank.nbt','fluittankgp.nbt','smart_fluitank.nbt','crimsite_tower.nbt','create_dungeon_base_update1.nbt']
POOLS=['createfluidtank','create_dungeon_base','crimsite_tower']
MAX_EXPANDED=8*1024*1024
MAX_NODES=1000000
MAX_DEPTH=40
MAX_LIST=250000
MAX_ZIP_MEMBER=4*1024*1024

class Reader:
 def __init__(self,data):self.b=data;self.i=0;self.nodes=0
 def take(self,n):
  if n<0 or self.i+n>len(self.b):raise ValueError('NBT truncated')
  v=self.b[self.i:self.i+n];self.i+=n;return v
 def num(self,fmt):return struct.unpack('>'+fmt,self.take(struct.calcsize(fmt)))[0]
 def string(self):return self.take(self.num('H')).decode('utf-8')
 def payload(self,t,depth=0):
  self.nodes+=1
  if self.nodes>MAX_NODES or depth>MAX_DEPTH:raise ValueError('NBT parse budget exceeded')
  if t in (1,2,3,4,5,6):return self.num({1:'b',2:'h',3:'i',4:'q',5:'f',6:'d'}[t])
  if t==7:
   n=self.num('i')
   if n<0 or n>MAX_EXPANDED:raise ValueError('byte-array limit')
   return self.take(n)
  if t==8:return self.string()
  if t==9:
   typ=self.num('B');n=self.num('i')
   if n<0 or n>MAX_LIST or (n and typ==0):raise ValueError('NBT list limit/type')
   return [self.payload(typ,depth+1) for _ in range(n)]
  if t==10:
   v={}
   while True:
    typ=self.num('B')
    if not typ:break
    name=self.string()
    if name in v:raise ValueError('duplicate compound key')
    v[name]=self.payload(typ,depth+1)
   return v
  if t in (11,12):
   n=self.num('i');fmt='i' if t==11 else 'q'
   if n<0 or n>MAX_LIST:raise ValueError('NBT array limit')
   return [self.num(fmt) for _ in range(n)]
  raise ValueError('unsupported NBT tag '+str(t))

def parse_nbt(data):
 if len(data)>MAX_EXPANDED:raise ValueError('NBT expanded limit')
 r=Reader(data);typ=r.num('B');name=r.string()
 if typ!=10:raise ValueError('NBT root is not compound')
 result=r.payload(typ)
 if r.i!=len(data):raise ValueError('NBT has trailing bytes')
 return result

def strict_pairs(pairs):
 result={}
 for key,value in pairs:
  if key in result:raise ValueError('duplicate JSON key')
  result[key]=value
 return result

def inspect(jar=JAR,expected_sha=SHA):
 path=jar_audit.local_path(jar);before=path.stat()
 with path.open('rb') as f:
  if hashlib.file_digest(f,'sha256').hexdigest()!=expected_sha:raise ValueError('hash mismatch')
  f.seek(0)
  with zipfile.ZipFile(f) as z:
   jar_audit.validate_entries(z.infolist());templates=[];pools=[]
   for name in NAMES:
    entry='data/create_structures_arise/structure/'+name;raw=jar_audit.read_limited(z,z.getinfo(entry),MAX_ZIP_MEMBER)
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:data=gz.read(MAX_EXPANDED+1)
    tree=parse_nbt(data);found=[]
    for block in tree.get('blocks',[]):
     if not isinstance(block,dict):continue
     nbt=block.get('nbt',{})
     if not isinstance(nbt,dict) or not ('LastKnownPos' in nbt or 'Controller' in nbt):continue
     state=block.get('state');palette=tree.get('palette',[]);stateobj=palette[state] if isinstance(state,int) and isinstance(palette,list) and 0<=state<len(palette) else {}
     found.append({'block_pos':block.get('pos'),'palette_name':stateobj.get('Name') if isinstance(stateobj,dict) else None,'block_entity_id':nbt.get('id'),'last_known_pos':nbt.get('LastKnownPos'),'controller':nbt.get('Controller')})
    tanks=[x for x in found if x['palette_name']=='create:fluid_tank']
    templates.append({'path':entry,'sha256':hashlib.sha256(raw).hexdigest(),'gzip_bytes':len(raw),'expanded_bytes':len(data),'blocks_with_fields':len(found),'fluid_tanks_with_fields':len(tanks),'fluid_tanks_with_controller':sum(x['controller'] is not None for x in tanks),'examples':found[:3]})
   for name in POOLS:
    entry='data/create_structures_arise/worldgen/template_pool/'+name+'.json';raw=jar_audit.read_limited(z,z.getinfo(entry),MAX_ZIP_MEMBER)
    obj=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=strict_pairs);elements=obj.get('elements',[])
    if not isinstance(elements,list):raise ValueError('pool elements not list')
    pools.append({'path':entry,'sha256':hashlib.sha256(raw).hexdigest(),'locations':[e.get('element',{}).get('location') for e in elements if isinstance(e,dict) and isinstance(e.get('element'),dict)]})
 after=path.stat()
 if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('artifact changed during scan')
 return {'schema':'eog-structures-arise-nbt-evidence/v1','record_id':'manifest:001112','version':'176.49.49','source_url':SOURCE,'sha256':expected_sha,'templates':templates,'pools':pools,'limits':{'templates':len(NAMES),'pools':len(POOLS),'zip_member_bytes':MAX_ZIP_MEMBER,'expanded_nbt_bytes':MAX_EXPANDED,'nbt_nodes':MAX_NODES,'nbt_depth':MAX_DEPTH,'list_entries':MAX_LIST},'limitations':['Five named template entries and three pool definitions only; not an exhaustive archive scan.','Coordinates are stored NBT values; template processing, transforms, data-pack selection and runtime interpretation are unverified.','No code execution, world generation or archive extraction occurred.']}

def main():
 parser=argparse.ArgumentParser(description=__doc__);group=parser.add_mutually_exclusive_group();group.add_argument('--write',action='store_true');group.add_argument('--check',action='store_true');args=parser.parse_args()
 try:
  result=inspect();text=json.dumps(result,sort_keys=True,indent=2,ensure_ascii=True)+'\n'
  if args.write:
   temporary=OUTPUT.with_name(OUTPUT.name+'.tmp')
   with temporary.open('x',encoding='utf-8',newline='\n') as h:h.write(text)
   temporary.replace(OUTPUT);print('Wrote bounded structure evidence.')
  elif args.check:
   if not OUTPUT.exists() or json.loads(OUTPUT.read_text(encoding='utf-8'))!=result:print('ERROR: evidence missing or changed',file=sys.stderr);return 1
   print('Structure evidence matches the pinned local candidate.')
  else:print(text,end='')
  return 0
 except (ValueError,OSError,EOFError,zipfile.BadZipFile,UnicodeError,KeyError,TypeError,RecursionError) as e:print('ERROR: '+str(e),file=sys.stderr);return 1
if __name__=='__main__':raise SystemExit(main())
