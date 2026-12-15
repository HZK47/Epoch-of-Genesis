"""Windows Job-bounded private-stdin NVIDIA MCP role runner."""
import hashlib,importlib.util,json,os,re,sys,threading,time,types
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
DIR=Path(__file__).resolve().parent
MAX_INPUT=256*1024;MAX_OUTPUT=16*1024*1024;DEFAULT_SECONDS=360;MAX_SECONDS=900
HELPER_SHA='ded600a90e5c0d516e007f36d55dfa640ecf907bf46429398f8e4a37d736b0be';WORKER_SHA='8f1e5c77110e83ce7c86a975d6b979852a58cad0319939d30e353b57e8ef5d40';METER_SHA='c5800fd9804bbc610a88d75682deec941359ff75e324464d52221f9474b66a63';OPENCODE_SHA='69f078313bd5c27035cea21ccd1fdff5a151ce6a9d188f0240229283be7fc3e3'

def pinned(name,expected):
 path=DIR/(name+'.py')
 if path.is_symlink() or not path.resolve().is_relative_to(ROOT.resolve()):raise ValueError('worker_path_invalid')
 data=path.read_bytes()
 if len(data)>1024*1024 or hashlib.sha256(data).hexdigest()!=expected:raise ValueError('worker_hash_mismatch')
 return path,data

def failure(code):return {'ok':False,'error_code':code,'error':'The bounded NVIDIA role did not complete.'}

def run(payload,seconds=DEFAULT_SECONDS,*,expected_bridge_sha):
 if not isinstance(seconds,(int,float)) or isinstance(seconds,bool) or not .1<=seconds<=MAX_SECONDS:raise ValueError('invalid_role_timeout')
 raw=json.dumps(payload,ensure_ascii=True,separators=(',',':')).encode('utf8')
 if len(raw)>MAX_INPUT:raise ValueError('role_input_too_large')
 helper_path,helper_raw=pinned('nvidia_bridge_process',HELPER_SHA);worker_path,_=pinned('nvidia_bridge_worker',WORKER_SHA)
 pinned('nvidia_meter',METER_SHA);pinned('opencode_agent',OPENCODE_SHA)
 bridge_path=DIR/'nvidia_mcp.py';bridge_raw=bridge_path.read_bytes()
 if len(bridge_raw)>1024*1024:raise ValueError('bridge_hash_invalid')
 bridge_sha=hashlib.sha256(bridge_raw).hexdigest()
 if not isinstance(expected_bridge_sha,str) or not re.fullmatch(r'[a-f0-9]{64}',expected_bridge_sha) or bridge_sha!=expected_bridge_sha:raise ValueError('bridge_revision_changed')
 base=Path(getattr(sys,'_base_executable','')).resolve(strict=True)
 if not base.is_relative_to(ROOT.resolve(strict=True)):raise ValueError('external_python_base_refused')
 temp=ROOT/'.tmp';temp.mkdir(parents=True,exist_ok=True)
 module=types.ModuleType('eog_bridge_process_pinned');module.__file__=str(helper_path)
 exec(compile(helper_raw,str(helper_path),'exec'),module.__dict__)
 proc,job=module.start(base,worker_path,[WORKER_SHA,bridge_sha,METER_SHA,OPENCODE_SHA],ROOT,temp)
 output=bytearray();overflow=threading.Event();io_error=threading.Event()
 def write():
  try:proc.stdin.write(raw);proc.stdin.close()
  except (OSError,ValueError):io_error.set()
 def read():
  try:
   while True:
    block=proc.stdout.read1(65536)
    if not block:break
    if len(output)+len(block)>MAX_OUTPUT:overflow.set();break
    output.extend(block)
  except (OSError,ValueError):io_error.set()
  finally:proc.stdout.close()
 writer=threading.Thread(target=write,daemon=True);reader=threading.Thread(target=read,daemon=True)
 writer.start();reader.start();deadline=time.monotonic()+seconds;code=None
 try:
  while proc.poll() is None and not overflow.is_set() and not io_error.is_set() and time.monotonic()<deadline:time.sleep(.05)
  if proc.poll() is None:
   code='NVIDIA_ROLE_OUTPUT_LIMIT' if overflow.is_set() else 'NVIDIA_ROLE_TIMEOUT' if time.monotonic()>=deadline else 'NVIDIA_ROLE_IO_ERROR'
  job.close()
  try:proc.wait(timeout=5)
  except Exception:
   try:proc.kill();proc.wait(timeout=5)
   except Exception:pass
  writer.join(timeout=2);reader.join(timeout=2)
  if code:return failure(code)
  if overflow.is_set() or writer.is_alive() or reader.is_alive() or io_error.is_set():return failure('NVIDIA_ROLE_IO_ERROR')
  if proc.returncode!=0:return failure('NVIDIA_ROLE_WORKER_FAILED')
  try:
   result=json.loads(bytes(output))
   if not isinstance(result,dict) or type(result.get('ok')) is not bool:raise ValueError()
   return result
  except (ValueError,UnicodeError):return failure('NVIDIA_ROLE_INVALID_RESPONSE')
 finally:
  job.close()


