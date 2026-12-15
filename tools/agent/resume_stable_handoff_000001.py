"""Finite unattended handoff for the recorded stable-read incident.

Run only after requesting the four documented cooperative stops. It never
clears a changed marker, applies recovery only after a verified preview and
quiescence, and preserves unresolved claims. Output is project-local.
"""
from __future__ import annotations
import json,os,re,subprocess,sys,time,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import reconcile_stable_read_000001 as recovery
RUNNER=ROOT/'tools/agent/run_bounded.py';PY=Path(sys.executable);STATE=ROOT/'.cache/agent/stable-read-handoff';NVIDIA=ROOT/'.cache/agent/nvidia-driver-supervisor';SOURCE=ROOT/'.cache/agent/modrinth-source-only-merge';README=ROOT/'.cache/agent/github-readme-triage';STATIC=ROOT/'.cache/agent/static-import-queue'
MARKERS={'nvidia':NVIDIA/'stop.requested','source':SOURCE/'stop.requested','readme':README/'stop.requested','static':STATIC/'stop.requested'}
NO_WINDOW=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0

def read(path,limit=4*1024*1024):
 data=path.read_bytes()
 if len(data)>limit:raise ValueError('state_too_large')
 return json.loads(data)
def marker_identity(path):
 st=path.stat();raw=path.read_bytes()
 if len(raw)>4096:raise ValueError('marker_invalid')
 return (st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,raw)
def unchanged(path,identity):
 try:return marker_identity(path)==identity
 except OSError:return False
def save(value):
 STATE.mkdir(parents=True,exist_ok=True);path=STATE/'status.json';temp=STATE/('.status-'+uuid.uuid4().hex+'.tmp')
 temp.write_text(json.dumps(value,sort_keys=True),encoding='utf8');os.replace(temp,path)
def bounded(script,args,seconds):
 cmd=[str(PY),'-I','-B',str(RUNNER),'--seconds',str(seconds),'--',str(PY),'-I','-B',str(ROOT/'tools/agent'/script),*args]
 completed=subprocess.run(cmd,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,timeout=seconds+30,creationflags=NO_WINDOW)
 match=re.search(r'log=(\.cache/agent/logs/[a-f0-9]{32}\.log)',completed.stdout)
 if completed.returncode!=0 or not match:raise RuntimeError('bounded_action_failed')
 path=ROOT/match.group(1);raw=path.read_bytes()
 if len(raw)>1024*1024:raise ValueError('log_too_large')
 return raw.decode('utf8').strip(),match.group(1)
def spawn(name,args,tag):
 STATE.mkdir(parents=True,exist_ok=True);out=(STATE/(tag+'-'+name+'.out.log')).open('ab');err=(STATE/(tag+'-'+name+'.err.log')).open('ab')
 try:p=subprocess.Popen([str(PY),'-I','-B',*args],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=out,stderr=err,creationflags=NO_WINDOW)
 finally:out.close();err.close()
 return p.pid
def resume_nvidia(identity,tag):
 if not unchanged(MARKERS['nvidia'],identity):return 'marker_changed'
 state=read(NVIDIA/'journal.json')
 if state.get('state')!='stopped' or state.get('pending') is not None:return 'not_safely_stopped'
 bounded('nvidia_driver_supervisor.py',['--resume'],60)
 return spawn('nvidia',[str(ROOT/'tools/agent/nvidia_driver_supervisor.py'),'--work','--max-cycles','100','--max-seconds','86400'],tag)
def resume_waiter(name,script,identity,tag):
 if not unchanged(MARKERS[name],identity):return 'marker_changed'
 return spawn(name,[str(RUNNER),'--seconds','7200','--',str(PY),'-I','-B',str(ROOT/'tools/agent'/script),'--resume'],tag)
def run(max_wait=11400):
 if type(max_wait) is not int or not 1<=max_wait<=11400:raise ValueError('invalid_deadline')
 markers={name:marker_identity(path) for name,path in MARKERS.items()};tag=uuid.uuid4().hex;result={'state':'waiting','tag':tag,'pid':os.getpid(),'recovery':'not_started','restarts':{}};save(result);deadline=time.monotonic()+max_wait
 try:
  while time.monotonic()<deadline:
   if any(not unchanged(MARKERS[n],markers[n]) for n in MARKERS):raise RuntimeError('stop_marker_changed')
   sup=read(NVIDIA/'journal.json');src=read(SOURCE/'progress.json');readme=read(README/'phase-progress.json')
   if sup.get('state')=='stopped' and sup.get('pending') is None and src.get('state')=='stopped' and readme.get('status')=='stopped':break
   if sup.get('state') not in ('running','ready','stopped'):raise RuntimeError('nvidia_state_blocked')
   time.sleep(min(5,max(0,deadline-time.monotonic())))
  else:raise TimeoutError('handoff_deadline')
  # Wait for stopped processes to exit; this is a process census, not a lock probe.
  census_deadline=time.monotonic()+45
  while not recovery.r.no_related_processes():
   if time.monotonic()>=census_deadline:raise RuntimeError('related_process_live_or_unknown')
   if any(not unchanged(MARKERS[n],markers[n]) for n in MARKERS):raise RuntimeError('stop_marker_changed')
   time.sleep(2)
  snapshot,log=bounded('reconcile_stable_read_000001.py',['--snapshot'],120);data=json.loads(snapshot)
  if data.get('state')!='snapshot_only':raise RuntimeError('snapshot_invalid')
  att=STATE/(tag+'-attestation.json');att.write_text(json.dumps(data,sort_keys=True),encoding='utf8')
  preview,log=bounded('reconcile_stable_read_000001.py',['--attestation',str(att)],600)
  if json.loads(preview).get('state')!='validated_preview':raise RuntimeError('preview_invalid')
  applied,log=bounded('reconcile_stable_read_000001.py',['--attestation',str(att),'--apply'],900)
  value=json.loads(applied)
  if value.get('state')!='supervisor_claim_archived':raise RuntimeError('apply_invalid')
  result.update(recovery='supervisor_claim_archived',operation=value['operation'],recovery_log=log)
 except Exception as exc:
  result.update(recovery='blocked',error_category=type(exc).__name__,error_code=str(exc) if re.fullmatch('[a-z_]{1,80}',str(exc)) else 'handoff_error')
 finally:
  for name,fn in [('nvidia',lambda:resume_nvidia(markers['nvidia'],tag)),('source',lambda:resume_waiter('source','modrinth_source_only_merge.py',markers['source'],tag)),('readme',lambda:resume_waiter('readme','github_readme_phase.py',markers['readme'],tag))]:
   try:result['restarts'][name]=fn()
   except Exception as exc:result['restarts'][name]='restart_failed_'+type(exc).__name__
  result['state']='workers_restored_or_reported';save(result)
 if result['recovery']=='supervisor_claim_archived' and unchanged(MARKERS['static'],markers['static']):
  try:
   value,log=bounded('static_import_queue.py',['--resume','--max-records','1'],1800);ledger=read(STATIC/'ledger.json')
   if value not in ('pass_finished','batch_limit_reached','stopped','watch_deadline') or ledger.get('pending') is not None:raise RuntimeError('importer_check_unverified')
   if (STATIC/'stop.requested').exists():raise RuntimeError('importer_stop_present')
   result['importer_check']=value;result['importer_check_log']=log
   result['restarts']['static']=spawn('static',[str(ROOT/'tools/agent/static_import_supervisor.py'),'--work','--max-cycles','16'],tag)
  except Exception as exc:result['importer_check']='blocked';result['importer_error']=type(exc).__name__
 else:result['importer_check']='not_started'
 result['state']='finished';save(result);return result
if __name__=='__main__':
 try:run()
 except Exception as exc:save({'state':'startup_blocked','error_category':type(exc).__name__})