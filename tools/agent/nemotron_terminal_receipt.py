"""Fail-closed enrichment run receipts; all public operations require scheduler lock.

Callers MUST hold the real research-scheduler interprocess lock for the entire
operation. The scheduler calls finish_run only after all planned phases finish;
this helper cannot infer control flow from phase-boundary checkpoints.
"""
from __future__ import annotations
import datetime,hashlib,json,os,re,tempfile,time,uuid
from pathlib import Path

PROJECT_ROOT=Path(__file__).resolve().parents[2]
RID=re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$')
HEX=re.compile(r'^[0-9a-f]{64}$');RUN_ID=re.compile(r'^[0-9a-f]{32}$')
MAX_QUEUE=16*1024*1024;MAX_RESULT=8*1024*1024;MAX_META=1024*1024;MAX_ROWS=10000
HEADER=b'eog-nemotron-inventory/v1\n'


def digest(raw):return hashlib.sha256(raw).hexdigest()
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
def timestamp(value):
    if not isinstance(value,str):raise ValueError('invalid_timestamp')
    try:d=datetime.datetime.fromisoformat(value.replace('Z','+00:00'))
    except ValueError:raise ValueError('invalid_timestamp') from None
    if d.tzinfo is None or d.utcoffset()!=datetime.timedelta(0):raise ValueError('invalid_timestamp')
    return d
def pairs(values):
    out={}
    for key,value in values:
        if key in out:raise ValueError('duplicate_json_key')
        out[key]=value
    return out
def parse(raw):
    try:return json.loads(raw.decode('utf-8-sig'),object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite_json')))
    except (UnicodeError,json.JSONDecodeError):raise ValueError('invalid_json') from None


def safe(root,path):
    project=PROJECT_ROOT.resolve(strict=True);root=Path(root)
    if not root.resolve(strict=True).is_relative_to(project):raise ValueError('root_outside_project')
    path=Path(path)
    if not path.resolve(strict=False).is_relative_to(root.resolve(strict=True)):raise ValueError('path_outside_root')
    for part in (path,*path.parents):
        if part==project.parent:break
        try:info=part.lstat()
        except FileNotFoundError:continue
        if part.is_symlink() or bool(getattr(info,'st_file_attributes',0)&0x400):raise ValueError('unsafe_reparse_path')
        if part==project:break
    return path


def bounded(root,path,limit):
    path=safe(root,path)
    if not path.is_file() or path.stat().st_size>limit:raise ValueError('missing_or_oversize_input')
    before=path.stat()
    with path.open('rb') as stream:raw=stream.read(limit+1)
    after=path.stat()
    if len(raw)>limit or before.st_size!=after.st_size or before.st_mtime_ns!=after.st_mtime_ns or len(raw)!=after.st_size:raise ValueError('input_changed_during_read')
    return raw


def atomic(root,path,value):
    path=safe(root,path);path.parent.mkdir(parents=True,exist_ok=True);safe(root,path)
    fd,name=tempfile.mkstemp(prefix='.terminal-',suffix='.tmp',dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf8',newline='\n') as stream:
            json.dump(value,stream,sort_keys=True,ensure_ascii=True,separators=(',',':'));stream.write('\n');stream.flush();os.fsync(stream.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


def paths(root):
    root=Path(root);run=root/'.cache/agent/nemotron-research'
    return {'run':run,'queue':run/'enrich-queue.json','results':run/'enriched-results',
            'start':run/'run-start-enriched.json','progress':run/'progress-enriched.json',
            'control':run/'control-flow-complete-enriched.json','complete':run/'run-complete-enriched.json','bindings':run/'enriched-bindings',
            'scheduler':root/'tools/agent/nemotron_scheduler.py'}


def queue_state(root=PROJECT_ROOT):
    p=paths(root);raw=bounded(root,p['queue'],MAX_QUEUE);queue=parse(raw)
    if not isinstance(queue,dict) or not isinstance(queue.get('records'),list) or not 1<=len(queue['records'])<=MAX_ROWS:raise ValueError('invalid_queue')
    ids=[];seen=set()
    for row in queue['records']:
        rid=row.get('record_id') if isinstance(row,dict) else None
        if not isinstance(rid,str) or not RID.fullmatch(rid) or rid in seen:raise ValueError('invalid_queue_identity')
        seen.add(rid);ids.append(rid)
    return digest(raw),sorted(ids)
def queue_sha256(root=PROJECT_ROOT):return queue_state(root)[0]


def item_fingerprints(root=PROJECT_ROOT):
    raw=bounded(root,paths(root)['queue'],MAX_QUEUE);queue=parse(raw);queue_state(root)
    result={}
    for item in queue['records']:
        rid=item['record_id']
        if any(not isinstance(item.get(k),str) for k in ('name','research_list','source_link')):raise ValueError('invalid_queue_identity')
        identity={k:item[k] for k in ('record_id','name','research_list','source_link')}
        result[rid]=digest(json.dumps(identity,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii'))
    return digest(raw),result


def write_result_binding(rid,result_sha256,root=PROJECT_ROOT):
    """Scheduler-only: after writing a new result, bind its known in-memory SHA.

    Caller owns the scheduler lock and supplies the hash of the exact bytes it
    just wrote, without reopening any result. Crash before binding is legacy.
    """
    if not isinstance(rid,str) or not RID.fullmatch(rid) or not isinstance(result_sha256,str) or not HEX.fullmatch(result_sha256):raise ValueError('invalid_result_binding')
    queue_hash,items=item_fingerprints(root)
    if rid not in items:raise ValueError('invalid_queue_identity')
    value={'schema':'eog-nemotron-result-binding/v1','record_id':rid,'queue_sha256':queue_hash,
           'item_identity_sha256':items[rid],'result_sha256':result_sha256,'observed_at':utc()}
    path=paths(root)['bindings']/(rid.replace(':','-')+'.json');atomic(root,path,value);return value


def result_provenance(root,rid,result_sha,queue_hash,item_hash):
    path=paths(root)['bindings']/(rid.replace(':','-')+'.json')
    safe(root,path)
    if not path.exists():return 'legacy_unbound',None
    try:
        raw=bounded(root,path,MAX_META);binding=parse(raw)
        if (not isinstance(binding,dict) or binding.get('schema')!='eog-nemotron-result-binding/v1' or
            binding.get('record_id')!=rid or binding.get('queue_sha256')!=queue_hash or
            binding.get('item_identity_sha256')!=item_hash or binding.get('result_sha256')!=result_sha):return 'legacy_unbound',None
        timestamp(binding.get('observed_at'))
        return 'bound',digest(raw)
    except (OSError,ValueError,TypeError):return 'legacy_unbound',None


def inventory(root=PROJECT_ROOT):
    # A cooperating source publisher may add a state after the snapshot. Each
    # protected read catches the complete state-set change under the short gate;
    # rebuild only a bounded number of times, then fail closed for review.
    for attempt in range(3):
        try:return _inventory_attempt(root)
        except ValueError as exc:
            if str(exc)!='rights_inputs_changed' or attempt==2:raise
            time.sleep(.1)


def _inventory_attempt(root):
    # Import lazily so the rights prefilter can reuse our strict path helpers.
    import nemotron_rights_prefilter as rights
    p=paths(root);queue_hash,ids=queue_state(root);directory=safe(root,p['results'])
    if not directory.is_dir():raise ValueError('missing_results')
    expected={rid.replace(':','-')+'.json' for rid in ids};found=set()
    with os.scandir(directory) as entries:
        for entry in entries:
            if not entry.name.lower().endswith('.json'):continue
            if len(found)>=MAX_ROWS:raise ValueError('too_many_results')
            safe(root,directory/entry.name)
            if not entry.is_file(follow_symlinks=False) or entry.name in found:raise ValueError('invalid_result_path')
            found.add(entry.name)
    if found!=expected:raise ValueError('result_inventory_mismatch')
    with rights.guarded_metadata(root) as gate:
        bound_queue,items=item_fingerprints(root)
        if bound_queue!=queue_hash:raise ValueError('queue_changed_during_inventory')
        return _inventory_guarded(root,queue_hash,ids,directory,gate,rights,items)


def _inventory_guarded(root,queue_hash,ids,directory,gate,rights,items):
    import nemotron_rights_state_gate as state_gate
    statuses=gate['statuses'];entries=[]
    if set(statuses)!=set(ids):raise ValueError('rights_queue_identity_mismatch')
    acc=hashlib.sha256();acc.update(HEADER);counts={'allowed_count':0,'held_count':0,'unverified_count':0}
    for offset in range(0,len(ids),4):
        batch=ids[offset:offset+4];raws={}
        if any(statuses[rid]=='allowed' for rid in batch):
            with state_gate.hold(wait=30):
                rights.check_unchanged(root,gate)
                for rid in batch:
                    if statuses[rid]=='allowed':raws[rid]=bounded(root,directory/(rid.replace(':','-')+'.json'),MAX_RESULT)
                rights.check_unchanged(root,gate)
        for rid in batch:
            status=statuses[rid];scope=gate['scopes'][rid]
            if status not in ('allowed','held','unverified'):raise ValueError('invalid_rights_status')
            counts[status+'_count']+=1
            if status!='allowed':
                acc.update((rid+'\t'+status+'\t'+scope+'\n').encode('ascii'))
                entries.append({'record_id':rid,'status':status,'scope':scope,'sha256':None,'item_provenance':'not_read','binding_sha256':None});continue
            raw=raws[rid];result=parse(raw)
            if not isinstance(result,dict) or result.get('record_id')!=rid:raise ValueError('result_identity_mismatch')
            result_sha=digest(raw);provenance,binding_sha=result_provenance(root,rid,result_sha,queue_hash,items[rid])
            acc.update((rid+'\tallowed\t'+scope+'\t'+result_sha+'\t'+provenance+'\t'+(binding_sha or '-')+'\n').encode('ascii'))
            entries.append({'record_id':rid,'status':status,'scope':scope,'sha256':result_sha,'item_provenance':provenance,'binding_sha256':binding_sha})
    # Re-read queue after the inventory to detect non-cooperating replacements.
    if queue_state(root)!=(queue_hash,ids):raise ValueError('queue_changed_during_inventory')
    rights.check_unchanged(root,gate,'__final__');again=rights.metadata(root)
    if again['binding']!=gate['binding'] or again['statuses']!=statuses:raise ValueError('rights_inputs_changed')
    return ({'queue_sha256':queue_hash,'queue_count':len(ids),'result_count':len(ids),'result_inventory_sha256':acc.hexdigest(),
             'rights_policy_sha256':gate['binding']['policy_sha256'],'rights_status_sha256':gate['binding']['statuses_sha256'],**counts},entries)


def begin_run(root=PROJECT_ROOT,run_kind='full'):
    """Under scheduler lock, invalidate prior completion before any result writes."""
    if run_kind not in ('full','retry_only'):raise ValueError('invalid_run_kind')
    p=paths(root);safe(root,p['run']);p['run'].mkdir(parents=True,exist_ok=True)
    scheduler_sha=digest(bounded(root,p['scheduler'],2*1024*1024))
    start={'schema':'eog-nemotron-run-start/v1','run_id':uuid.uuid4().hex,'mode':'enrich',
           'run_kind':run_kind,'started_at':utc(),'scheduler_sha256':scheduler_sha}
    # A crash after this write leaves any old marker bound to a different start.
    atomic(root,p['start'],start);safe(root,p['control']).unlink(missing_ok=True);safe(root,p['complete']).unlink(missing_ok=True)
    return start


def check_start(value):
    if (not isinstance(value,dict) or value.get('schema')!='eog-nemotron-run-start/v1' or
        not isinstance(value.get('run_id'),str) or not RUN_ID.fullmatch(value['run_id']) or
        value.get('mode')!='enrich' or value.get('run_kind')!='full' or
        not isinstance(value.get('scheduler_sha256'),str) or not HEX.fullmatch(value['scheduler_sha256'])):raise ValueError('invalid_run_start')
    timestamp(value.get('started_at'))


def check_progress(value,start,inv):
    if (not isinstance(value,dict) or value.get('schema')!='eog-nemotron-progress/v1' or
        value.get('state')!='run_completed' or value.get('mode')!='enrich' or value.get('run_kind')!='full' or
        value.get('run_id')!=start['run_id'] or value.get('queue_sha256')!=inv['queue_sha256'] or
        type(value.get('queue_size')) is not int or value['queue_size']!=inv['queue_count'] or
        value.get('all_planned_phases_completed') is not True):raise ValueError('invalid_final_progress')
    if timestamp(value.get('updated_at'))<timestamp(start['started_at']):raise ValueError('invalid_timestamp_order')


def write_control_marker(run_id,root=PROJECT_ROOT):
    """Scheduler: after all phases, write a control marker without reading results."""
    p=paths(root);start_raw=bounded(root,p['start'],MAX_META);start=parse(start_raw);check_start(start)
    if run_id!=start['run_id']:raise ValueError('run_id_mismatch')
    if p['control'].exists():raise ValueError('control_already_exists')
    queue_hash,ids=queue_state(root);inv={'queue_sha256':queue_hash,'queue_count':len(ids)}
    progress_raw=bounded(root,p['progress'],MAX_META);progress=parse(progress_raw);check_progress(progress,start,inv)
    if digest(bounded(root,p['scheduler'],2*1024*1024))!=start['scheduler_sha256']:raise ValueError('scheduler_code_changed')
    completed=utc()
    if timestamp(completed)<timestamp(progress['updated_at']):raise ValueError('invalid_timestamp_order')
    marker={'schema':'eog-nemotron-control-complete/v1','run_id':run_id,'mode':'enrich','run_kind':'full',
             'final_state':'queue_exhausted','all_planned_phases_completed':True,**inv,
             'run_start_sha256':digest(start_raw),'progress_sha256':digest(progress_raw),
             'scheduler_sha256':start['scheduler_sha256'],'completed_at':completed}
    if bounded(root,p['start'],MAX_META)!=start_raw or bounded(root,p['progress'],MAX_META)!=progress_raw or queue_state(root)!=(queue_hash,ids) or digest(bounded(root,p['scheduler'],2*1024*1024))!=start['scheduler_sha256']:raise ValueError('input_changed_during_completion')
    atomic(root,p['control'],marker);return marker


def verify_control(root=PROJECT_ROOT):
    """Caller owns scheduler lock; require a complete control-flow marker."""
    p=paths(root);raw=bounded(root,p['control'],MAX_META);marker=parse(raw)
    start_raw=bounded(root,p['start'],MAX_META);start=parse(start_raw);check_start(start)
    queue_hash,ids=queue_state(root);inv={'queue_sha256':queue_hash,'queue_count':len(ids)}
    progress_raw=bounded(root,p['progress'],MAX_META);progress=parse(progress_raw);check_progress(progress,start,inv)
    if (not isinstance(marker,dict) or marker.get('schema')!='eog-nemotron-control-complete/v1' or marker.get('run_id')!=start['run_id'] or marker.get('mode')!='enrich' or marker.get('run_kind')!='full' or marker.get('final_state')!='queue_exhausted' or marker.get('all_planned_phases_completed') is not True or marker.get('queue_sha256')!=queue_hash or type(marker.get('queue_count')) is not int or marker['queue_count']!=len(ids) or marker.get('run_start_sha256')!=digest(start_raw) or marker.get('progress_sha256')!=digest(progress_raw) or marker.get('scheduler_sha256')!=start['scheduler_sha256']):raise ValueError('invalid_control_marker')
    if timestamp(marker.get('completed_at'))<timestamp(progress['updated_at']):raise ValueError('invalid_timestamp_order')
    if digest(bounded(root,p['scheduler'],2*1024*1024))!=start['scheduler_sha256']:raise ValueError('scheduler_code_changed')
    if bounded(root,p['control'],MAX_META)!=raw or bounded(root,p['start'],MAX_META)!=start_raw or bounded(root,p['progress'],MAX_META)!=progress_raw:raise ValueError('input_changed_during_verification')
    return marker


def finish_run(run_id,root=PROJECT_ROOT):
    """Coordinator: with scheduler and research locks, seal rights-aware inventory."""
    p=paths(root);control=verify_control(root);control_raw=bounded(root,p['control'],MAX_META)
    if control['run_id']!=run_id:raise ValueError('run_id_mismatch')
    if p['complete'].exists():raise ValueError('completion_already_exists')
    inv,_=inventory(root)
    if inv['queue_sha256']!=control['queue_sha256'] or inv['queue_count']!=control['queue_count']:raise ValueError('queue_binding_mismatch')
    completed=utc()
    if timestamp(completed)<timestamp(control['completed_at']):raise ValueError('invalid_timestamp_order')
    receipt={'schema':'eog-nemotron-run-complete/v1','run_id':run_id,'mode':'enrich','run_kind':'full',
             'final_state':'queue_exhausted','all_planned_phases_completed':True,**inv,
             'run_start_sha256':control['run_start_sha256'],'progress_sha256':control['progress_sha256'],
             'scheduler_sha256':control['scheduler_sha256'],'control_marker_sha256':digest(control_raw),'completed_at':completed}
    if verify_control(root)!=control or bounded(root,p['control'],MAX_META)!=control_raw or inventory(root)[0]!=inv:raise ValueError('input_changed_during_completion')
    atomic(root,p['complete'],receipt);return receipt


def verify_run(root=PROJECT_ROOT):
    """Under scheduler lock, validate exact start/progress/queue/inventory binding."""
    p=paths(root);control=verify_control(root);control_raw=bounded(root,p['control'],MAX_META)
    receipt_raw=bounded(root,p['complete'],MAX_META);receipt=parse(receipt_raw)
    start_raw=bounded(root,p['start'],MAX_META);start=parse(start_raw);check_start(start)
    if (not isinstance(receipt,dict) or receipt.get('schema')!='eog-nemotron-run-complete/v1' or
        receipt.get('run_id')!=start['run_id'] or receipt.get('mode')!='enrich' or receipt.get('run_kind')!='full' or
        receipt.get('final_state')!='queue_exhausted' or receipt.get('all_planned_phases_completed') is not True or
        receipt.get('run_start_sha256')!=digest(start_raw) or receipt.get('scheduler_sha256')!=start['scheduler_sha256'] or receipt.get('control_marker_sha256')!=digest(control_raw) or receipt.get('run_id')!=control['run_id']):raise ValueError('invalid_completion_receipt')
    inv,entries=inventory(root)
    if any(receipt.get(k)!=v or (k.endswith('_count') and type(receipt.get(k)) is not int) for k,v in inv.items()):raise ValueError('inventory_binding_mismatch')
    progress_raw=bounded(root,p['progress'],MAX_META);progress=parse(progress_raw);check_progress(progress,start,inv)
    if receipt.get('progress_sha256')!=digest(progress_raw):raise ValueError('progress_binding_mismatch')
    if timestamp(receipt.get('completed_at'))<timestamp(control['completed_at']):raise ValueError('invalid_timestamp_order')
    if digest(bounded(root,p['scheduler'],2*1024*1024))!=start['scheduler_sha256']:raise ValueError('scheduler_code_changed')
    if bounded(root,p['complete'],MAX_META)!=receipt_raw or bounded(root,p['start'],MAX_META)!=start_raw or bounded(root,p['progress'],MAX_META)!=progress_raw:raise ValueError('input_changed_during_verification')
    return receipt,entries
