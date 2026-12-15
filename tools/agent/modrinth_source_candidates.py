"""Build unmerged literal Modrinth findings from retained, verified captures.

This tool never calls a network service, a model, or the canonical merge command.
Run using run_bounded.py. Output is a project-local candidate, not research completion.
"""
from __future__ import annotations
import argparse, contextlib, hashlib, json, re, sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import mod_index
import modrinth_source_capture as capture
import nemotron_rights_prefilter as rights
import nemotron_rights_state_gate as state_gate
from nemotron_import_coordinator import require_project_path

RESEARCH=ROOT/'docs/research/research-findings.jsonl'
OUTPUT=ROOT/'.cache/agent/modrinth-source-findings/candidates'
MAX_RESEARCH=128*1024*1024
MAX_OUTPUT=256*1024
MAX_DEPS=100
SIDES=frozenset(('required','optional','unsupported','unknown'))
DEP_TYPES=frozenset(('required','optional','incompatible','embedded'))
SCOPE=('Unmerged candidate: literal provider metadata for this explicitly supplied project/release; '
       'not proof of artifact identity, selection, distribution rights, runtime behavior or compatibility.')

def sha(data): return hashlib.sha256(data).hexdigest()
def read(path,limit):
    require_project_path(path)
    if not path.is_file() or path.stat().st_size>limit: raise ValueError('missing_or_oversize_input')
    with path.open('rb') as source: data=source.read(limit+1)
    if len(data)>limit: raise ValueError('missing_or_oversize_input')
    return data

def current_row(rid):
    raw=read(RESEARCH,MAX_RESEARCH); rows=[]
    for line in raw.splitlines():
        if not line: raise ValueError('invalid_research')
        row=capture.parse(line)
        if not isinstance(row,dict): raise ValueError('invalid_research')
        if row.get('record_id')==rid: rows.append(row)
    if len(rows)!=1: raise ValueError('record_identity_unavailable')
    subject=mod_index.research_subjects().get(rid)
    if subject is None: raise ValueError('record_identity_unavailable')
    mod_index.validate_research(rows[0],subject)
    return rows[0],sha(raw),subject

def source_list_hashes():
    return {group:sha(read(ROOT/'docs/spec/csv'/mod_index.INPUTS[group],16*1024*1024))
            for group in ('manifest','excluded','reserve')}

def verified_stage(stage,state,identity,rid,pid,vid):
    stages=state.get('stages')
    if not isinstance(stages,dict) or not isinstance(stages.get(stage),dict): raise ValueError('missing_capture')
    item=stages[stage]; digest=item.get('sha256'); receipt_sha=item.get('receipt_sha256')
    if not isinstance(digest,str) or not capture.SHA.fullmatch(digest) or not isinstance(receipt_sha,str) or not capture.SHA.fullmatch(receipt_sha): raise ValueError('invalid_receipt')
    receipt_path=capture.CACHE/'receipts'/receipt_sha[:2]/(receipt_sha+'.json')
    receipt_raw=read(receipt_path,16384)
    receipt=capture.parse(receipt_raw)
    if sha(receipt_raw)!=receipt_sha or not isinstance(receipt,dict) or receipt!={k:v for k,v in item.items() if k!='receipt_sha256'}: raise ValueError('invalid_receipt')
    source_id=pid if stage=='project' else vid
    url='https://api.modrinth.com/v2/'+stage+'/'+source_id
    expected={'record_id':rid,'project_id':pid,'version_id':vid,'source_link':identity['source_link'],
              'policy_sha256':identity['policy'],'source_url':url,'lead_key':'modrinth:'+stage+':'+source_id,
              'scope':stage,'game_version':capture.GAME if stage=='version' else None,
              'loader':capture.LOADER if stage=='version' else None}
    if any(receipt.get(k)!=v for k,v in expected.items()): raise ValueError('receipt_identity_mismatch')
    mod_index._utc(receipt.get('observed_at'))
    raw=read(capture.CACHE/'objects'/digest[:2]/(digest+'.json'),capture.LIMIT)
    if sha(raw)!=digest or type(receipt.get('size_bytes')) is not int or receipt['size_bytes']!=len(raw): raise ValueError('capture_hash_mismatch')
    # Reparse and validate release identity/target scope independently at build time.
    capture.validate(raw,stage,pid,vid,identity['source_slug'])
    body=capture.parse(raw)
    if not isinstance(body,dict): raise ValueError('invalid_capture')
    return receipt,receipt_sha,body

def literal_observations(stage,body):
    """Return only validated structural values with precise source JSON pointers."""
    if stage=='project':
        out=[('/id',body['id'])]
        for field in ('client_side','server_side'):
            value=body.get(field)
            if isinstance(value,str) and value in SIDES: out.append(('/'+field,value))
        return out
    out=[('/id',body['id']),('/project_id',body['project_id'])]
    for key,target in (('game_versions',capture.GAME),('loaders',capture.LOADER)):
        values=body[key]
        if len(values)>4096: raise ValueError('too_many_scope_labels')
        out.append(('/'+key+'/'+str(values.index(target)),target))
    deps=body.get('dependencies',[])
    if not isinstance(deps,list) or len(deps)>MAX_DEPS: raise ValueError('invalid_dependencies')
    for i,dep in enumerate(deps):
        if not isinstance(dep,dict): raise ValueError('invalid_dependency')
        kind=dep.get('dependency_type')
        if kind not in DEP_TYPES: raise ValueError('invalid_dependency')
        values={'dependency_type':kind}
        for key in ('project_id','version_id'):
            value=dep.get(key)
            if value is not None:
                if not isinstance(value,str) or not capture.ID.fullmatch(value): raise ValueError('invalid_dependency')
                values[key]=value
        if len(values)==1: continue  # file-only dependency: no whitelisted ID to report
        for key,value in sorted(values.items()):
            out.append(('/dependencies/'+str(i)+'/'+key,value))
    return out


@contextlib.contextmanager
def guarded_record(rid):
    # Publisher and reader use the same short state gate. Research lock, if
    # already owned by a caller, must precede this gate; publisher takes no
    # research/scheduler lock under it.
    with state_gate.hold(wait=30):
        with rights.guarded_metadata(ROOT) as snapshot:
            status=snapshot['statuses'].get(rid)
            if status=='held': raise ValueError('rights_held')
            if status!='allowed': raise ValueError('rights_identity_unverified')
            keys=set(snapshot['project_candidates'].get(rid,[]))
            if len(keys)!=1: raise ValueError('candidate_project_ambiguous')
            key=next(iter(keys))
            if not key.startswith('modrinth:') or key in snapshot['held_keys']: raise ValueError('rights_held')
            rights.check_unchanged(ROOT,snapshot,rid)
            yield key
            rights.check_unchanged(ROOT,snapshot,rid)

@contextlib.contextmanager
def guarded_candidate(rid,pid):
    with guarded_record(rid) as key:
        if key!='modrinth:'+pid.lower(): raise ValueError('candidate_project_ambiguous')
        yield key

def verify_version_binding(state,identity,rid,pid,vid):
    # Do not read the version receipt or version response until an immutable
    # separately captured project-version index proves this exact binding.
    item=state.get('stages',{}).get('version_index')
    if not isinstance(item,dict): raise ValueError('candidate_version_unattested')
    digest=item.get('sha256'); receipt_sha=item.get('receipt_sha256')
    if not isinstance(digest,str) or not capture.SHA.fullmatch(digest) or not isinstance(receipt_sha,str) or not capture.SHA.fullmatch(receipt_sha): raise ValueError('invalid_receipt')
    receipt_raw=read(capture.CACHE/'receipts'/receipt_sha[:2]/(receipt_sha+'.json'),16384)
    receipt=capture.parse(receipt_raw)
    if sha(receipt_raw)!=receipt_sha or not isinstance(receipt,dict) or receipt!={k:v for k,v in item.items() if k!='receipt_sha256'}: raise ValueError('invalid_receipt')
    url='https://api.modrinth.com/v2/project/'+pid+'/version?game_versions=%5B%221.21.1%22%5D&loaders=%5B%22neoforge%22%5D'
    expected={'record_id':rid,'project_id':pid,'version_id':vid,'source_link':identity['source_link'],
              'policy_sha256':identity['policy'],'source_url':url,'lead_key':'modrinth:project_versions:'+pid,
              'scope':'version_index','game_version':capture.GAME,'loader':capture.LOADER}
    if any(receipt.get(k)!=v for k,v in expected.items()): raise ValueError('receipt_identity_mismatch')
    mod_index._utc(receipt.get('observed_at'))
    raw=read(capture.CACHE/'objects'/digest[:2]/(digest+'.json'),capture.LIMIT)
    if sha(raw)!=digest or type(receipt.get('size_bytes')) is not int or receipt['size_bytes']!=len(raw): raise ValueError('capture_hash_mismatch')
    capture.validate_version_index(raw,pid,vid)
    entries=capture.parse(raw)
    matches=[(i,value) for i,value in enumerate(entries) if isinstance(value,dict) and value.get('id')==vid]
    if len(matches)!=1: raise ValueError('candidate_version_unattested')
    index,body=matches[0]
    capture.validate(json.dumps(body,ensure_ascii=True,separators=(',',':')).encode('ascii'),'version',pid,vid,identity['source_slug'])
    return receipt,receipt_sha,body,index

def build(rid,pid,vid,version_source=None):
    if not capture.RID.fullmatch(rid) or not capture.ID.fullmatch(pid) or not capture.ID.fullmatch(vid): raise ValueError('invalid_id')
    if version_source not in (None,'version_index'): raise ValueError('invalid_version_source')
    with guarded_candidate(rid,pid):
        return _build_guarded(rid,pid,vid,version_source)

def _build_guarded(rid,pid,vid,version_source=None):
    if not capture.RID.fullmatch(rid) or not capture.ID.fullmatch(pid) or not capture.ID.fullmatch(vid): raise ValueError('invalid_id')
    identity=capture.identity(rid,pid)
    list_hashes=source_list_hashes()
    row,baseline,subject=current_row(rid)
    if any(row.get(k)!=identity.get(k) for k in ('record_id','name','research_list','source_link')): raise ValueError('record_identity_changed')
    if row['status']=='failed': raise ValueError('failed_requires_separate_review')
    state_path=capture.CACHE/'state'/(rid.replace(':','-')+'--'+pid+'--'+vid+'.json')
    state=capture.parse(read(state_path,65536))
    if not isinstance(state,dict) or state.get('identity')!=identity: raise ValueError('capture_identity_changed')
    candidate={k:row[k] for k in ('record_id','name','research_list','source_link','status')}
    if candidate['status']=='pending': candidate['status']='in_progress'
    candidate['attempts']=[]; candidate['findings']=[]
    for stage in ('project','version'):
        if capture.identity(rid,pid)!=identity: raise ValueError('capture_identity_changed')
        prefix='';source_stage=stage;scope=SCOPE
        if stage=='version':
            index_receipt,index_sha,index_body,index_number=verify_version_binding(state,identity,rid,pid,vid)
            if version_source=='version_index' or 'version' not in state.get('stages',{}):
                receipt,receipt_sha,body=index_receipt,index_sha,index_body
                source_stage='version_index';prefix='/'+str(index_number)
                scope=SCOPE+' Values are from the provider project-version list, not a direct version response.'
            else:
                receipt,receipt_sha,body=verified_stage(stage,state,identity,rid,pid,vid)
        else:
            receipt,receipt_sha,body=verified_stage(stage,state,identity,rid,pid,vid)
        aid='modrinth-capture-'+sha((source_stage+'\n'+receipt_sha).encode())[:24]
        candidate['attempts'].append({'attempt_id':aid,'method':'retained_modrinth_api_capture',
          'target':receipt['source_url'],'observed_at':receipt['observed_at'],'outcome':'success',
          'evidence':'Retained response SHA-256 '+receipt['sha256']+'; immutable capture receipt SHA-256 '+receipt_sha+'.'})
        for pointer,value in literal_observations(stage,body):
            # Values are whitelisted enums or provider IDs. No source prose is copied.
            finding={'attempt_id':aid,'field':'provider_literal_'+stage,'source_url':receipt['source_url'],
                     'observed_at':receipt['observed_at'],'scope':scope,
                     'summary':json.dumps({'source_sha256':receipt['sha256'],'receipt_sha256':receipt_sha,
                                           'json_pointer':prefix+pointer,'value':value},sort_keys=True,separators=(',',':'))}
            candidate['findings'].append(finding)
    mod_index.validate_research(candidate,subject)
    payload=(json.dumps(candidate,sort_keys=True,ensure_ascii=True,separators=(',',':'))+'\n').encode('ascii')
    if len(payload)>MAX_OUTPUT: raise ValueError('candidate_too_large')
    if capture.identity(rid,pid)!=identity or sha(read(RESEARCH,MAX_RESEARCH))!=baseline or source_list_hashes()!=list_hashes: raise ValueError('input_changed_during_build')
    return payload,baseline

def write_candidate(rid,pid,vid):
    identity=capture.identity(rid,pid)
    payload,baseline=build(rid,pid,vid)
    lists=source_list_hashes()
    require_project_path(OUTPUT)
    digest=sha(payload); target=OUTPUT/(rid.replace(':','-')+'--'+digest+'.jsonl')
    subject=mod_index.research_subjects().get(rid)
    if subject is None: raise ValueError('record_identity_unavailable')
    mod_index.validate_research(capture.parse(payload),subject)
    if capture.identity(rid,pid)!=identity or sha(read(RESEARCH,MAX_RESEARCH))!=baseline or source_list_hashes()!=lists: raise ValueError('input_changed_during_build')
    with guarded_candidate(rid,pid):
        if capture.identity(rid,pid)!=identity or sha(read(RESEARCH,MAX_RESEARCH))!=baseline or source_list_hashes()!=lists: raise ValueError('input_changed_during_build')
        require_project_path(target); capture.immutable(target,payload)
        manifest={'schema':'eog-modrinth-source-candidate/v1','record_id':rid,'project_id':pid,'version_id':vid,
              'candidate_sha256':digest,'research_baseline_sha256':baseline,'source_list_sha256':lists,
              'rights_policy_sha256':identity['policy'],'scope':'Unmerged candidate; source declarations only.'}
        if any(f.get('field')=='provider_literal_version' and f.get('scope','').endswith('Values are from the provider project-version list, not a direct version response.') for f in capture.parse(payload)['findings']):
            manifest['version_source']='version_index'
        raw=(json.dumps(manifest,sort_keys=True,ensure_ascii=True,separators=(',',':'))+'\n').encode('ascii')
        manifest_sha=sha(raw); sidecar=OUTPUT/(rid.replace(':','-')+'--'+digest+'--'+manifest_sha+'.json')
        require_project_path(sidecar); capture.immutable(sidecar,raw)
        return {'status':'candidate_only','record_id':rid,'research_baseline_sha256':baseline,
                'candidate_sha256':digest,'candidate':target.relative_to(ROOT).as_posix(),
                'manifest_sha256':manifest_sha,'manifest':sidecar.relative_to(ROOT).as_posix()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--record-id',required=True); p.add_argument('--project-id',required=True); p.add_argument('--version-id',required=True)
    a=p.parse_args()
    try: print(json.dumps(write_candidate(a.record_id,a.project_id,a.version_id),sort_keys=True)); return 0
    except (OSError,ValueError,TypeError,KeyError,TimeoutError) as exc:
        code=str(exc) if isinstance(exc,ValueError) and re.fullmatch('[a-z0-9_]{1,80}',str(exc)) else 'candidate_error'
        print(json.dumps({'status':'deferred','reason':code})); return 1
if __name__=='__main__': raise SystemExit(main())
