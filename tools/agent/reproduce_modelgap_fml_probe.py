"""Reproduce a pinned FML metadata lookup without loading Minecraft or mod code.

Only the probe's in-memory string is changed for the scoped-header control.
"""
from __future__ import annotations
import hashlib,json,os,subprocess,sys,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import jar_audit
RESULT=ROOT/'docs/research/modelgap-fml-probe-results.json'
MAX_SOURCE=1024*1024

def checked(item):
 path=(ROOT/item['path']).resolve()
 if not path.is_relative_to(ROOT) or not path.is_file():raise ValueError('Missing or non-project input: '+item['path'])
 if 'sha256_lf' in item:
  if path.stat().st_size>MAX_SOURCE:raise ValueError('Probe source exceeds limit')
  actual=hashlib.sha256(path.read_bytes().replace(b'\r\n',b'\n')).hexdigest();expected=item['sha256_lf']
 else:
  with path.open('rb') as f:actual=hashlib.file_digest(f,'sha256').hexdigest()
  expected=item['sha256']
 if actual!=expected:raise ValueError('Checksum mismatch: '+item['path'])
 return path

def main():
 try:
  data=json.loads(RESULT.read_text(encoding='utf-8'));items=data['files']
  if not isinstance(items,list) or len(items)!=5:raise ValueError('Unexpected evidence input count')
  loader,core,toml,source,jar=[checked(x) for x in items]
  with zipfile.ZipFile(jar) as z:
   infos=z.infolist();jar_audit.validate_entries(infos)
   entries=[i for i in infos if i.filename=='META-INF/neoforge.mods.toml']
   if len(entries)!=1:raise ValueError('Missing or ambiguous metadata')
   raw=jar_audit.read_limited(z,entries[0],jar_audit.MAX_METADATA)
   if hashlib.sha256(raw).hexdigest()!=data['metadata_sha256']:raise ValueError('Metadata checksum mismatch')
  (ROOT/'.tmp').mkdir(exist_ok=True);cp=os.pathsep.join(map(str,(loader,core,toml)))
  with tempfile.TemporaryDirectory(prefix='modelgap-fml-',dir=ROOT/'.tmp') as temp:
   compile_result=subprocess.run(['javac','-cp',cp,'-d',temp,str(source)],capture_output=True,text=True,encoding='utf-8',timeout=15)
   if compile_result.returncode:raise ValueError('Probe compilation failed: '+compile_result.stderr[-1000:])
   run=subprocess.run(['java','-cp',temp+os.pathsep+cp,'ModelGapDependencyProbe',str(jar)],capture_output=True,text=True,encoding='utf-8',timeout=15)
   if run.returncode:raise ValueError('Probe failed: '+run.stderr[-1000:])
   if run.stdout.replace('\r\n','\n')!=data['stdout'].replace('\r\n','\n'):raise ValueError('Probe output differs from recorded evidence')
  print('PASS: isolated Model Gap Fix FML dependency lookup matches recorded evidence; no Minecraft runtime was launched.')
  return 0
 except (OSError,ValueError,KeyError,TypeError,zipfile.BadZipFile,subprocess.TimeoutExpired) as exc:
  print('ERROR: '+str(exc),file=sys.stderr);return 1

if __name__=='__main__':raise SystemExit(main())
