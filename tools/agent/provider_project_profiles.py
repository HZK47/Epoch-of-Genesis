"""Cache bounded Modrinth project profiles linked to verified candidate versions.

Project-level declarations are discovery leads, not selected-version behavior.
"""
from __future__ import annotations
import argparse, collections, hashlib, json, sys, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights
import release_signal_index as release

CACHE = ROOT / '.cache/mod-research/project-profiles'
REPORT = ROOT / 'docs/research/artifact-project-profiles.jsonl'
BATCH = ROOT / 'docs/research/inspections/provider-project-profiles-20261214.jsonl'
MAX_RESPONSE = 16 * 1024 * 1024
MAX_PROFILE = 65536
CHUNK = 15


def valid_url(value):
    if not isinstance(value, str) or len(value) > 2048:
        return None
    parts = urllib.parse.urlsplit(value)
    if parts.scheme != 'https' or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment:
        return None
    return value


def clean_text(value, limit):
    if not isinstance(value, str):
        return ''
    return ' '.join(value.split())[:limit]


def profile(project):
    if not isinstance(project, dict) or not release.ID.fullmatch(project.get('id', '')):
        raise ValueError('invalid project identity')
    description = clean_text(project.get('description'), 2048)
    words = description.split()
    categories = project.get('categories')
    if not isinstance(categories, list):
        categories = []
    license_info = project.get('license')
    if not isinstance(license_info, dict):
        license_info = {}
    return {'id': project['id'], 'title': clean_text(project.get('title'), 200),
            'description_excerpt': ' '.join(words[:20]), 'description_truncated': len(words) > 20 or len(description) == 2048,
            'categories': sorted({clean_text(x, 100) for x in categories[:50] if isinstance(x, str) and clean_text(x,100)}),
            'client_side': clean_text(project.get('client_side'), 40), 'server_side': clean_text(project.get('server_side'), 40),
            'license_id': clean_text(license_info.get('id'), 200),
            'source_url': valid_url(project.get('source_url')), 'issues_url': valid_url(project.get('issues_url')),
            'wiki_url': valid_url(project.get('wiki_url')), 'license_url': valid_url(license_info.get('url'))}


def select_all(rows, policy):
    selected=[]; held=0; seen=set()
    for row in rows:
        if not row.get('record_id','').split(':')[0] in ('manifest','reserve','excluded'):
            continue
        try:
            artifact_rights.assert_allowed(row,policy)
        except artifact_rights.RightsHoldError:
            held+=1; continue
        match=release.SOURCE.search(row.get('source_url',''))
        sha512=row.get('upstream_checksum')
        if not match or row.get('upstream_checksum_algorithm')!='sha512' or not isinstance(sha512,str) or not release.SHA512.fullmatch(sha512):
            continue
        project,version=(match.group(1),match.group(2)) if match.group(1) else (match.group(3),match.group(4))
        identity=(row['record_id'],row['sha256'],version)
        if identity in seen:
            raise ValueError('duplicate candidate identity')
        seen.add(identity)
        selected.append({'record_id':row['record_id'],'sha256':row['sha256'],'path':row['path'],'project':project,'version':version,'sha512':sha512})
    return sorted(selected,key=lambda r:(r['record_id'],r['sha256'],r['version'])),held


def selected_and_verified():
    rows = release.read_jsonl(release.CATALOG)
    policy = artifact_rights.load_current_policy()
    selected, held = select_all(rows, policy)
    verified = []
    archive_bytes = 0
    version_missing = version_mismatch = 0
    for row in selected:
        artifact_rights.assert_allowed(row, policy)
        path = (ROOT / row['path']).resolve()
        if not path.is_relative_to((ROOT / '.cache/mod-research/artifacts').resolve()) or not path.is_file():
            raise ValueError('candidate is missing or outside artifact cache')
        archive_bytes += path.stat().st_size
        if archive_bytes > release.MAX_ARCHIVE_TOTAL:
            raise ValueError('archive byte budget exceeded')
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != row['sha256']:
                raise ValueError('candidate SHA-256 mismatch: ' + row['record_id'])
        path = release.cache_file(row['version'])
        if not path.exists():
            version_missing += 1
            continue
        if path.stat().st_size > release.MAX_RELEASE:
            raise ValueError('cached version exceeds budget')
        cached = json.loads(path.read_text(encoding='utf-8'))
        if not release.matches(row, cached.get('version')):
            version_mismatch += 1
            continue
        verified.append(row)
    candidate_total = sum(r.get('record_id','').split(':')[0] in ('manifest','reserve','excluded') for r in rows)
    return verified, held, len(selected), candidate_total-len(selected)-held, version_missing, version_mismatch


def path_for(pid):
    if not release.ID.fullmatch(pid):
        raise ValueError('invalid project ID')
    return CACHE / (pid + '.json')


def fetch(rows):
    CACHE.mkdir(parents=True, exist_ok=True)
    missing = sorted({r['project'] for r in rows if not path_for(r['project']).exists()})
    for start in range(0, len(missing), CHUNK):
        ids = missing[start:start+CHUNK]
        url = 'https://api.modrinth.com/v2/projects?' + urllib.parse.urlencode({'ids':json.dumps(ids,separators=(',',':'))})
        req = urllib.request.Request(url, headers={'User-Agent':'EOGResearch/1.0 contact https://github.com/HZK47/Epoch-of-Genesis'})
        with urllib.request.urlopen(req, timeout=25) as response:
            final_url = urllib.parse.urlsplit(response.geturl())
            if final_url.scheme != 'https' or final_url.hostname != 'api.modrinth.com':
                raise ValueError('unexpected provider redirect')
            data = response.read(MAX_RESPONSE+1)
        if len(data)>MAX_RESPONSE:
            raise ValueError('provider response exceeds byte budget')
        items=json.loads(data)
        if not isinstance(items,list):
            raise ValueError('invalid project response')
        seen=set()
        observed=datetime.now(timezone.utc).replace(microsecond=0).isoformat()
        for item in items:
            info=profile(item)
            pid=info['id']
            if pid not in ids or pid in seen:
                raise ValueError('unexpected or duplicate project ID')
            seen.add(pid)
            content=json.dumps({'profile':info,'request_url':url,'observed_at':observed},ensure_ascii=False,sort_keys=True)+'\n'
            if len(content.encode('utf-8')) > MAX_PROFILE:
                raise ValueError('sanitized project profile too large')
            with path_for(pid).open('x',encoding='utf-8',newline='\n') as stream:
                stream.write(content)
        print('Processed', min(start+CHUNK,len(missing)), 'of',len(missing),'project IDs', flush=True)


def build(rows,held,eligible,omitted,version_missing,version_mismatch):
    identities={r['record_id']:r for r in release.read_jsonl(release.RESEARCH)}
    results=[]; overlays={}; missing=0
    for row in rows:
        path=path_for(row['project'])
        if not path.exists():
            missing+=1
            results.append({'type':'candidate','record_id':row['record_id'],'sha256':row['sha256'],'project':row['project'],'version':row['version'],'status':'project_cache_missing'})
            continue
        if path.stat().st_size>MAX_PROFILE:
            raise ValueError('cached project profile too large')
        cached=json.loads(path.read_text(encoding='utf-8'))
        info=cached['profile']
        if info['id']!=row['project']:
            raise ValueError('project cache identity mismatch')
        # Re-validate cached values as if supplied by the network.
        for field in ('source_url','issues_url','wiki_url','license_url'):
            if info.get(field) is not None and valid_url(info[field]) != info[field]:
                raise ValueError('unsafe cached URL')
        results.append({'type':'candidate','record_id':row['record_id'],'sha256':row['sha256'],'project':row['project'],'version':row['version'],'status':'ok','profile':info,'observed_at':cached['observed_at']})
        rid=row['record_id']; original=identities[rid]
        out=overlays.setdefault(rid,{k:original[k] for k in ('record_id','name','research_list','source_link','status')} | {'attempts':[],'findings':[]})
        aid='provider-profile-'+row['project']+'-20261214'
        if not any(x['attempt_id']==aid for x in out['attempts']):
            out['attempts'].append({'attempt_id':aid,'method':'provider_batch_project_metadata','target':cached['request_url'],'observed_at':cached['observed_at'],'outcome':'success','evidence':'Project ID matches a provider version and SHA-512 linked to a locally SHA-256-verified candidate.'})
            summary='Provider project metadata: '+json.dumps({k:v for k,v in info.items() if k!='id'},ensure_ascii=False,sort_keys=True,separators=(',',':'))+'.'
            out['findings'].append({'attempt_id':aid,'field':'provider_project_discovery_profile','source_url':'https://api.modrinth.com/v2/project/'+row['project'],'observed_at':cached['observed_at'],'scope':'Current provider project-level metadata; source, issue and wiki URLs are unverified leads. Categories, side declarations and license are not a legal grant or proof of an exact version, selected artifact, loader or runtime behavior. Description is a short attributed excerpt.','summary':summary})
    coverage={'type':'coverage','schema':'eog-project-profiles/v1','catalog_candidates':eligible+held+omitted,'eligible_candidates':eligible,'not_eligible_candidates':omitted,'rights_held_skipped':held,'version_cache_missing':version_missing,'version_mismatch':version_mismatch,'project_cache_missing':missing,'candidate_rows':len(results),'candidate_rows_by_list':dict(sorted(collections.Counter(r['record_id'].split(':')[0] for r in results).items())),'research_records':len(overlays),'scope':'Current provider project metadata linked through a verified candidate; no selected versions or runtime results. Links and license declarations require independent review.', 'scan_incomplete':bool(held or omitted or version_missing or version_mismatch or missing)}
    return [coverage]+results,[overlays[k] for k in sorted(overlays)]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--fetch',action='store_true'); group.add_argument('--write',action='store_true'); group.add_argument('--check',action='store_true')
    args=parser.parse_args()
    try:
        if args.fetch:
            catalog=release.read_jsonl(release.CATALOG)
            selected,_=select_all(catalog,artifact_rights.load_current_policy())
            release.fetch(selected)
        data=selected_and_verified()
        if args.fetch:
            fetch(data[0]); return 0
        report,batch=build(*data)
        encode=lambda records: ''.join(json.dumps(r,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for r in records)
        report_text,batch_text=encode(report),encode(batch)
        if args.write:
            REPORT.write_text(report_text,encoding='utf-8',newline='\n'); BATCH.write_text(batch_text,encoding='utf-8',newline='\n')
            print('Wrote',len(report)-1,'candidate profiles and',len(batch),'research records.')
        else:
            if REPORT.read_text(encoding='utf-8').replace('\r\n','\n')!=report_text or BATCH.read_text(encoding='utf-8').replace('\r\n','\n')!=batch_text:
                raise ValueError('Project profile report or batch is stale')
            print('Project profile report and batch match cached provider inputs.')
        return 0
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print('ERROR:',exc,file=sys.stderr); return 1

if __name__=='__main__':
    raise SystemExit(main())
