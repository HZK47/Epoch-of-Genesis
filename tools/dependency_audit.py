#!/usr/bin/env python3
"""Dependency and conflict audit for Civilization, Dimensions & Genesis (requirement PKG-005).

Reads csv/mod_manifest.csv, looks up each Modrinth mod's newest NeoForge 1.21.1 file,
and reports:
  - required dependencies that are not in the pack
  - declared incompatibilities between two mods in the pack
  - side flags that contradict Modrinth's environment flags
Exit code 1 if anything new is found. CurseForge-only mods are listed for manual checking.

Usage: python3 tools/dependency_audit.py [path/to/mod_manifest.csv]
Needs network access to api.modrinth.com. No third-party packages.
"""
import csv, json, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {'User-Agent': 'cdg-pack-audit/1.0'}
LOADER = urllib.parse.quote('["neoforge"]')
GAME = urllib.parse.quote('["1.21.1"]')
# Known, accepted mismatches (same mod id on a different Modrinth page). Keep this list short and explained.
ACCEPTED = {
    ('Applied Extended Crafting', 'a2mjayzw'): 'Points at a second Extended Crafting page; the pack Extended Crafting has the same mod id',
    ('Ars Creo', 'cC0JkO8i'): 'Points at a removed page; Ars Nouveau (in the pack) is the real dependency',
    ('Not Enough Glyphs', 'cC0JkO8i'): 'Points at a removed page; Ars Nouveau (in the pack) is the real dependency',
}


def get(url):
    for attempt in range(3):  # Initial attempt and at most two retries.
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30))
        except Exception:
            time.sleep(2 * (attempt + 1))
    raise RuntimeError('failed: ' + url)


def main(path):
    rows = list(csv.DictReader(open(path, encoding='utf-8')))
    mr = {r['Link'].rstrip('/').split('/')[-1]: r for r in rows if r.get('Source') == 'Modrinth' and r.get('Link')}
    cf = [r['Mod'] for r in rows if r.get('Source') == 'CurseForge']
    projects = {}
    slugs = list(mr)
    for i in range(0, len(slugs), 100):
        for p in get('https://api.modrinth.com/v2/projects?ids=' + urllib.parse.quote(json.dumps(slugs[i:i + 100]))):
            projects[p['slug']] = p
    in_pack = {p['id'] for p in projects.values()}

    def latest(slug):
        vs = get(f'https://api.modrinth.com/v2/project/{slug}/version?loaders={LOADER}&game_versions={GAME}')
        if not vs:
            return slug, None
        rel = [v for v in vs if v['version_type'] == 'release'] or vs
        rel.sort(key=lambda v: v['date_published'], reverse=True)
        return slug, rel[0]

    with ThreadPoolExecutor(6) as ex:
        versions = dict(ex.map(latest, slugs))

    problems = []
    for slug, v in versions.items():
        name = mr[slug]['Mod']
        if v is None:
            problems.append(f'NO BUILD: {name} has no NeoForge 1.21.1 file on Modrinth')
            continue
        for d in v['dependencies']:
            pid, typ = d.get('project_id'), d['dependency_type']
            if not pid:
                continue
            if typ == 'required' and pid not in in_pack and (name, pid) not in ACCEPTED:
                problems.append(f'MISSING: {name} requires project {pid}')
            if typ == 'incompatible' and pid in in_pack:
                other = next((p['title'] for p in projects.values() if p['id'] == pid), pid)
                problems.append(f'CONFLICT: {name} is declared incompatible with {other}')
        p = projects.get(slug, {})
        side = mr[slug].get('Side', '')
        if p.get('server_side') == 'unsupported' and side == 'Both' and mr[slug].get('Area') != 'Library':
            problems.append(f'SIDE: {name} is client-only on Modrinth but marked Both')
        if p.get('client_side') == 'unsupported' and side == 'Both' and mr[slug].get('Area') != 'Library':
            problems.append(f'SIDE: {name} is server-only on Modrinth but marked Both')

    print(f'Checked {len(versions)} Modrinth mods; {len(cf)} CurseForge-only mods need the CurseForge toolchain check.')
    for k, why in ACCEPTED.items():
        print(f'ACCEPTED: {k[0]} -> {k[1]}: {why}')
    for p in problems:
        print(p)
    sys.exit(1 if problems else 0)


if __name__ == '__main__':
    from pathlib import Path
    main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / 'docs/spec/csv/mod_manifest.csv')
