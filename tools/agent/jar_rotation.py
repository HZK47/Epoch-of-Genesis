"""Finite, checkpointed repetition of quiescent static-evidence handoffs.

The first legacy handoff must finish successfully. Each subsequent handoff
waits for a newly completed NVIDIA draft batch and uses the same cooperative
stops and permissions as jar_handoff. This does not complete or verify the
research index, and never modifies the old source coordinator or claims.
"""
import argparse, hashlib, json, os, sys, time, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'tools/agent'))
import jar_handoff as handoff
import nvidia_mcp as bridge
import nvidia_source_bound_scheduler as scheduler

STATE=ROOT/'.cache/agent/jar-rotation';STOP=STATE/'stop.requested'
LEGACY=((28612,134418467585409120),(16692,134418467586171521))
TAG='f5cae370c0804564957894b7176f8dff'
MAX_SECONDS=7*24*3600;MAX_CYCLES=200;POLL=15

def save(value):
 STATE.mkdir(parents=True,exist_ok=True);path=STATE/'status.json';tmp=STATE/('.status-'+uuid.uuid4().hex)
 tmp.write_text(json.dumps(value,sort_keys=True),encoding='utf8');os.replace(tmp,path)

def result_safe(value):
 if not isinstance(value,dict) or value.get('scan') not in ('batch_complete','queue_exhausted'):return False
 r=value.get('restarts')
 return (isinstance(r,dict) and all(type(r.get(k)) is int and r[k]>0 for k in ('nvidia','source','readme')) and
         isinstance(r.get('static'),dict) and type(r['static'].get('pid')) is int and r['static']['pid']>0)

def checkpoint():
 cp=handoff.handoff.read(ROOT/'.cache/agent/static-jar-evidence-pass/batch-checkpoint.json')
 queue_path=ROOT/'.cache/agent/static-jar-evidence-pass/queue.json'
 raw=queue_path.read_bytes()
 if len(raw)>16*1024*1024:raise ValueError('queue_too_large')
 queue=json.loads(raw)
 if not isinstance(cp,dict) or type(cp.get('next_index')) is not int or not isinstance(queue,dict) or not isinstance(queue.get('items'),list):raise ValueError('checkpoint_invalid')
 if not 0<=cp['next_index']<=len(queue['items']) or cp.get('queue_sha256')!=hashlib.sha256(raw).hexdigest():raise ValueError('checkpoint_invalid')
 return cp['next_index'],len(queue['items']),cp['queue_sha256']

def nvidia_completed():
 state=handoff.handoff.read(handoff.handoff.NVIDIA/'journal.json')
 last=state.get('last') or {};done=last.get('completed_after')
 if state.get('state') in ('blocked','stopped','reconciliation_required','budget_reached'):raise ValueError('nvidia_not_running')
 if type(done) is not int or done<0:raise ValueError('nvidia_checkpoint_invalid')
 return done

def wait_for(predicate,deadline):
 while time.monotonic()<deadline:
  if STOP.exists():return False
  if predicate():return True
  time.sleep(min(POLL,max(0,deadline-time.monotonic())))
 return False

def work(max_seconds=MAX_SECONDS,max_cycles=MAX_CYCLES):
 if type(max_seconds) is not int or not 1<=max_seconds<=MAX_SECONDS or type(max_cycles) is not int or not 1<=max_cycles<=MAX_CYCLES:raise ValueError('invalid_budget')
 deadline=time.monotonic()+max_seconds; result={'schema':'eog-jar-rotation/v1','state':'waiting_for_legacy_handoff','cycles':0,'pid':os.getpid(),'scope':'static_candidates_only_not_full_index_or_compatibility'};save(result)
 try:
  if not wait_for(lambda:all(scheduler.original_process_dead(pid,created) for pid,created in LEGACY),deadline):raise ValueError('legacy_wait_stopped_or_timed_out')
  legacy=handoff.handoff.read(handoff.STATE/'status.json')
  if legacy.get('tag')!=TAG or not result_safe(legacy):raise ValueError('legacy_handoff_unverified')
  index,total,qhash=checkpoint()
  if index<81:raise ValueError('legacy_checkpoint_unverified')
  while result['cycles']<max_cycles and time.monotonic()<deadline and not STOP.exists():
   result.update(index=index,total=total)
   if index==total:result['state']='static_queue_exhausted';save(result);return result
   after=nvidia_completed();result.update(state='waiting_for_nvidia_batch',nvidia_completed=after);save(result)
   if not wait_for(lambda:nvidia_completed()>after,deadline):break
   if STOP.exists():break
   result['state']='handoff_running';save(result)
   # Controller lock is separate from all shared phase locks. The handoff
   # itself checks its four worker stops and process census before scanning.
   with bridge.file_lock(handoff.STATE/'controller.lock',wait=0):value=handoff.run(max_wait=11400,batch_size=16)
   if not result_safe(value):raise ValueError('handoff_or_restart_unverified')
   new_index,new_total,new_hash=checkpoint()
   if new_hash!=qhash or new_total!=total or not index<new_index<=min(total,index+16):raise ValueError('batch_progress_unverified')
   index=new_index;result.update(cycles=result['cycles']+1,index=index);save(result)
  result['state']='stopped' if STOP.exists() else 'budget_reached';save(result);return result
 except Exception as exc:
  code=str(exc) if isinstance(exc,ValueError) and str(exc).replace('_','').isalnum() and len(str(exc))<80 else 'unexpected_error'
  result.update(state='blocked',error_code=code,error_category=type(exc).__name__);save(result);return result

def main():
 p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--work',action='store_true');g.add_argument('--stop',action='store_true');a=p.parse_args()
 STATE.mkdir(parents=True,exist_ok=True)
 if a.stop:
  # Do not replace an existing owner's stop.
  try:
   with STOP.open('x',encoding='utf8') as f:json.dump({'requested':True},f)
  except FileExistsError:pass
  print('stop_requested');return
 try:
  with bridge.file_lock(STATE/'controller.lock',wait=0):work()
 except TimeoutError:print('controller_already_running')

if __name__=='__main__':main()