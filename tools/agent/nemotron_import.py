"""Build a deterministic, unmerged candidate batch from validated static audits.

Only literal archive metadata and counts are included. Model output, fetched
source excerpts and dynamic/runtime compatibility claims are never imported.
"""
from __future__ import annotations
import argparse, contextlib, hashlib, io, json, os, re, subprocess, sys, tempfile, threading, time, zipfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import artifact_rights
import mod_index
import jar_audit

RESULTS=ROOT/'.cache/agent/nemotron-research/enriched-results'
OUTPUT=ROOT/'.cache/agent/nemotron-research/import-batches'
RESEARCH=ROOT/'docs/research/research-findings.jsonl'
ARTIFACTS=ROOT/'.cache/mod-research/artifacts'
AUDITS=ROOT/'.cache/agent/nemotron-evidence/audits'
INSPECTIONS=ROOT/'docs/research/inspections'
MAX_RESULT=8*1024*1024
MAX_REPORT=64*1024*1024
MAX_JAR=512*1024*1024
RID=re.compile(r'^(manifest|reserve|excluded):[0-9]{6}$')
SHA=re.compile(r'^[0-9a-f]{64}$')
IMMUTABLE_SNAPSHOT_ENFORCED=True

def digest(data): return hashlib.sha256(data).hexdigest()
def file_sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def strict_json(data): return json.loads(data,object_pairs_hook=mod_index._no_duplicate_keys)
def bounded_read(path,limit):
    with path.open('rb') as f: data=f.read(limit+1)
    if len(data)>limit: raise ValueError('input exceeds read limit')
    return data
def safe_file(value,bases,max_bytes):
    if not isinstance(value,str) or not value: raise ValueError('missing project-local path')
    raw=ROOT/value
    if raw.is_symlink(): raise ValueError('symlink input')
    path=raw.resolve()
    if not any(path.is_relative_to(base.resolve()) for base in bases) or not path.is_file() or path.stat().st_size>max_bytes:
        raise ValueError('unsafe or oversized input')
    return path

STRUCTURAL_TOKEN=re.compile(r'^[A-Za-z0-9_.$:+/@*<>=!~^|,(){}\[\] -]{1,256}$')
STRUCTURAL_KEY=re.compile(r'^[A-Za-z0-9_.$:+/@-]{1,160}$')
PROSE_KEYS=frozenset(('reason','description','comment','summary','message','authors','credits','contact','name'))
MACHINE_KEYS=frozenset(('modId','mod_id','id','type','side','environment','ordering','mandatory','required',
                        'version','versionRange','version_range','versions','unless','load_type','unless_exists'))

def _version_expression(value):
    # Preserve common whitespace-separated semver constraints without accepting prose.
    atom=r'[<>=!~^]*[vV]?[0-9*][A-Za-z0-9._+*\-]*'
    if re.fullmatch(atom+r'(?:\s+'+atom+r')+',value): return True
    bound=r'[vV]?[0-9*][A-Za-z0-9._+*\-]*'
    return bool(re.fullmatch(r'[\[(]\s*(?:'+bound+r')?\s*,\s*(?:'+bound+r')?\s*[\])]',value))

def _dependency_tree(value,omissions,depth=0,key=''):
    """Keep all dependency containers, owner keys and order; suppress prose leaves."""
    if depth>12: raise ValueError('dependency nesting exceeds import bound')
    if isinstance(value,dict):
        if len(value)>256: raise ValueError('dependency object exceeds import bound')
        result={}
        for name,child in value.items():
            if not isinstance(name,str) or not STRUCTURAL_KEY.fullmatch(name):
                raise ValueError('dependency key exceeds structural import bound')
            result[name]=_dependency_tree(child,omissions,depth+1,name)
        return result
    if isinstance(value,list):
        if len(value)>256: raise ValueError('dependency list exceeds import bound')
        return [_dependency_tree(child,omissions,depth+1,key) for child in value]
    if value is None or type(value) in (bool,int,float): return value
    if isinstance(value,str):
        if key.lower() in PROSE_KEYS:
            omissions.add('prose-valued dependency fields omitted; original shape retained with markers')
            return '[omitted free text]'
        if len(value)>256: raise ValueError('dependency value exceeds import bound')
        structural_space=_version_expression(value)
        if not STRUCTURAL_TOKEN.fullmatch(value) or (' ' in value and not structural_space):
            omissions.add('non-structural dependency string values omitted; original shape retained with markers')
            return '[omitted non-structural text]'
        return value
    raise ValueError('unsupported dependency value')

def _identity_scalar(value,key):
    if type(value) in (bool,int,float): return value
    if isinstance(value,str) and STRUCTURAL_TOKEN.fullmatch(value):
        if ' ' not in value or (key in ('version','loaderVersion') and _version_expression(value)):
            return value
    raise ValueError('identity value exceeds structural import bound')

def _select_descriptor(value,omissions):
    if not isinstance(value,dict): raise ValueError('invalid descriptor')
    selected={}
    for key in ('modLoader','loaderVersion','id','version','environment','side'):
        if key in value: selected[key]=_identity_scalar(value[key],key)
    if 'mods' in value:
        if not isinstance(value['mods'],list) or len(value['mods'])>256: raise ValueError('invalid mods list')
        selected['mods']=[]
        for item in value['mods']:
            if not isinstance(item,dict): raise ValueError('invalid mod identity')
            selected['mods'].append({k:_identity_scalar(item[k],k) for k in ('modId','mod_id','id','version','side','environment','displayTest') if k in item})
    for key in ('dependencies','depends','breaks','conflicts','recommends','suggests','provides'):
        if key in value: selected[key]=_dependency_tree(value[key],omissions,key=key)
    if 'quilt_loader' in value:
        if not isinstance(value['quilt_loader'],dict): raise ValueError('invalid quilt loader')
        selected['quilt_loader']=_select_descriptor(value['quilt_loader'],omissions)
    return selected

COUNT_NAMES=frozenset(('asset_files','data_files','class_files','mixin_config_files','mixin_configs_skipped_due_to_limits'))
DATA_CATEGORY=re.compile(r'^[a-z0-9_][a-z0-9_.-]{0,63}$')

def _valid_count_name(name):
    if name in COUNT_NAMES: return True
    if name.startswith('bytecode_classes:'): return name[len('bytecode_classes:'):] in jar_audit.SIGNALS
    if name.startswith('data_category:'): return bool(DATA_CATEGORY.fullmatch(name[len('data_category:'):]))
    return False

def receipt_scope_tags(scope):
    """Return conservative caution tags and a digest; never return untrusted scope prose."""
    if not isinstance(scope,str) or not scope.strip(): return ['scope_unknown'],None
    text=scope.casefold(); tags=[]
    for name,pattern in (('historical',r'\bhistor(?:ic|ical)\b|\bolder release\b|\blegacy\b'),
                         ('related',r'\brelated\b|\bfork\b'),
                         ('component',r'\bcomponent\b|\bwrapper\b'),
                         ('identity_unresolved',r'\bidentity\b.{0,80}\b(?:unresolved|unverified|unknown|unproven|uncertain)\b'),
                         ('not_target_version',r'\bnot\s+(?:a\s+)?(?:target|1\.21\.1)\b')):
        if re.search(pattern,text): tags.append(name)
    if not tags: tags.append('no_caution_tag_detected')
    return tags,digest(scope.encode('utf-8'))

def literal_metadata(audit):
    metadata=audit.get('loader_metadata',{})
    if not isinstance(metadata,dict): raise ValueError('invalid loader metadata')
    # Descriptors and third-party metadata are data. Do not copy free-form text.
    omissions={'MANIFEST.MF, mod descriptions and non-structural descriptor fields omitted'}
    selected={}
    for name in ('META-INF/neoforge.mods.toml','META-INF/mods.toml','fabric.mod.json','quilt.mod.json'):
        if name in metadata: selected[name]=_select_descriptor(metadata[name],omissions)
    if len(json.dumps(selected,sort_keys=True,ensure_ascii=True))>30000: raise ValueError('structured loader metadata exceeds import bound')
    counts=audit.get('counts',{}); scan=audit.get('class_scan',{})
    if not isinstance(counts,dict) or not isinstance(scan,dict): raise ValueError('invalid audit counts')
    if len(counts)>256 or len(scan)>32 or len(json.dumps(scan,ensure_ascii=True))>4000: raise ValueError('audit counts exceed import bound')
    for k,v in counts.items():
        if not isinstance(k,str) or not _valid_count_name(k) or type(v) is not int or v<0: raise ValueError('invalid audit count')
    allowed_scan=('attempted','scanned','skipped_due_to_limits','max_classes','class_bytes_attempted','max_class_bytes')
    if any(k not in allowed_scan and k!='order' for k in scan): omissions.add('noncanonical class-scan fields omitted')
    if 'order' in scan and scan['order']!='lexicographic archive path': omissions.add('unrecognized class-scan order omitted')
    safe_scan={}
    for key in allowed_scan:
        if key in scan:
            if type(scan[key]) is not int or scan[key]<0: raise ValueError('invalid class scan count')
            safe_scan[key]=scan[key]
    if scan.get('order')=='lexicographic archive path': safe_scan['order']=scan['order']
    return {'loader_metadata':selected,'counts':counts,'class_scan':safe_scan,'omissions':sorted(omissions)}

def _snapshot_self_check_worker():
    """Exercise an actual file swap after immutable snapshot creation."""
    import importlib.util
    import nemotron_rights_state_gate as state
    import nemotron_rights_prefilter as rights
    snapshot_path=Path(__file__).with_name('snapshot_jar_audit.py')
    spec=importlib.util.spec_from_file_location('eog_self_check_snapshot',snapshot_path)
    snapshot_audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(snapshot_audit)
    snapshot_audit.ROOT=ROOT
    snapshot_audit.CACHE=ROOT/'.cache/mod-research/artifacts'
    def fixture(mod_id):
        output=io.BytesIO()
        with zipfile.ZipFile(output,'w') as archive:
            archive.writestr('META-INF/neoforge.mods.toml',
                'modLoader="javafml"\n[[mods]]\nmodId="'+mod_id+'"\nversion="1"\n')
        return output.getvalue()
    first,second=fixture('first'),fixture('second')
    expected=digest(first)
    # Use a currently allowed existing record; fake bytes remain confined to a
    # temporary directory and cannot overwrite a real candidate.
    with state.hold(wait=30), rights.guarded_metadata(root=ROOT) as gate:
        allowed=sorted(rid for rid,status in gate['statuses'].items() if status=='allowed')
        if not allowed: raise ValueError('No allowed identity for snapshot self-check')
        record_id=allowed[0]
    snapshot_audit.CACHE.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='snapshot-self-check-',dir=snapshot_audit.CACHE) as directory:
        path=Path(directory)/(record_id.replace(':','-')+'--'+expected+'.jar')
        path.write_bytes(first)
        original=snapshot_audit.snapshot
        def swap(*args,**kwargs):
            data,real_path=original(*args,**kwargs)
            replacement=Path(directory)/'replacement.tmp'
            replacement.write_bytes(second)
            os.replace(replacement,path)
            return data,real_path
        snapshot_audit.snapshot=swap
        try:
            result=snapshot_audit.inspect(str(path),record_id,expected,'https://example.invalid/fixture.jar',1)
        finally:
            snapshot_audit.snapshot=original
        if result['loader_metadata']['META-INF/neoforge.mods.toml']['mods'][0]['modId']!='first':
            raise ValueError('snapshot was affected by replacement')
        try:
            original(str(path),record_id,expected)
        except ValueError as exc:
            if 'hash mismatch' not in str(exc): raise
        else:
            raise ValueError('replacement was not rejected')

def snapshot_safety_self_check():
    """Fail closed unless the bounded child validates a real post-snapshot path swap."""
    try:
        result=subprocess.run([sys.executable,str(Path(__file__).resolve()),
                               '--snapshot-self-check-worker'],cwd=jar_audit.ROOT,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              timeout=120,check=False,
                              creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
        return result.returncode==0
    except (OSError,subprocess.TimeoutExpired):
        return False

class AuditProcessFailure(ValueError):
    """Sanitized process outcome; never carries child output or paths."""
    def __init__(self,message,cause,returncode=None):
        super().__init__(message);self.audit_cause=cause;self.audit_returncode=returncode

def independent_reaudit(jar,receipt,original):
    """Re-run strict JAR inspection in a bounded child; never execute archive code."""
    scan=original.get('class_scan',{})
    limit=scan.get('max_classes') if isinstance(scan,dict) else None
    if type(limit) is not int or not 1<=limit<=jar_audit.HARD_MAX_CLASSES or scan.get('order')!='lexicographic archive path':
        raise ValueError('original audit has unsupported scan configuration')
    artifact_rights.assert_allowed({'record_id':receipt['record_id'],'sha256':receipt['sha256']},artifact_rights.load_current_policy())
    artifact_rights.assert_named_path_allowed(jar,artifact_rights.load_current_policy())
    cmd=[sys.executable,str(Path(__file__).with_name('snapshot_jar_audit.py')),str(jar),
         '--source-url',receipt['source_url'],'--record-id',receipt['record_id'],
         '--sha256',receipt['sha256'],'--max-classes',str(limit)]
    proc=subprocess.Popen(cmd,cwd=jar_audit.ROOT,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                          creationflags=subprocess.CREATE_NO_WINDOW if os.name=='nt' else 0)
    data=bytearray(); over=threading.Event(); read_error=threading.Event()
    def collect():
        try:
            while True:
                block=proc.stdout.read(65536)
                if not block: break
                if len(data)+len(block)>MAX_REPORT: over.set(); break
                data.extend(block)
        except (OSError,ValueError): read_error.set()
        finally: proc.stdout.close()
    reader=threading.Thread(target=collect,daemon=True); reader.start(); deadline=time.monotonic()+75
    try:
        while proc.poll() is None:
            if over.is_set() or read_error.is_set() or time.monotonic()>=deadline: break
            try: proc.wait(timeout=.1)
            except subprocess.TimeoutExpired: pass
        if proc.poll() is None:
            if os.name=='nt':
                try: subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15,check=False)
                except (OSError,subprocess.TimeoutExpired): pass
            if proc.poll() is None: proc.kill()
            proc.wait(timeout=15)
            cause='output_limit' if over.is_set() else 'output_read_error' if read_error.is_set() else 'deadline_expired'
            raise AuditProcessFailure('independent audit timed out or exceeded output limit',cause)
        reader.join(timeout=15)
        if proc.returncode==75 and not reader.is_alive() and not over.is_set() and not read_error.is_set():
            raise TimeoutError('independent audit temporarily unavailable')
        if reader.is_alive() or over.is_set() or read_error.is_set() or proc.returncode:
            cause='output_limit' if over.is_set() else 'output_read_error' if read_error.is_set() else 'output_reader_timeout' if reader.is_alive() else 'child_exit_nonzero'
            raise AuditProcessFailure('independent audit failed or exceeded output limit',cause,proc.returncode if cause=='child_exit_nonzero' else None)
        checked=strict_json(bytes(data)); actual=checked.get('artifact',{})
        if (checked.get('schema')!='eog-static-jar-audit/v1' or checked.get('errors')!=[]
            or actual.get('sha256')!=receipt['sha256'] or actual.get('record_id_supplied')!=receipt['record_id']
            or actual.get('source_url_supplied')!=receipt['source_url']
            or actual.get('size_bytes')!=receipt['size_bytes']
            or (jar_audit.ROOT/str(actual.get('path',''))).resolve()!=jar.resolve()):
            raise ValueError('independent audit identity mismatch')
        # Older strict reports predate the class-byte budget fields. Compare all
        # supplied fields, permitting only these two omissions; do not add them to
        # the old report's projected findings or forgive any differing values.
        original_scan=original.get('class_scan',{})
        fresh_scan=checked.get('class_scan',{})
        scan_fields={'attempted','scanned','skipped_due_to_limits','max_classes',
                     'class_bytes_attempted','max_class_bytes','order'}
        legacy_optional=('class_bytes_attempted','max_class_bytes')
        if (not isinstance(original_scan,dict) or not isinstance(fresh_scan,dict)
            or set(original_scan)-scan_fields or set(fresh_scan)-scan_fields
            or any(key not in fresh_scan for key in legacy_optional)):
            raise ValueError('independent audit metadata or counts mismatch')
        old_projection=literal_metadata(original)
        fresh_projection=literal_metadata(checked)
        for key in legacy_optional:
            if key not in original_scan: fresh_projection['class_scan'].pop(key,None)
        if fresh_projection!=old_projection:
            raise ValueError('independent audit metadata or counts mismatch')
        artifact_rights.assert_allowed({'record_id':receipt['record_id'],'sha256':receipt['sha256']},artifact_rights.load_current_policy())
        return {'sha256':digest(bytes(data)),'max_classes':limit}
    finally:
        if proc.poll() is None:
            if os.name=='nt':
                try: subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15,check=False)
                except (OSError,subprocess.TimeoutExpired): pass
            if proc.poll() is None: proc.kill()
            proc.wait(timeout=15)
        reader.join(timeout=15)

@contextlib.contextmanager
def _guard_evidence_read(rid):
    """Hold current source/alias classification only around sensitive evidence reads."""
    import nemotron_rights_state_gate as state
    import nemotron_rights_prefilter as rights
    with state.hold(wait=30), rights.guarded_metadata(root=ROOT) as gate:
        if gate['statuses'].get(rid)!='allowed': raise RuntimeError('result_not_rights_allowed')
        rights.check_unchanged(root=ROOT,snapshot=gate,rid=rid)
        yield
        rights.check_unchanged(root=ROOT,snapshot=gate,rid=rid)

def extract(item,row,policy):
    rid=row['record_id']
    if not isinstance(item,dict) or item.get('status') not in ('audited_static_only','reused_static_outer_audit'): raise ValueError('audit not eligible')
    sha=item.get('artifact_sha256'); report_sha=item.get('report_sha256'); source=item.get('source_url')
    if not isinstance(sha,str) or not SHA.fullmatch(sha) or not isinstance(report_sha,str) or not SHA.fullmatch(report_sha): raise ValueError('invalid digest')
    if not isinstance(source,str): raise ValueError('missing artifact source')
    url=urlsplit(source)
    if (url.scheme!='https' or not url.hostname or url.username or url.password or url.query or url.fragment
        or url.port not in (None,443)): raise ValueError('unsafe artifact source')
    artifact_rights.assert_allowed({'record_id':rid,'sha256':sha},policy)
    with _guard_evidence_read(rid):
        report=safe_file(item.get('report'),(ARTIFACTS,AUDITS),MAX_REPORT)
        raw=bounded_read(report,MAX_REPORT)
        if digest(raw)!=report_sha: raise ValueError('report hash mismatch')
        audit=strict_json(raw); artifact=audit.get('artifact',{})
        if (audit.get('schema')!='eog-static-jar-audit/v1' or artifact.get('record_id_supplied')!=rid
            or artifact.get('sha256')!=sha or artifact.get('source_url_supplied')!=source): raise ValueError('audit identity mismatch')
        jar=safe_file(artifact.get('path'),(ARTIFACTS,),MAX_JAR)
        if jar.name!=rid.replace(':','-')+'--'+sha+'.jar' or jar.stat().st_size!=artifact.get('size_bytes'): raise ValueError('artifact path or size mismatch')
        receipt=safe_file(jar.with_suffix('.json').relative_to(ROOT).as_posix(),(ARTIFACTS,),128*1024)
        receipt_raw=bounded_read(receipt,128*1024)
        receipt_data=strict_json(receipt_raw)
        if (receipt_data.get('record_id')!=rid or receipt_data.get('name')!=row.get('name') or receipt_data.get('sha256')!=sha
            or receipt_data.get('source_url')!=source or receipt_data.get('size_bytes')!=jar.stat().st_size
            or (ROOT/str(receipt_data.get('path',''))).resolve()!=jar): raise ValueError('receipt mismatch')
        if not any(f.get('source_url')==source and sha in str(f.get('summary','')) for f in row.get('findings',[]) if isinstance(f,dict)):
            raise ValueError('artifact lacks prior source-linked research')
        if not isinstance(audit.get('errors'),list) or audit['errors']: raise ValueError('audit reports errors or lacks an errors list')
        values=literal_metadata(audit)
    verification=independent_reaudit(jar,receipt_data,audit)
    artifact_rights.assert_allowed({'record_id':rid,'sha256':sha},artifact_rights.load_current_policy())
    with _guard_evidence_read(rid):
        if digest(bounded_read(report,MAX_REPORT))!=report_sha: raise ValueError('audit report changed during import')
        if bounded_read(receipt,128*1024)!=receipt_raw: raise ValueError('receipt changed during import')
    tags,scope_sha=receipt_scope_tags(receipt_data.get('scope'))
    return {'sha256':sha,'source_url':source,'report':report.relative_to(ROOT).as_posix(),'report_sha256':report_sha,
            'receipt_sha256':digest(receipt_raw),'independent_audit_sha256':verification['sha256'],'receipt_scope_tags':tags,'receipt_scope_sha256':scope_sha,
            'static':values,'audit_limitations':audit.get('limitations',[])}

def extract_with_transient_retry(item,row,policy,result_path,expected_result_sha):
    """Retry only short-lived Windows sharing denials; never retry other evidence failures."""
    for attempt in range(3):
        try:
            return extract(item,row,policy)
        except PermissionError as exc:
            if os.name!='nt' or getattr(exc,'winerror',None) not in (5,32) or attempt==2:
                raise
            time.sleep(0.1*(attempt+1))
            try: current=digest(_read_result_with_rights(row['record_id'],result_path))
            except OSError: raise RuntimeError('result_unavailable_during_evidence_retry') from None
            if current!=expected_result_sha: raise RuntimeError('result_changed_during_evidence_retry')

def content_attempt_id(rid,report_sha,observed):
    return 'static-import-'+digest((rid+'\n'+report_sha+'\n'+observed).encode())[:24]

def rejection_category(exc):
    """Categorize known failures without disclosing exception strings or paths."""
    if isinstance(exc,artifact_rights.RightsHoldError): return 'rights_held'
    if isinstance(exc,FileNotFoundError): return 'evidence_missing'
    if isinstance(exc,OSError): return 'evidence_io_error'
    if isinstance(exc,ValueError):
        message=str(exc)
        if message in ('independent audit timed out or exceeded output limit','independent audit failed or exceeded output limit'): return 'audit_unavailable'
        if message=='audit reports errors or lacks an errors list': return 'audit_contains_errors'
        if message in ('report hash mismatch','artifact hash or format mismatch','artifact or report changed during import','audit report changed during import','receipt changed during import','independent audit metadata or counts mismatch'):
            return 'hash_or_integrity_mismatch'
        if message in ('audit identity mismatch','receipt mismatch','artifact lacks prior source-linked research','artifact path or size mismatch','independent audit identity mismatch'):
            return 'identity_or_provenance_mismatch'
        if message in ('unsafe artifact source','unsafe or oversized input','symlink input','missing project-local path'):
            return 'unsafe_or_invalid_input'
    return 'invalid_evidence'

def _read_result_with_rights(rid,path):
    # Keep the rights-state gate short: release it before JAR audit and overlay writes.
    import nemotron_rights_prefilter as rights
    import nemotron_rights_state_gate as state
    with state.hold(wait=30), rights.guarded_metadata(root=ROOT) as gate:
        if gate['statuses'].get(rid)!='allowed': raise RuntimeError('result_not_rights_allowed')
        rights.check_unchanged(root=ROOT,snapshot=gate,rid=rid)
        raw=bounded_read(path,MAX_RESULT)
        rights.check_unchanged(root=ROOT,snapshot=gate,rid=rid)
        return raw

def _read_result_batch_with_rights(ids,existing):
    """Read up to four results per short rights guard, before any JAR inspection."""
    import nemotron_rights_prefilter as rights
    import nemotron_rights_state_gate as state
    captured={};total=0;binding=None
    eligible=[rid for rid in sorted(ids) if existing.get(rid) and existing[rid].get('status')!='failed']
    for offset in range(0,len(eligible),4):
        with state.hold(wait=30), rights.guarded_metadata(root=ROOT) as gate:
            current=gate.get('binding')
            if not isinstance(current,dict) or set(current)!={'policy_sha256','statuses_sha256'} or any(not isinstance(v,str) or not SHA.fullmatch(v) for v in current.values()): raise RuntimeError('invalid_rights_binding')
            if binding is None: binding=current
            elif current!=binding: raise RuntimeError('rights_inputs_changed')
            for rid in eligible[offset:offset+4]:
                if gate['statuses'].get(rid)!='allowed': raise RuntimeError('result_not_rights_allowed')
                path=RESULTS/(rid.replace(':','-')+'.json')
                rights.check_unchanged(root=ROOT,snapshot=gate,rid=rid)
                try:
                    if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_RESULT: raise ValueError('result unavailable')
                    raw=bounded_read(path,MAX_RESULT)
                except (OSError,ValueError) as exc:
                    captured[rid]=exc
                    rights.check_unchanged(root=ROOT,snapshot=gate,rid=rid)
                    continue
                rights.check_unchanged(root=ROOT,snapshot=gate,rid=rid)
                total+=len(raw)
                if total>20*MAX_RESULT: raise ValueError('batch input exceeds read limit')
                captured[rid]=raw
    return captured

def prepare(ids):
    if not ids or len(ids)>20 or len(set(ids))!=len(ids) or any(not RID.fullmatch(x) for x in ids): raise ValueError('provide 1–20 distinct valid record IDs')
    baseline=RESEARCH.read_bytes(); base_sha=digest(baseline)
    list_paths=[ROOT/'docs/spec/csv'/mod_index.INPUTS[group] for group in ('manifest','excluded','reserve')]
    list_sha={p.name:digest(p.read_bytes()) for p in list_paths}
    subjects=mod_index.research_subjects()
    existing=mod_index.read_research(RESEARCH,subjects); policy=artifact_rights.load_current_policy()
    inputs=_read_result_batch_with_rights(ids,existing)
    batch=[]; provenance=[]; skipped=[]
    for rid in sorted(ids):
        row=existing.get(rid)
        if not row: skipped.append({'record_id':rid,'reason':'research_record_missing'}); continue
        if row['status']=='failed': skipped.append({'record_id':rid,'reason':'failed_status_requires_separate_review'}); continue
        path=RESULTS/(rid.replace(':','-')+'.json')
        result_sha=None
        try:
            raw=inputs[rid]
            if isinstance(raw,Exception): raise raw
            result_sha=digest(raw); result=strict_json(raw)
            if result.get('record_id')!=rid: raise ValueError('result identity mismatch')
            if result.get('status') in ('rights_held','rights_held_alias'):
                skipped.append({'record_id':rid,'reason':'invalid_or_unavailable_evidence','categories':['rights_held'],'result_sha256':result_sha});continue
            # Evidence is data; model_output is deliberately never inspected.
            artifacts=result.get('evidence',{}).get('artifacts',[])
            if not isinstance(artifacts,list): raise ValueError('invalid evidence shape')
            outputs=[]; rejections=[]
            if len(artifacts)>100: raise ValueError('too many evidence artifacts')
            eligible=[]
            for item in artifacts:
                if not isinstance(item,dict):
                    rejections.append('unsafe_or_invalid_input')
                elif item.get('status')=='rights_held':
                    rejections.append('rights_held')
                elif item.get('status') in ('audited_static_only','reused_static_outer_audit'):
                    eligible.append(item)
            # Refuse to silently ignore additional eligible evidence beyond the bounded scan.
            if len(eligible)>2:
                rejections.append('unsafe_or_invalid_input')
            else:
                for item in eligible:
                    try: outputs.append(extract_with_transient_retry(item,row,policy,path,result_sha))
                    except TimeoutError as exc:
                        if type(exc) is TimeoutError:raise
                        rejections.append(rejection_category(exc))
                    except (OSError,ValueError,TypeError,KeyError) as exc: rejections.append(rejection_category(exc))
            if rejections or not outputs:
                skipped.append({'record_id':rid,'reason':'invalid_or_unavailable_evidence',
                                'categories':sorted(set(rejections)) or ['no_static_audit'],'result_sha256':result_sha})
                continue
            attempts=[]; findings=[]; observed=result.get('observed_at'); seen_reports=set()
            if not isinstance(observed,str): raise ValueError('missing observed time')
            mod_index._utc(observed)
            for out in outputs:
                if out['report_sha256'] in seen_reports: continue
                seen_reports.add(out['report_sha256'])
                if any(out['report_sha256'] in str(f.get('summary','')) for f in row.get('findings',[])): continue
                aid=content_attempt_id(rid,out['report_sha256'],observed)
                attempts.append({'attempt_id':aid,'method':'validated_cached_static_jar_audit','target':out['source_url'],
                    'observed_at':observed,'outcome':'success','evidence':'Validated current receipt, source-linked finding, JAR SHA-256 and audit report SHA-256; an independent strict bounded immutable-snapshot audit matched the imported structured declarations and counts.'})
                summary=('Literal bounded static audit for JAR SHA-256 '+out['sha256']+'; report '+out['report']+
                         ' SHA-256 '+out['report_sha256']+'. Audit declarations and counts: '+
                         json.dumps(out['static'],ensure_ascii=True,sort_keys=True,separators=(',',':')))
                findings.append({'attempt_id':aid,'field':'validated_static_jar_declarations','source_url':out['source_url'],
                    'observed_at':observed,'scope':'Research candidate only; no selection, execution or runtime compatibility. '
                    'A bounded immutable byte snapshot was hash-verified and inspected without executing archive code; '
                    'outer scan limits apply and nested archives and runtime are not inspected. Unknown substituted bytes cannot '
                    'be identified as held until after reading and hashing. Exact release and distribution rights remain separate. '
                    'Receipt scope SHA-256: '+str(out['receipt_scope_sha256'] or 'unavailable')+
                    '; conservative detected caution tags: '+', '.join(out['receipt_scope_tags'])+
                    '. Consult the receipt under current rights policy before any selection; '
                    'absence of a caution tag does not establish identity, target version or compatibility. '
                    'Result provenance is legacy_unbound unless a separate queue-item binding is independently established; '
                    'static evidence does not authenticate the original project or selected release.'+
                    (' The original source-list link is blank; association with this candidate project and artifact remains unconfirmed.' if not row['source_link'] else ''),
                    'summary':summary})
                provenance.append({'record_id':rid,'result_sha256':digest(raw),'jar_sha256':out['sha256'],
                    'report':out['report'],'report_sha256':out['report_sha256'],'receipt_sha256':out['receipt_sha256'],'independent_audit_sha256':out['independent_audit_sha256']})
            if attempts:
                batch.append({k:row[k] for k in ('record_id','name','research_list','source_link','status')}|{'attempts':attempts,'findings':findings})
            else: skipped.append({'record_id':rid,'reason':'audit_already_in_canonical_findings','result_sha256':result_sha})
        except TimeoutError as exc:
            if type(exc) is TimeoutError:raise
            rejection={'record_id':rid,'reason':'invalid_or_unavailable_evidence','categories':[rejection_category(exc)]}
            if result_sha is not None: rejection['result_sha256']=result_sha
            skipped.append(rejection)
        except (OSError,ValueError,TypeError,KeyError) as exc:
            rejection={'record_id':rid,'reason':'invalid_or_unavailable_evidence','categories':[rejection_category(exc)]}
            if result_sha is not None: rejection['result_sha256']=result_sha
            skipped.append(rejection)
    if digest(RESEARCH.read_bytes())!=base_sha: raise ValueError('canonical research changed during preparation')
    if any(digest(p.read_bytes())!=list_sha[p.name] for p in list_paths): raise ValueError('source list changed during preparation')
    if artifact_rights.load_current_policy()!=policy: raise ValueError('rights policy changed during preparation')
    payload=''.join(json.dumps(r,ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n' for r in batch).encode('ascii')
    policy_data={'record_ids':sorted(policy['record_ids']),'sha256':sorted(policy['sha256']),'reason':policy['reason']}
    policy_sha=digest(json.dumps(policy_data,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode('ascii'))
    return payload,{'schema':'eog-nemotron-import/v1','canonical_research_sha256':base_sha,'source_list_sha256':list_sha,'rights_policy_sha256':policy_sha,'batch_sha256':digest(payload),
                    'records':len(batch),'provenance':provenance,'skipped':skipped,
                    'scope':'Unmerged candidate batch; no model output, source excerpts, runtime or compatibility claims.'}

def write_immutable(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():
        if path.is_symlink() or path.read_bytes()!=data: raise ValueError('existing output differs')
        return
    fd,name=tempfile.mkstemp(prefix='.import-',suffix='.tmp',dir=path.parent)
    temp=Path(name)
    try:
        with os.fdopen(fd,'wb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
        try: os.link(temp,path)
        except FileExistsError:
            if path.is_symlink() or path.read_bytes()!=data: raise ValueError('concurrent output differs')
    finally:
        if temp.exists(): temp.unlink()

def merge_verified(ids, expected_sha256=None, *, prepublication_timeout_result=None, initial_timeout_result=None):
    """Double-check evidence and merge only while holding the cooperative overlay lock.

    Writers that ignore the lock can still race source/policy changes and the final
    overlay replace; this is not an operating-system compare-and-swap.
    """
    if expected_sha256 is not None and (not isinstance(expected_sha256,str) or not SHA.fullmatch(expected_sha256)):
        raise ValueError('Expected research SHA-256 must be 64 lowercase hexadecimal characters')
    try:
        with mod_index.permission_stage('import_prepare_initial'):
            payload,manifest=prepare(ids)
    except TimeoutError as exc:
        if type(exc) is TimeoutError and initial_timeout_result is not None:return initial_timeout_result
        raise
    if expected_sha256 is not None and manifest['canonical_research_sha256']!=expected_sha256:
        raise ValueError('Research overlay does not match expected baseline')
    if not payload:
        return {'status':'empty','skipped':manifest['skipped']}
    with mod_index.permission_stage('research_lock'), mod_index.research_write_lock(RESEARCH):
        with mod_index.permission_stage('import_baseline_check'):
            if expected_sha256 is not None and digest(RESEARCH.read_bytes())!=expected_sha256:
                raise ValueError('Research overlay does not match expected baseline inside lock')
        try:
            with mod_index.permission_stage('import_prepare_locked'):
                current_payload,current_manifest=prepare(ids)
        except TimeoutError as exc:
            # A caller-provided identity token can only be returned from this
            # control-flow point, before either immutable write or merge.
            if type(exc) is TimeoutError and prepublication_timeout_result is not None:
                return prepublication_timeout_result
            raise
        with mod_index.permission_stage('import_prepare_compare'):
            if current_payload!=payload or current_manifest!=manifest:
                error=ValueError('Candidate inputs changed before verified merge')
                skipped=current_manifest.get('skipped',[])
                categories={category for item in skipped if isinstance(item,dict) and isinstance(item.get('categories'),list) for category in item['categories'] if isinstance(category,str)} if isinstance(skipped,list) else set()
                error.eog_diagnostic_detail=('locked_audit_unavailable' if 'audit_unavailable' in categories else
                    'locked_evidence_io' if 'evidence_io_error' in categories else
                    'locked_integrity_mismatch' if 'hash_or_integrity_mismatch' in categories else
                    'locked_rights_held' if 'rights_held' in categories else
                    'locked_other_skips' if skipped else
                    'payload_changed' if current_payload!=payload else 'manifest_changed')
                raise error
        with mod_index.permission_stage('inspection_directory_check'):
            if INSPECTIONS.is_symlink() or not INSPECTIONS.resolve().is_relative_to(ROOT.resolve()):
                raise ValueError('Inspection directory escapes project or is a symlink')
        stem='verified-static-'+manifest['batch_sha256']
        manifest_bytes=(json.dumps(manifest,sort_keys=True,ensure_ascii=True,indent=2)+'\n').encode('ascii')
        batch=INSPECTIONS/(stem+'.jsonl'); sidecar=INSPECTIONS/(stem+'--provenance-'+digest(manifest_bytes)+'.json')
        with mod_index.permission_stage('inspection_batch_write'): write_immutable(batch,payload)
        with mod_index.permission_stage('inspection_manifest_write'): write_immutable(sidecar,manifest_bytes)
        # We already hold the exact lock used by the public merge wrapper; call
        # its inner implementation to avoid recursively acquiring the lock.
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            with mod_index.permission_stage('merge_unspecified'):
                code=mod_index._merge_research_locked(batch,manifest['canonical_research_sha256'])
        with mod_index.permission_stage('merge_result_decode'):
            if code: raise RuntimeError('Verified merge failed')
            report=json.loads(output.getvalue())
        return {'status':'verified_merge','changed':report.get('changed'),'records':manifest['records'],
                'batch':batch.relative_to(ROOT).as_posix(),'manifest':sidecar.relative_to(ROOT).as_posix(),
                'baseline_sha256':manifest['canonical_research_sha256'],
                'note':'Run build --check/--force and verify dependent reports; non-cooperating writers remain outside the lock.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--record-id',action='append',required=True)
    p.add_argument('--merge-verified',action='store_true',help='Revalidate and merge under the cooperative research lock; no automatic index rebuild')
    p.add_argument('--expected-sha256',help='Optional exact research overlay SHA-256; only with --merge-verified')
    args=p.parse_args()
    try:
        if args.expected_sha256 and not args.merge_verified: raise ValueError('--expected-sha256 requires --merge-verified')
        if args.merge_verified:
            print(json.dumps(merge_verified(args.record_id,expected_sha256=args.expected_sha256))); return 0
        payload,manifest=prepare(args.record_id)
        if not payload: print(json.dumps({'status':'empty','skipped':manifest['skipped']})); return 0
        stem='batch-'+manifest['batch_sha256']; manifest_bytes=(json.dumps(manifest,sort_keys=True,ensure_ascii=True,indent=2)+'\n').encode('ascii')
        batch=OUTPUT/(stem+'.jsonl'); meta=OUTPUT/(stem+'--provenance-'+digest(manifest_bytes)+'.json')
        write_immutable(batch,payload);write_immutable(meta,manifest_bytes)
        print(json.dumps({'status':'candidate_only','batch':batch.relative_to(ROOT).as_posix(),'manifest':meta.relative_to(ROOT).as_posix(),'records':manifest['records'],'skipped':manifest['skipped']}));return 0
    except (OSError,ValueError,TypeError,KeyError,RuntimeError) as exc:
        print(json.dumps({'status':'error','reason':str(exc)}));return 1
if __name__=='__main__':
    if sys.argv[1:]==['--snapshot-self-check-worker']:
        _snapshot_self_check_worker()
        raise SystemExit(0)
    raise SystemExit(main())
