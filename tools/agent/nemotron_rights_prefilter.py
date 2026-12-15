"""Classify queued results before opening bytes using current known rights aliases.

This checks available local metadata, not hypothetical undiscovered aliases or a
legal permission determination. Callers must hold the scheduler lock, preserve
the snapshot guard, and defer ambiguous or source-less records.
"""
from __future__ import annotations
import contextlib,hashlib,json,os,re,stat
from pathlib import Path
from urllib.parse import urlsplit
import nemotron_terminal_receipt as terminal

RID=terminal.RID;SHA=terminal.HEX
ARTIFACT=re.compile(r'^((?:manifest|reserve|excluded)-[0-9]{6})--([0-9a-f]{64})\.(?:jar|json)$')
CAPTURE_STATE=re.compile(r'^((?:manifest|reserve|excluded)-[0-9]{6})--([A-Za-z0-9]{8})--([A-Za-z0-9]{8})\.json$')
MODRINTH_ID=re.compile(r'^/(?:data/|maven/maven/modrinth/|v2/project/)([A-Za-z0-9]{8})(?:/|$)')


def state_versions(directory):
    """Metadata-only versions detect same-name atomic replacement, even with restored times."""
    names=[];versions={}
    if not directory.exists():return names,versions
    with os.scandir(directory) as entries:
        for entry in entries:
            names.append(entry.name)
            if len(names)>10000:raise ValueError('capture_directory_too_large')
            if not CAPTURE_STATE.fullmatch(entry.name):continue
            info=os.stat(entry.path,follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or bool(getattr(info,'st_file_attributes',0)&0x400):raise ValueError('unsafe_capture_state')
            if os.name=='nt' and not info.st_ino:raise ValueError('capture_state_identity_unavailable')
            versions[entry.name]=(info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns)
    return names,versions


def jsonl(raw):
    out=[]
    for line in raw.splitlines():
        if not line.strip():continue
        value=terminal.parse(line)
        if not isinstance(value,dict):raise ValueError('invalid_rights_metadata')
        out.append(value)
        if len(out)>10000:raise ValueError('rights_metadata_too_large')
    return out


def source_key(url):
    if not isinstance(url,str) or len(url)>2048:return None
    try:
        p=urlsplit(url)
        if p.scheme!='https' or p.username or p.password or p.port not in (None,443):return None
        parts=p.path.strip('/').split('/')
        if p.hostname=='github.com' and len(parts)>=2 and all(re.fullmatch('[A-Za-z0-9_.-]{1,100}',x) for x in parts[:2]):return 'github:'+parts[0].lower()+'/'+parts[1].lower().removesuffix('.git')
        if p.hostname in ('curseforge.com','www.curseforge.com') and len(parts)>=3 and parts[:2]==['minecraft','mc-mods'] and re.fullmatch('[A-Za-z0-9_-]{2,100}',parts[2]):return 'curseforge:'+parts[2].lower()
        if p.hostname in ('curseforge.com','www.curseforge.com') and len(parts)>=4 and parts[:3]==['api','v1','mods'] and parts[3].isdigit():return 'curseforge-id:'+parts[3]
        if p.hostname=='modrinth.com' and len(parts)>=2 and parts[0] in ('mod','datapack','resourcepack','shader','plugin') and re.fullmatch('[A-Za-z0-9_.-]{3,64}',parts[1]):return 'modrinth:'+parts[1].lower()
        if p.hostname in ('api.modrinth.com','cdn.modrinth.com'):
            match=MODRINTH_ID.match(p.path)
            if match:
                # Project endpoints also accept slugs; eight characters alone
                # do not prove that this path component is a project ID.
                prefix='modrinth-ambiguous:' if p.path.startswith('/v2/project/') else 'modrinth:'
                return prefix+match.group(1).lower()
    except ValueError:pass
    return None


def metadata(root=terminal.PROJECT_ROOT):
    root=Path(root);docs=root/'docs/research';run=root/'.cache/agent/nemotron-research'
    files={'policy':(docs/'artifact-rights-hold.json',1024*1024),'catalog':(docs/'artifact-catalog.jsonl',64*1024*1024),
           'backlog':(docs/'artifact-acquisition-backlog.jsonl',32*1024*1024),'research':(docs/'research-findings.jsonl',128*1024*1024),
           'queue':(run/'enrich-queue.json',terminal.MAX_QUEUE)}
    raw={k:terminal.bounded(root,p,n) for k,(p,n) in files.items()}
    policy=terminal.parse(raw['policy']);queue=terminal.parse(raw['queue']);catalog=jsonl(raw['catalog'])+jsonl(raw['backlog']);research=jsonl(raw['research'])
    if not isinstance(policy,dict) or policy.get('schema')!='eog-artifact-rights-hold/v1' or not isinstance(policy.get('record_ids'),list) or not isinstance(policy.get('sha256'),list) or not isinstance(policy.get('sources'),list):raise ValueError('invalid_rights_policy')
    held=set(policy['record_ids']);hashes=set(policy['sha256'])
    if len(held)!=len(policy['record_ids']) or len(hashes)!=len(policy['sha256']) or not isinstance(policy.get('reason'),str) or not policy['reason'].strip() or any(not isinstance(x,str) or not RID.fullmatch(x) for x in held) or any(not isinstance(x,str) or not SHA.fullmatch(x) for x in hashes) or any(not isinstance(x,str) for x in policy['sources']):raise ValueError('invalid_rights_policy')
    if not isinstance(queue,dict) or not isinstance(queue.get('records'),list) or not 1<=len(queue['records'])<=10000:raise ValueError('invalid_queue')
    record_map={}
    for row in research:
        rid=row.get('record_id')
        if not isinstance(rid,str) or not RID.fullmatch(rid) or rid in record_map:raise ValueError('invalid_research_identity')
        record_map[rid]=row
    candidate_hashes={};candidate_keys={};project_ids={}
    for c in catalog:
        rid=c.get('record_id');digest=c.get('sha256')
        if not isinstance(rid,str) or not RID.fullmatch(rid):raise ValueError('invalid_catalog_identity')
        if digest is not None and (not isinstance(digest,str) or not SHA.fullmatch(digest)):raise ValueError('invalid_catalog_hash')
        if rid in held and not digest:raise ValueError('held_candidate_missing_hash')
        if digest:candidate_hashes.setdefault(rid,set()).add(digest)
        key=source_key(c.get('source_url'))
        if key:
            candidate_keys.setdefault(rid,set()).add(key)
            if key.startswith('modrinth:'):project_ids.setdefault(rid,set()).add(key)
    artifact_dir=terminal.safe(root,root/'.cache/mod-research/artifacts');artifact_names=[]
    if artifact_dir.exists():
        if not artifact_dir.is_dir():raise ValueError('invalid_artifact_directory')
        count=0
        with os.scandir(artifact_dir) as entries:
            for entry in entries:
                count+=1
                if count>10000:raise ValueError('artifact_directory_too_large')
                artifact_names.append(entry.name)
                match=ARTIFACT.fullmatch(entry.name)
                if match:
                    rid=match.group(1).replace('-',':',1);candidate_hashes.setdefault(rid,set()).add(match.group(2))
    capture_root=terminal.safe(root,root/'.cache/mod-research/source-captures/modrinth')
    state_dir=terminal.safe(root,capture_root/'state');state_names=[];state_by_record={};versions={}
    if state_dir.exists():
        if not state_dir.is_dir():raise ValueError('invalid_capture_directory')
        state_names,versions=state_versions(state_dir)
        for name in state_names:
            match=CAPTURE_STATE.fullmatch(name)
            if match:
                rid=match.group(1).replace('-',':',1);state_by_record.setdefault(rid,[]).append((name,match.group(2),match.group(3)))
    def related_keys(row):
        urls=[]
        for finding in row.get('findings',[]):
            if isinstance(finding,dict):urls.append(finding.get('source_url'))
        return {key for url in urls if (key:=source_key(url))}
    def identity_keys(rid):
        row=record_map.get(rid,{})
        primary=source_key(row.get('source_link'))
        return candidate_keys.get(rid,set())|({primary} if primary else set())
    if any(source_key(u) is None for u in policy['sources']):raise ValueError('unrecognized_held_source')
    held_keys={source_key(u) for u in policy['sources']}
    # Existing creator/provider findings can resolve held slugs without opening
    # held result, JAR, or captured source bytes.
    held_attested_ids={}
    for rid in held:
        row=record_map.get(rid,{});source=source_key(row.get('source_link'))
        if not source or not source.startswith('modrinth:'):continue
        slug=source.split(':',1)[1]
        expected='https://api.modrinth.com/v2/project/'+slug+'/version?'
        ids=set()
        for finding in row.get('findings',[]):
            if not isinstance(finding,dict) or finding.get('field')!='provider_excluded_candidate_metadata' or not str(finding.get('source_url','')).startswith(expected):continue
            ids.update(re.findall(r'\bproject ID ([A-Za-z0-9]{8})\b',str(finding.get('summary',''))))
        if len(ids)==1:held_attested_ids[rid]={'modrinth:'+next(iter(ids)).lower()}
    # Joint fixed point: identity-source aliases can introduce new held hashes,
    # and hash aliases can in turn introduce new identity-source aliases.
    while True:
        old=(len(held),len(hashes),len(held_keys))
        for rid in held:
            hashes.update(candidate_hashes.get(rid,set()));held_keys.update(identity_keys(rid))
            held_keys.update(held_attested_ids.get(rid,set()))
            held_keys.update('modrinth:'+pid.lower() for _,pid,_ in state_by_record.get(rid,[]))
        held.update(rid for rid,values in candidate_hashes.items() if values.intersection(hashes))
        held.update(rid for rid in record_map if identity_keys(rid).intersection(held_keys))
        held.update(rid for rid,states in state_by_record.items()
                    if any('modrinth:'+pid.lower() in held_keys for _,pid,_ in states))
        if old==(len(held),len(hashes),len(held_keys)):break
    unresolved_held_project=False
    for rid in held:
        row=record_map.get(rid,{});key=source_key(row.get('source_link'))
        if key and key.startswith('modrinth:'):
            # A source slug alone or a speculative state filename is not a
            # provider ID; exact catalog/hash aliases or a scoped provider
            # finding must identify one unambiguously.
            ids=project_ids.get(rid,set())|held_attested_ids.get(rid,set())
            related_hashes=candidate_hashes.get(rid,set())
            for other,other_hashes in candidate_hashes.items():
                if related_hashes.intersection(other_hashes):ids=ids|project_ids.get(other,set())
            if len(ids)!=1:unresolved_held_project=True
    statuses={};scopes={};seen=set();receipt_files={};capture_files={};capture_files_by_record={};project_candidates={}
    for q in queue['records']:
        rid=q.get('record_id') if isinstance(q,dict) else None
        if not isinstance(rid,str) or not RID.fullmatch(rid) or rid in seen:raise ValueError('invalid_queue_identity')
        seen.add(rid);row=record_map.get(rid)
        if not isinstance(row,dict):statuses[rid]='unverified';scopes[rid]='missing_identity';continue
        if rid in held:statuses[rid]='held';scopes[rid]='known_held_alias';continue
        source=q.get('source_link');identity_ok=(isinstance(source,str) and source==row.get('source_link') and q.get('research_list')==row.get('research_list') and q.get('name')==str(row.get('name',''))[:200])
        key=source_key(source);provider_ids=project_ids.get(rid,set());project_candidates[rid]=sorted(provider_ids)
        if not identity_ok or related_keys(row).intersection(held_keys) or len(provider_ids)>1:
            statuses[rid]='unverified';scopes[rid]='ambiguous_identity_or_related_held_source';continue
        if key is not None:
            if key.startswith('modrinth:'):
                if unresolved_held_project:statuses[rid]='unverified';scopes[rid]='held_project_mapping_unresolved';continue
                discovered=set()
                state_candidates=state_by_record.get(rid,[])
                if len(state_candidates)>20:statuses[rid]='unverified';scopes[rid]='ambiguous_identity_or_related_held_source';continue
                if any('modrinth:'+pid.lower() in held_keys for _,pid,_ in state_candidates):statuses[rid]='held';scopes[rid]='known_held_alias';continue
                if provider_ids:
                    state_ids={'modrinth:'+pid.lower() for _,pid,_ in state_candidates}
                    if state_ids and not state_ids.issubset(provider_ids):statuses[rid]='unverified';scopes[rid]='ambiguous_identity_or_related_held_source'
                    else:statuses[rid]='allowed';scopes[rid]='original_source'
                    continue
                for name,pid,vid in sorted(state_candidates):
                    try:
                        state_path=state_dir/name;state_raw=terminal.bounded(root,state_path,65536);state=terminal.parse(state_raw)
                        identity=state.get('identity') if isinstance(state,dict) else None
                        stage=state.get('stages',{}).get('project') if isinstance(state,dict) and isinstance(state.get('stages'),dict) else None
                        if not isinstance(identity,dict) or any(identity.get(k)!=row.get(k) for k in ('record_id','name','research_list','source_link')) or not isinstance(stage,dict):continue
                        if identity.get('source_slug')!=key.split(':',1)[1] or not isinstance(identity.get('policy'),str) or not SHA.fullmatch(identity['policy']):continue
                        content_sha=stage.get('sha256');receipt_sha=stage.get('receipt_sha256')
                        if not isinstance(content_sha,str) or not SHA.fullmatch(content_sha) or not isinstance(receipt_sha,str) or not SHA.fullmatch(receipt_sha):continue
                        receipt_path=capture_root/'receipts'/receipt_sha[:2]/(receipt_sha+'.json');receipt_raw=terminal.bounded(root,receipt_path,16384)
                        receipt=terminal.parse(receipt_raw)
                        if hashlib.sha256(receipt_raw).hexdigest()!=receipt_sha or receipt!={k:v for k,v in stage.items() if k!='receipt_sha256'}:continue
                        expected={'record_id':rid,'project_id':pid,'version_id':vid,'source_link':source,'source_url':'https://api.modrinth.com/v2/project/'+pid,'lead_key':'modrinth:project:'+pid,'scope':'project','game_version':None,'loader':None,'policy_sha256':identity['policy']}
                        if any(stage.get(k)!=v for k,v in expected.items()):continue
                        terminal.timestamp(stage.get('observed_at'))
                        object_path=capture_root/'objects'/content_sha[:2]/(content_sha+'.json');object_raw=terminal.bounded(root,object_path,4*1024*1024)
                        body=terminal.parse(object_raw)
                        if hashlib.sha256(object_raw).hexdigest()!=content_sha or type(stage.get('size_bytes')) is not int or stage['size_bytes']!=len(object_raw) or not isinstance(body,dict) or body.get('id')!=pid or not isinstance(body.get('slug'),str) or key not in ('modrinth:'+body['slug'].lower(),'modrinth:'+pid.lower()):continue
                        discovered.add('modrinth:'+pid.lower())
                        for path,raw_value in ((state_path,state_raw),(receipt_path,receipt_raw),(object_path,object_raw)):
                            value=hashlib.sha256(raw_value).hexdigest();capture_files[str(path)]=value
                            capture_files_by_record.setdefault(rid,{})[str(path)]=value
                    except (OSError,ValueError,TypeError,KeyError):continue
                provider_ids=provider_ids|discovered;project_candidates[rid]=sorted(provider_ids)
                if len(provider_ids)!=1:statuses[rid]='unverified';scopes[rid]='unmapped_modrinth_project' if not provider_ids else 'ambiguous_identity_or_related_held_source'
                else:statuses[rid]='allowed';scopes[rid]='original_source'
            else:statuses[rid]='allowed';scopes[rid]='original_source'
            continue
        # An unlinked row may still permit a narrowly scoped read when a
        # canonical receipt is independently linked by an existing finding.
        candidates=[];matching_keys=set()
        for digest in sorted(candidate_hashes.get(rid,set())):
            if digest in hashes:continue
            path=artifact_dir/(rid.replace(':','-')+'--'+digest+'.json')
            if not path.exists():continue
            try:
                receipt_raw=terminal.bounded(root,path,128*1024);receipt=terminal.parse(receipt_raw)
                if not isinstance(receipt,dict) or receipt.get('record_id')!=rid or receipt.get('name')!=row.get('name') or receipt.get('sha256')!=digest:continue
                url=receipt.get('source_url');candidate_key=source_key(url)
                linked=any(isinstance(f,dict) and f.get('source_url')==url and digest in str(f.get('summary','')) for f in row.get('findings',[]))
                expected='.cache/mod-research/artifacts/'+rid.replace(':','-')+'--'+digest+'.jar'
                jar=terminal.safe(root,root/expected)
                if not linked or not candidate_key or candidate_key in held_keys or receipt.get('path')!=expected or not jar.is_file() or jar.stat().st_size>512*1024*1024:continue
                if unresolved_held_project and candidate_key.startswith(('modrinth:','modrinth-ambiguous:')):continue
                matching_keys.add(candidate_key);candidates.append((str(path),hashlib.sha256(receipt_raw).hexdigest()))
            except (OSError,ValueError,TypeError):continue
        if candidates and len(matching_keys)==1:
            statuses[rid]='allowed';scopes[rid]='source_linked_candidate_only';receipt_files.update(candidates)
        else:statuses[rid]='unverified';scopes[rid]='unlinked_or_ambiguous_candidate'
    binding={'policy_sha256':hashlib.sha256(raw['policy']).hexdigest(),
             'statuses_sha256':hashlib.sha256(json.dumps({'statuses':statuses,'scopes':scopes,'project_candidates':project_candidates,'held_keys':sorted(held_keys),'unresolved_held_project':unresolved_held_project},sort_keys=True,separators=(',',':')).encode('ascii')).hexdigest()}
    # Stat tokens permit inexpensive change detection between per-result reads;
    # callers recompute all metadata and statuses after the scan as well.
    tokens={k:(terminal.safe(root,p).stat().st_size,terminal.safe(root,p).stat().st_mtime_ns) for k,(p,_) in files.items()}
    file_paths={k:str(p) for k,(p,_) in files.items()}
    file_paths['artifact_directory']=str(artifact_dir);file_paths['capture_state_directory']=str(state_dir)
    if artifact_dir.exists():
        st=artifact_dir.stat();tokens['artifact_directory']=(st.st_size,st.st_mtime_ns)
    else:tokens['artifact_directory']=None
    if state_dir.exists():
        st=state_dir.stat();tokens['capture_state_directory']=(st.st_size,st.st_mtime_ns)
    else:tokens['capture_state_directory']=None
    return {'binding':binding,'statuses':statuses,'scopes':scopes,'project_candidates':project_candidates,'held_keys':sorted(held_keys),'unresolved_held_project':unresolved_held_project,'tokens':tokens,'files':file_paths,'receipt_files':receipt_files,'capture_files':capture_files,'capture_files_by_record':capture_files_by_record,
            'content_sha256':{key:hashlib.sha256(value).hexdigest() for key,value in raw.items()},
            'file_limits':{key:limit for key,(_,limit) in files.items()},
            'artifact_names_sha256':hashlib.sha256(json.dumps(sorted(artifact_names),ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest(),
            'capture_names_sha256':hashlib.sha256(json.dumps(sorted(state_names),ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest(),
            'capture_names_by_record':{rid:sorted(name for name,_,_ in values) for rid,values in state_by_record.items()},'held_record_ids':sorted(held),'capture_state_versions':versions}


class _WindowsGuard:
    def __init__(self):
        import ctypes
        self.ctypes=ctypes;self.kernel=ctypes.WinDLL('kernel32',use_last_error=True);self.handles=[];self.active=True
        self.kernel.CreateFileW.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p]
        self.kernel.CreateFileW.restype=ctypes.c_void_p;self.kernel.CloseHandle.argtypes=[ctypes.c_void_p]
    def add(self,path):
        # Share read only: Windows refuses concurrent write/delete/replace opens.
        handle=self.kernel.CreateFileW(str(path),0x80000000,0x1,None,3,0x00200000,None)
        if handle==self.ctypes.c_void_p(-1).value:raise ValueError('rights_inputs_busy')
        self.handles.append(handle)
    def close(self):
        self.active=False
        for handle in reversed(self.handles):self.kernel.CloseHandle(handle)
        self.handles.clear()


@contextlib.contextmanager
def guarded_metadata(root=terminal.PROJECT_ROOT):
    """Freeze metadata files on Windows; other platforms use full per-read hashes."""
    root=Path(root)
    if os.name!='nt':
        yield metadata(root);return
    guard=_WindowsGuard()
    try:
        docs=root/'docs/research';run=root/'.cache/agent/nemotron-research'
        for path in (docs/'artifact-rights-hold.json',docs/'artifact-catalog.jsonl',docs/'artifact-acquisition-backlog.jsonl',docs/'research-findings.jsonl',run/'enrich-queue.json'):
            terminal.safe(root,path);guard.add(path);terminal.safe(root,path)
        first=metadata(root)
        state_dir=Path(first['files']['capture_state_directory'])
        for path in sorted(set(first['receipt_files'])|set(first['capture_files'])):
            # Capture state is mutable and can be replaced by the producer;
            # hash it per relevant record instead of locking its live writer.
            if Path(path).parent==state_dir:continue
            terminal.safe(root,Path(path));guard.add(Path(path));terminal.safe(root,Path(path))
        snapshot=metadata(root)
        if (first['binding']!=snapshot['binding'] or first['content_sha256']!=snapshot['content_sha256'] or
            first['receipt_files']!=snapshot['receipt_files'] or first['capture_files']!=snapshot['capture_files'] or first['artifact_names_sha256']!=snapshot['artifact_names_sha256'] or first['capture_state_versions']!=snapshot['capture_state_versions']):raise ValueError('rights_inputs_changed')
        snapshot['_guard']=guard
        yield snapshot
    finally:guard.close()


def check_unchanged(root,snapshot,rid=None):
    for key,path in snapshot['files'].items():
        p=terminal.safe(root,Path(path));expected=snapshot['tokens'][key]
        if expected is None:
            if p.exists():raise ValueError('rights_inputs_changed')
            continue
        st=p.stat()
        if (st.st_size,st.st_mtime_ns)!=tuple(expected):raise ValueError('rights_inputs_changed')
    # Hash all identity/alias inputs before every allowed result read. This also
    # rejects same-size, restored-mtime replacements rather than trusting stats.
    guard=snapshot.get('_guard')
    if not isinstance(guard,_WindowsGuard) or not guard.active:
        for key,expected in snapshot['content_sha256'].items():
            raw=terminal.bounded(root,Path(snapshot['files'][key]),snapshot['file_limits'][key])
            if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('rights_inputs_changed')
        for path,expected in snapshot['receipt_files'].items():
            if hashlib.sha256(terminal.bounded(root,Path(path),128*1024)).hexdigest()!=expected:raise ValueError('rights_inputs_changed')
        for path,expected in snapshot['capture_files'].items():
            if hashlib.sha256(terminal.bounded(root,Path(path),4*1024*1024)).hexdigest()!=expected:raise ValueError('rights_inputs_changed')
    else:
        state_dir=Path(snapshot['files']['capture_state_directory'])
        relevant=snapshot['capture_files'] if rid is None else snapshot['capture_files_by_record'].get(rid,{})
        for path,expected in relevant.items():
            if Path(path).parent==state_dir and hashlib.sha256(terminal.bounded(root,Path(path),65536)).hexdigest()!=expected:raise ValueError('rights_inputs_changed')
    directory=Path(snapshot['files']['artifact_directory']);names=[]
    if directory.exists():
        with os.scandir(terminal.safe(root,directory)) as entries:
            for entry in entries:
                names.append(entry.name)
                if len(names)>10000:raise ValueError('artifact_directory_too_large')
    digest=hashlib.sha256(json.dumps(sorted(names),ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest()
    if digest!=snapshot['artifact_names_sha256']:raise ValueError('rights_inputs_changed')
    directory=terminal.safe(root,Path(snapshot['files']['capture_state_directory']))
    names,versions=state_versions(directory)
    # Any new third-party state can connect a held project to the current
    # record through a later hash/source closure. Compare the complete set,
    # even when the protected read concerns only one record.
    digest=hashlib.sha256(json.dumps(sorted(names),ensure_ascii=True,separators=(',',':')).encode('ascii')).hexdigest()
    if digest!=snapshot['capture_names_sha256'] or versions!=snapshot['capture_state_versions']:raise ValueError('rights_inputs_changed')
