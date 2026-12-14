"""Inspect selected Furniture candidate Sable tags without running mod code."""
import argparse, hashlib, json, sys, zipfile
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--project-root',type=Path,required=True);a=p.parse_args()
root=a.project_root.resolve(strict=True);sys.path.insert(0,str(root/'tools/agent'))
import artifact_rights,jar_audit
rows=[json.loads(x) for x in (root/'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines() if x]
policy=artifact_rights.load_policy_with_backlog(rows)
sha='a0fe29279052239babd54bedb1b1356123837e451fd8a34187293379863dde0b'
selected=[r for r in rows if r['record_id']=='manifest:000207' and r['sha256']==sha]
if len(selected)!=1: raise ValueError('Expected one catalog candidate')
r=selected[0];artifact_rights.assert_allowed(r,policy)
path=jar_audit.local_path(r['path']);before=path.stat()
with path.open('rb') as f: actual=hashlib.file_digest(f,'sha256').hexdigest()
if actual!=sha: raise ValueError('SHA-256 mismatch')
with zipfile.ZipFile(path) as z:
 infos=z.infolist();jar_audit.validate_entries(infos)
 matches=[i for i in infos if i.filename.startswith('data/sable/') and '/tags/' in i.filename and i.filename.endswith('.json')]
 print(json.dumps({'record_id':r['record_id'],'version':r['version'],'sha256':actual,'source_url':r['source_url'],'tags':[{'path':i.filename,'content':json.loads(jar_audit.read_limited(z,i,262144).decode('utf-8-sig'))} for i in matches]},indent=2))
after=path.stat()
if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):raise ValueError('JAR changed during inspection')
