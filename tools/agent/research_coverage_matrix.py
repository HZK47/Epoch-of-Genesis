"""Generate a bounded, read-only snapshot of per-record research coverage.

All categories remain unverified or unknown. No model output or JAR bytes are
read. An optional immutable report is written only under project-local cache.
"""
from __future__ import annotations
import argparse, csv, hashlib, io, json, os, re, sys, tempfile
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'tools/agent'))
import mod_index
from nemotron_import_coordinator import require_project_path

RID=re.compile(r'^(?:manifest|reserve|excluded):[0-9]{6}$')
SHA=re.compile(r'^[0-9a-f]{64}$')
FIELD=re.compile(r'^[A-Za-z0-9_.:-]{1,100}$')
MODRINTH_LINK=re.compile(r'^https://modrinth\.com/(?:mod|datapack|resourcepack|shader|plugin)/((?!\.)(?![^/]*\.\.)(?![^/]*\.(?:/|$))[A-Za-z0-9_.-]{3,64})/?$',re.I)
PROVIDER_ID=re.compile(r'^[A-Za-z0-9]{8}$')
ARTIFACT_PATH=re.compile(r'^/(?:maven/maven/modrinth/([A-Za-z0-9]{8})/[A-Za-z0-9]{8}/|data/([A-Za-z0-9]{8})/versions/[A-Za-z0-9]{8}/)')
API_PROJECT=re.compile(r'^/v2/project/([A-Za-z0-9_.-]{3,64})(?:/version)?/?$')
PROJECT_ID_TEXT=re.compile(r'\bproject ID ([A-Za-z0-9]{8})\b',re.I)
PROFILE_FIELDS=frozenset(('provider_project_discovery_profile','excluded_project_discovery_profile','listed_project_discovery_profile'))
PROVIDER_FIELDS=frozenset(('provider_excluded_candidate_metadata','provider_exact_release_metadata','provider_project_metadata','provider_reserve_candidate_metadata','listed_provider_candidate_releases','excluded_provider_candidate_releases'))
MAX_RECORDS=10000;MAX_INDEX=128*1024*1024;MAX_RESEARCH=128*1024*1024
MAX_OTHER=64*1024*1024;MAX_ROW=4*1024*1024;MAX_OUTPUT=32*1024*1024
MAX_QUEUE_FILE=128*1024;MAX_QUEUE_TOTAL=128*1024*1024
MAX_SNAPSHOT=256*1024*1024
OUTPUT=ROOT/'.cache/agent/research-coverage'
QUEUES={
 'primary_capture':('.cache/agent/modrinth-source-queue/results',('captured','deferred')),
 'primary_candidate':('.cache/agent/modrinth-candidate-queue/results',('candidate_only','deferred')),
 'supplemental_capture':('.cache/agent/modrinth-supplemental-queue/results',('captured','deferred')),
 'supplemental_candidate':('.cache/agent/modrinth-supplemental-candidates/results',('candidate_only','deferred')),
}
CATEGORIES={
 'identity_and_release':{'identity','identity_candidate','artifact_candidate','alternative_candidate','version_candidate','provider_exact_release_metadata','provider_release_metadata','provider_project_discovery_profile','excluded_project_discovery_profile','listed_project_discovery_profile'},
 'rights_and_distribution':{'license','provider_jar_license_label_review'},
 'features_and_mechanics':{'features','mechanics','bosses_and_structure_distribution'},
 'configuration_and_defaults':{'configuration','config','configurations'},
 'content_recipes_tags_loot':{'recipes','recipe','recipe_namespace_screening','recipe_namespace_screen_update','items','tags','loot'},
 'dependencies_loader_and_side':{'dependencies','dependency','dependency_declaration','side','excluded_provider_version_dependencies','listed_provider_version_dependencies','maven_baseline_range_evaluation'},
 'compatibility_and_interactions':{'compatibility','compatibility_risk','integration','literal_mixin_method_overlap_screen','excluded_mit_dependency_screen','excluded_spdx_dependency_screen'},
 'worldgen_and_progression':{'worldgen','world_behavior','progression_risk'},
 'persistence_and_migration':{'save_compatibility','item_integrity','data_migration'},
 'network_and_multiplayer':{'network','multiplayer','network_compatibility'},
 'performance_security_operations':{'performance','security','unexpected_behavior'},
 'assets_and_textures':{'textures','assets','resource_pack'},
 'runtime_behavior_and_tests':{'compatibility_test_plan','runtime_test'},
}

def digest(data):return hashlib.sha256(data).hexdigest()
def canonical_sha(data):return digest(data.replace(b'\r\n',b'\n'))
def parse(raw):
    def pairs(values):
        result={}
        for key,value in values:
            if key in result:raise ValueError('duplicate_json_key')
            result[key]=value
        return result
    def constant(_):raise ValueError('nonfinite_json_number')
    return json.loads(raw.decode('utf-8-sig'),object_pairs_hook=pairs,parse_constant=constant)
def safe(root,path):
    resolved=path.resolve(strict=False)
    if not resolved.is_relative_to(root.resolve(strict=True)):raise ValueError('input_outside_project')
    for part in (path,*path.parents):
        if part==root:break
        try:st=part.lstat()
        except FileNotFoundError:continue
        if part.is_symlink() or bool(getattr(st,'st_file_attributes',0)&0x400):raise ValueError('unsafe_input_path')
    return path
def read(root,path,limit):
    safe(root,path)
    if not path.is_file() or path.stat().st_size>limit:raise ValueError('missing_or_oversized_input')
    with path.open('rb') as source:raw=source.read(limit+1)
    if len(raw)>limit:raise ValueError('missing_or_oversized_input')
    return raw
def lines(raw,limit=MAX_ROW):
    for line in io.BytesIO(raw):
        if len(line)>limit or not line.strip():raise ValueError('invalid_jsonl_line')
        yield parse(line)

def subject_rows(csv_bytes,group):
    stream=io.StringIO(csv_bytes.replace(b'\r\n',b'\n').decode('utf-8-sig'),newline='')
    reader=csv.DictReader(stream)
    if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames) or 'Mod' not in reader.fieldnames or 'Link' not in reader.fieldnames:raise ValueError('invalid_source_csv')
    out={}
    for i,row in enumerate(reader,1):
        if i>MAX_RECORDS or None in row or any(v is None for v in row.values()):raise ValueError('invalid_source_csv')
        rid=group+':'+str(i).zfill(6)
        out[rid]={'record_id':rid,'name':row['Mod'],'research_list':group,'source_link':row['Link']}
    return out

def held_ids(policy,catalog,backlog,subjects):
    if not isinstance(policy,dict) or policy.get('schema')!='eog-artifact-rights-hold/v1':raise ValueError('invalid_rights_policy')
    ids=policy.get('record_ids');hashes=policy.get('sha256')
    if (not isinstance(ids,list) or not ids or len(set(ids))!=len(ids) or any(not isinstance(x,str) or not RID.fullmatch(x) or x not in subjects for x in ids)
        or not isinstance(hashes,list) or len(set(hashes))!=len(hashes) or any(not isinstance(x,str) or not SHA.fullmatch(x) for x in hashes)
        or not isinstance(policy.get('reason'),str) or not policy['reason'].strip()):raise ValueError('invalid_rights_policy')
    held=set(ids);hash_set=set(hashes);rows=[]
    for raw in (catalog,backlog):
        for row in lines(raw):
            if not isinstance(row,dict) or not isinstance(row.get('record_id'),str):raise ValueError('invalid_artifact_ledger')
            rows.append(row)
            if len(rows)>20000:raise ValueError('artifact_ledger_too_large')
            if row['record_id'] in held:
                sha=row.get('sha256')
                if not isinstance(sha,str) or not SHA.fullmatch(sha):raise ValueError('held_artifact_missing_hash')
                hash_set.add(sha)
    for row in rows:
        if row.get('sha256') in hash_set and row['record_id'] in subjects:held.add(row['record_id'])
    return held

def modrinth_slug(subject):
    match=MODRINTH_LINK.fullmatch(subject.get('source_link') or '')
    return match.group(1).lower() if match else None

def source_project_id(url):
    if not isinstance(url,str) or len(url)>4096:return None
    try:
        part=urlsplit(url)
        if part.port not in (None,443):return None
    except ValueError:return None
    if part.scheme!='https' or part.hostname not in ('api.modrinth.com','cdn.modrinth.com') or part.username or part.password:return None
    match=ARTIFACT_PATH.match(part.path)
    return (match.group(1) or match.group(2)) if match else None

def project_aliases(subjects,catalog,backlog,research):
    """Extract provider IDs only from already-read catalog/research metadata."""
    projects={rid:set() for rid in subjects}
    for raw in (catalog,backlog):
        for row in lines(raw):
            if isinstance(row,dict) and row.get('record_id') in projects:
                pid=source_project_id(row.get('source_url'))
                if pid:projects[row['record_id']].add(pid)
    for row in lines(research):
        if not isinstance(row,dict) or row.get('record_id') not in projects:continue
        rid=row['record_id'];slug=modrinth_slug(subjects[rid])
        for finding in row.get('findings',[]):
            if not isinstance(finding,dict):continue
            url=finding.get('source_url');pid=source_project_id(url)
            if pid:projects[rid].add(pid)
            if not isinstance(url,str) or len(url)>4096:continue
            try:
                part=urlsplit(url)
                if part.port not in (None,443):continue
            except ValueError:continue
            if part.scheme!='https' or part.hostname!='api.modrinth.com' or part.username or part.password:continue
            match=API_PROJECT.fullmatch(part.path)
            if not match:continue
            identifier=match.group(1);field=finding.get('field')
            # An eight-character slug is syntactically indistinguishable from an
            # ID when the endpoint simply repeats it; require another signal.
            if field in PROFILE_FIELDS and PROVIDER_ID.fullmatch(identifier) and (not slug or identifier.lower()!=slug):projects[rid].add(identifier)
            if field in PROVIDER_FIELDS and slug and identifier.lower()==slug:
                summary=finding.get('summary')
                if isinstance(summary,str):projects[rid].update(PROJECT_ID_TEXT.findall(summary))
    return projects

def expand_provider_holds(seed,subjects,projects):
    held=set(seed)
    while True:
        slugs={slug for rid in held if (slug:=modrinth_slug(subjects[rid]))}
        ids={p.lower() for rid in held for p in projects[rid]}
        ids.update(slug for slug in slugs if PROVIDER_ID.fullmatch(slug))
        added={rid for rid,subject in subjects.items() if rid not in held and
               (modrinth_slug(subject) in slugs or bool({p.lower() for p in projects[rid]}.intersection(ids)) or
                bool(modrinth_slug(subject) and modrinth_slug(subject) in ids))}
        if not added:return held
        held.update(added)

def research_fingerprints(raw):
    found={}
    for row in lines(raw):
        if not isinstance(row,dict) or not isinstance(row.get('record_id'),str) or not RID.fullmatch(row['record_id']) or row['record_id'] in found:raise ValueError('invalid_research_row')
        if len(found)>=MAX_RECORDS:raise ValueError('too_many_records')
        found[row['record_id']]=research_fingerprint(row)
    return found
def research_fingerprint(row):
    status=row.get('status');attempts=row.get('attempts');findings=row.get('findings')
    if status not in ('pending','in_progress','blocked','researched','failed') or not isinstance(attempts,list) or not isinstance(findings,list):raise ValueError('invalid_research_row')
    return digest(json.dumps({'status':status,'attempts':attempts,'findings':findings},sort_keys=True,ensure_ascii=True,separators=(',',':')).encode('ascii'))

def queue_status(root,base,allowed,subject,budget):
    if budget[0]>=MAX_QUEUE_TOTAL:return {'state':'not_inspected_budget'}
    path=root/base/(subject['record_id'].replace(':','-')+'.json')
    try:
        safe(root,path)
        if not path.exists():return {'state':'no_stored_result'}
        before=path.stat()
        if not path.is_file() or before.st_size>MAX_QUEUE_FILE:return {'state':'unavailable_or_oversized'}
        if budget[0]+before.st_size>MAX_QUEUE_TOTAL:return {'state':'not_inspected_budget'}
        raw=read(root,path,MAX_QUEUE_FILE);budget[0]+=len(raw);after=path.stat()
        if (before.st_size,before.st_mtime_ns)!=(after.st_size,after.st_mtime_ns):return {'state':'changed_during_read'}
        value=parse(raw)
        if not isinstance(value,dict) or not isinstance(value.get('item'),dict):return {'state':'invalid_or_identity_mismatch'}
        if any(value['item'].get(k)!=subject[k] for k in ('record_id','name','research_list','source_link')):return {'state':'invalid_or_identity_mismatch'}
        attempts=value.get('attempts')
        if not isinstance(attempts,list) or not 1<=len(attempts)<=2 or not isinstance(attempts[-1],dict):return {'state':'invalid_or_identity_mismatch'}
        status=attempts[-1].get('status')
        if status not in allowed:return {'state':'invalid_or_identity_mismatch'}
        return {'state':'stored_result_observed','status':status,'result_sha256':digest(raw)}
    except (OSError,ValueError,TypeError,UnicodeError):return {'state':'unavailable_or_invalid'}

def matrix_row(row,subject,artifact,held,root,budget,historical_hold=False,queue_gate=None):
    fresh=row.get('fresh_research')
    if not isinstance(fresh,dict):raise ValueError('invalid_index_row')
    flags=row.get('identity_ambiguity',{})
    if not isinstance(flags,dict):raise ValueError('invalid_index_row')
    ambiguity={k:flags.get(k,[]) for k in ('exact_name_record_ids','casefold_name_record_ids')}
    if any(not isinstance(v,list) or any(not isinstance(x,str) or not RID.fullmatch(x) for x in v) for v in ambiguity.values()):raise ValueError('invalid_index_row')
    labels=set()
    if not held:
        for f in fresh.get('findings',[]):
            if isinstance(f,dict) and isinstance(f.get('field'),str) and FIELD.fullmatch(f['field']):labels.add(f['field'])
    categories={}
    for name,known in CATEGORIES.items():
        matched=sorted(labels.intersection(known))
        categories[name]={'state':'rights_held_not_inspected' if held else ('index_marker_present_unverified' if matched and name!='runtime_behavior_and_tests' else 'unknown'),
                          'index_field_markers':matched,'verification':'unknown'}
    queues={name:({'state':'rights_held_not_inspected'} if held else ({'state':queue_gate} if queue_gate else queue_status(root,path,allowed,subject,budget))) for name,(path,allowed) in QUEUES.items()}
    return {'schema':'eog-research-coverage-row/v1',**subject,'research_status':fresh.get('status'),
       'identity_ambiguity':ambiguity,'rights_state':(('previous_report_hold_not_rechecked' if historical_hold else 'held_or_known_project_or_hash_alias') if held else ('not_directly_held_alias_unknown' if queue_gate else 'not_held_by_current_policy')),
       'artifact_report':artifact,'queue_results':queues,'categories':categories,
       'research_completion':'not_assessed','compatibility':'unknown','runtime_behavior':'unknown',
       'limitations':['Field names are navigation markers only; they do not prove a claim or review.',
        'Missing markers mean unknown, not absent; stored queue results are not proof of a current run.',
        'This row does not establish selection, redistribution rights, exhaustive research, or runtime compatibility.']}

def generate(root=ROOT):
    root=Path(root).resolve(strict=True)
    if not root.is_relative_to(ROOT.resolve(strict=True)):raise ValueError('input_outside_project')
    paths={'index':'docs/research/mod-index.jsonl','index_sources':'docs/research/mod-index.sources.json',
      'research':'docs/research/research-findings.jsonl','coverage':'docs/research/artifact-cache-coverage.jsonl',
      'policy':'docs/research/artifact-rights-hold.json','catalog':'docs/research/artifact-catalog.jsonl',
      'backlog':'docs/research/artifact-acquisition-backlog.jsonl'}
    limits={'index':MAX_INDEX,'research':MAX_RESEARCH,'index_sources':8*1024*1024,'coverage':MAX_OTHER,'policy':1024*1024,'catalog':MAX_OTHER,'backlog':MAX_OTHER}
    inputs={};snapshot_bytes=0
    for key,path in paths.items():
        raw=read(root,root/path,limits[key]);snapshot_bytes+=len(raw)
        if snapshot_bytes>MAX_SNAPSHOT:raise ValueError('snapshot_too_large')
        inputs[key]=raw
    metadata=parse(inputs['index_sources']);policy=parse(inputs['policy'])
    if not isinstance(metadata,dict) or metadata.get('schema')!='eog-mod-research-index/v1':raise ValueError('invalid_index_metadata')
    if metadata.get('research_overlay',{}).get('sha256_lf_canonical')!=canonical_sha(inputs['research']):raise ValueError('index_research_snapshot_stale')
    source_tables=metadata.get('source_tables')
    if not isinstance(source_tables,dict):raise ValueError('invalid_index_metadata')
    csvs={};subjects={}
    for group,filename in mod_index.INPUTS.items():
        rel='docs/spec/csv/'+filename;raw=read(root,root/rel,16*1024*1024);csvs[group]=raw
        snapshot_bytes+=len(raw)
        if snapshot_bytes>MAX_SNAPSHOT:raise ValueError('snapshot_too_large')
        table=source_tables.get(group)
        if not isinstance(table,dict) or table.get('path')!=rel or table.get('sha256_lf_canonical')!=canonical_sha(raw):raise ValueError('index_source_snapshot_stale')
        if group in ('manifest','reserve','excluded'):subjects.update(subject_rows(raw,group))
    if len(subjects)>MAX_RECORDS:raise ValueError('too_many_records')
    held=held_ids(policy,inputs['catalog'],inputs['backlog'],subjects)
    expected_research=research_fingerprints(inputs['research'])
    if not set(expected_research).issubset(subjects):raise ValueError('unknown_research_record')
    coverage={};header=None
    for obj in lines(inputs['coverage']):
        if not isinstance(obj,dict):raise ValueError('invalid_artifact_coverage')
        if obj.get('type')=='coverage':
            if header is not None:raise ValueError('invalid_artifact_coverage')
            header=obj
        elif obj.get('type')=='record':
            rid=obj.get('record_id')
            if not isinstance(rid,str) or rid not in subjects or rid in coverage:raise ValueError('invalid_artifact_coverage')
            coverage[rid]=obj.get('status')
    if not isinstance(header,dict):raise ValueError('invalid_artifact_coverage')
    coverage_current=all(header.get(k+'_sha256_lf_canonical')==canonical_sha(inputs[k]) for k in ('research','policy','catalog','backlog'))
    # An earlier rights-aware report can know aliases absent from current ledgers.
    # Conservatively avoid those queue files even if its policy later changed;
    # distinguish a historical hold from one tied to the current rights inputs.
    aliases=header.get('held_alias_record_ids',[])
    if not isinstance(aliases,list) or any(not isinstance(rid,str) or rid not in subjects for rid in aliases):raise ValueError('invalid_artifact_coverage')
    report_held=set(aliases)|{rid for rid,status in coverage.items() if status=='rights_held'}
    rights_context_current=all(header.get(k+'_sha256_lf_canonical')==canonical_sha(inputs[k]) for k in ('policy','catalog','backlog'))
    projects=project_aliases(subjects,inputs['catalog'],inputs['backlog'],inputs['research'])
    trusted_held=expand_provider_holds(held|(report_held if rights_context_current else set()),subjects,projects)
    expanded_held=expand_provider_holds(trusted_held|report_held,subjects,projects)
    historical_hold=expanded_held-trusted_held
    held=expanded_held
    # A missing held-project mapping prevents safe exclusion of unknown aliases.
    # Do not open any Modrinth queue results until all held projects can be
    # resolved; also skip individual ambiguous/unmapped provider identities.
    unresolved_held={rid for rid in held if len(projects[rid])!=1}
    rows=[];seen=set();budget=[0];category_counts={k:Counter() for k in CATEGORIES};status_counts=Counter()
    pending_fp=research_fingerprint({'status':'pending','attempts':[],'findings':[]})
    for row in lines(inputs['index']):
        if not isinstance(row,dict):raise ValueError('invalid_index_row')
        rid=row.get('record_id');subject=subjects.get(rid)
        if subject is None or rid in seen:raise ValueError('index_identity_mismatch')
        seen.add(rid)
        if any(row.get(k)!=subject[k] for k in ('record_id','name','research_list')) or row.get('list_entry',{}).get('fields',{}).get('Link')!=subject['source_link']:raise ValueError('index_identity_mismatch')
        fresh=row.get('fresh_research')
        if not isinstance(fresh,dict) or research_fingerprint(fresh)!=expected_research.get(rid,pending_fp):raise ValueError('index_research_row_stale')
        reported=coverage.get(rid)
        if rid in held:artifact={'state':'rights_held_not_inspected'}
        elif not coverage_current:artifact={'state':'unknown_stale_report'}
        elif reported in ('verified_source_linked_candidate','no_verified_candidate_in_scope','rights_held'):
            artifact={'state':'report_status_only','reported_status':reported,'scope':'prior cached-candidate report; no JAR bytes inspected'}
        else:artifact={'state':'unknown'}
        slug=modrinth_slug(subject)
        gate=('not_inspected_non_modrinth_source' if not slug else
              ('provider_alias_unresolved_not_inspected' if unresolved_held or len(projects[rid])!=1 else None))
        item=matrix_row(row,subject,artifact,rid in held,root,budget,rid in historical_hold,gate);rows.append(item);status_counts[item['research_status']]+=1
        for name,data in item['categories'].items():category_counts[name][data['state']]+=1
    if seen!=set(subjects):raise ValueError('index_identity_set_incomplete')
    if metadata.get('output_records')!=len(rows):raise ValueError('index_count_mismatch')
    # Abort rather than silently combining source snapshots that moved during the read.
    for k,p in paths.items():
        if digest(read(root,root/p,limits[k]))!=digest(inputs[k]):raise ValueError('input_changed_during_snapshot')
    for group,filename in mod_index.INPUTS.items():
        if digest(read(root,root/'docs/spec/csv'/filename,16*1024*1024))!=digest(csvs[group]):raise ValueError('input_changed_during_snapshot')
    rows.sort(key=lambda x:x['record_id'])
    summary={'schema':'eog-research-coverage-summary/v1','record_count':len(rows),'list_counts':dict(sorted(Counter(x['research_list'] for x in rows).items())),
      'research_status_counts':dict(sorted(status_counts.items())),'rights_held_or_alias_count':len(held),
      'historical_hold_unverified_count':len(historical_hold),
      'unresolved_held_provider_record_ids':sorted(unresolved_held),
      'category_states':{k:dict(sorted(v.items())) for k,v in category_counts.items()},'artifact_report_current':coverage_current,
      'queue_bytes_read':budget[0],'input_sha256':{k:digest(v) for k,v in sorted(inputs.items())},
      'limitations':['Evidence markers are not verified claims or completion metrics.',
        'Queue files are individual observations and do not form an atomic snapshot of running workers.',
        'No JAR, model output, runtime behavior, pack selection or complete research was verified.']}
    return rows,summary

def write_report(rows,summary):
    require_project_path(OUTPUT)
    buffer=io.BytesIO()
    for row in rows:
        line=(json.dumps(row,ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n').encode('ascii')
        if len(line)>MAX_ROW or buffer.tell()+len(line)>MAX_OUTPUT:raise ValueError('report_too_large')
        buffer.write(line)
    payload=buffer.getvalue()
    sha=digest(payload);summary=dict(summary,report_sha256=sha)
    meta=(json.dumps(summary,ensure_ascii=True,sort_keys=True,separators=(',',':'))+'\n').encode('ascii')
    OUTPUT.mkdir(parents=True,exist_ok=True)
    def save(path,data):
        require_project_path(path)
        if path.exists():
            if path.stat().st_size!=len(data) or path.read_bytes()!=data:raise ValueError('report_conflict')
            return
        fd,name=tempfile.mkstemp(prefix='.coverage-',dir=OUTPUT);temp=Path(name)
        try:
            with os.fdopen(fd,'wb') as out:out.write(data);out.flush();os.fsync(out.fileno())
            try:os.link(temp,path)
            except FileExistsError:
                if path.stat().st_size!=len(data) or path.read_bytes()!=data:raise ValueError('report_conflict')
        finally:temp.unlink(missing_ok=True)
    target=OUTPUT/('research-coverage-'+sha+'.jsonl');sidecar=OUTPUT/('research-coverage-'+sha+'--'+digest(meta)+'.json')
    save(target,payload);save(sidecar,meta)
    return {'status':'report_only','record_count':len(rows),'report':target.relative_to(ROOT).as_posix(),'summary':sidecar.relative_to(ROOT).as_posix(),'report_sha256':sha}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--write-cache',action='store_true',help='Write an immutable report under the project cache')
    args=p.parse_args()
    try:
        rows,summary=generate()
        print(json.dumps(write_report(rows,summary) if args.write_cache else summary,sort_keys=True));return 0
    except (OSError,ValueError,TypeError,KeyError,UnicodeError) as exc:
        reason=str(exc) if isinstance(exc,ValueError) and re.fullmatch('[a-z0-9_]{1,80}',str(exc)) else 'input_or_io_error'
        print(json.dumps({'status':'not_generated','category':type(exc).__name__,'reason':reason}));return 1
if __name__=='__main__':raise SystemExit(main())
