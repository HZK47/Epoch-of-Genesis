"""Hash-bound, private-stdin worker for bounded NVIDIA and OpenCode MCP roles."""
import hashlib,json,re,sys,types
from pathlib import Path
DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR))
MAX_INPUT=256*1024

def pinned_module(name,expected):
 if not re.fullmatch(r'[a-f0-9]{64}',expected):raise ValueError('invalid_module_hash')
 path=DIR/(name+'.py');data=path.read_bytes()
 if len(data)>1024*1024 or hashlib.sha256(data).hexdigest()!=expected:raise ValueError('module_hash_mismatch')
 module=types.ModuleType(name);module.__file__=str(path);sys.modules[name]=module
 exec(compile(data,str(path),'exec'),module.__dict__);return module

def parse(raw):
 def pairs(items):
  out={}
  for key,value in items:
   if key in out:raise ValueError('duplicate_key')
   out[key]=value
  return out
 return json.loads(raw,object_pairs_hook=pairs)

def main():
 try:
  if len(sys.argv)!=4:raise ValueError('invalid_worker_arguments')
  pinned_module('nvidia_meter',sys.argv[2]);bridge=pinned_module('nvidia_mcp',sys.argv[1])
  data=sys.stdin.buffer.read(MAX_INPUT+1)
  if len(data)>MAX_INPUT:raise ValueError('input_too_large')
  value=parse(data)
  if not isinstance(value,dict):raise ValueError('invalid_role')
  if value.get('kind')=='generic' and set(value)=={'kind','task'}:
   result=bridge.query(value['task'],bridge.settings())
  elif value.get('kind')=='opencode' and set(value)=={'kind','prompt','files'}:
   opencode=pinned_module('opencode_agent',sys.argv[3])
   result=opencode.run(bridge,value['prompt'],value['files'])
  else:raise ValueError('invalid_role')
  print(json.dumps(result,ensure_ascii=True,separators=(',',':')));return 0
 except Exception:
  print(json.dumps({'ok':False,'error_code':'NVIDIA_ROLE_WORKER_FAILED','error':'The NVIDIA role worker failed.'}));return 1
if __name__=='__main__':raise SystemExit(main())
