"""Compare two pinned chemistry candidates' recipe and item-model data, read-only."""
from __future__ import annotations
import argparse, contextlib, hashlib, json, re, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights, jar_audit
EXPECTED = {'manifest:000023': '0d32da483a4966647c4c180de09a55fabc44d84efc9335b21aabba51e0d75d38', 'manifest:000024': '61cc939c337672e6e2b903eb99c663e52bec7295d6cd93509ed8ceb13a633b0c'}
PREFIX = 'data/chemlib/recipe/crystallizing/'
OUTPUT = ROOT / 'docs/research/chemistry-crystallizing-cross-evidence.json'
NAME = re.compile(r'^[a-z0-9_]+$')

def read_recipe(data):
    obj = json.loads(data.decode('utf-8-sig'), object_pairs_hook=artifact_rights.unique_pairs, parse_constant=lambda x: (_ for _ in ()).throw(ValueError('non-finite JSON')))
    if not isinstance(obj, dict) or obj.get('type') != 'mekanism:crystallizing': raise ValueError('unexpected recipe type')
    conditions = obj.get('neoforge:conditions')
    if not isinstance(conditions, list) or not any(isinstance(x, dict) and x.get('type') == 'neoforge:mod_loaded' and x.get('modid') == 'chemlib' for x in conditions): raise ValueError('missing root ChemLib condition')
    ingredient, output = obj.get('input'), obj.get('output')
    if not isinstance(ingredient, dict) or ingredient.get('amount') != 1000 or not isinstance(output, dict): raise ValueError('unexpected chemical amount or output')
    chemical, item = ingredient.get('chemical'), output.get('id')
    if not isinstance(chemical, str) or not chemical.startswith('mekanismelements:') or not NAME.fullmatch(chemical.partition(':')[2]): raise ValueError('unexpected chemical ID')
    if not isinstance(item, str) or not item.startswith('chemlib:') or not NAME.fullmatch(item.partition(':')[2]): raise ValueError('unexpected output ID')
    return {'chemical': chemical, 'amount': ingredient['amount'], 'output': item, 'output_count': output.get('count', 1)}

def build():
    rows = [json.loads(x) for x in (ROOT / 'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines() if x]
    policy = artifact_rights.load_policy_with_backlog(rows); selected = {}
    for rid, sha in EXPECTED.items():
        matches = [r for r in rows if r.get('record_id') == rid and r.get('sha256') == sha]
        if len(matches) != 1: raise ValueError('candidate missing or ambiguous: ' + rid)
        artifact_rights.assert_allowed(matches[0], policy); selected[rid] = matches[0]
    with contextlib.ExitStack() as stack:
        archives, stats = {}, {}
        for rid, row in selected.items():
            path = jar_audit.local_path(row['path']); before = path.stat()
            stream = stack.enter_context(path.open('rb'))
            if hashlib.file_digest(stream, 'sha256').hexdigest() != EXPECTED[rid]: raise ValueError('candidate SHA-256 mismatch: ' + rid)
            stream.seek(0); z = stack.enter_context(zipfile.ZipFile(stream)); jar_audit.validate_entries(z.infolist())
            archives[rid] = z; stats[rid] = (path, before)
        elements, chemlib = archives['manifest:000024'], archives['manifest:000023']
        names = sorted(i.filename for i in elements.infolist() if i.filename.startswith(PREFIX) and i.filename.endswith('.json') and not i.is_dir())
        if len(names) != 14: raise ValueError('expected exactly 14 crystallizing recipe files')
        recipes = []
        for name in names:
            raw = jar_audit.read_limited(elements, elements.getinfo(name), jar_audit.MAX_METADATA); parsed = read_recipe(raw)
            model = 'assets/chemlib/models/item/' + parsed['output'].partition(':')[2] + '.json'
            model_raw = jar_audit.read_limited(chemlib, chemlib.getinfo(model), jar_audit.MAX_METADATA)
            recipes.append({'recipe_path': name, 'recipe_sha256': hashlib.sha256(raw).hexdigest(), **parsed, 'matching_model_path': model, 'model_sha256': hashlib.sha256(model_raw).hexdigest()})
        for path, before in stats.values():
            after = path.stat()
            if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns): raise ValueError('candidate changed during inspection')
    return {'schema': 'eog-chemistry-crystallizing-cross/v1', 'candidates': [{'record_id': rid, 'sha256': EXPECTED[rid], 'source_url': selected[rid]['source_url']} for rid in sorted(EXPECTED)], 'recipes': recipes, 'limitations': ['Exact unselected outer-JAR resources only; no mod or game code executed.', 'A matching model path does not prove item registration, effective tag or recipe loading, selection, loader behavior, or runtime chemical conservation.', 'Root mod-loaded condition presence does not establish every condition outcome or datapack precedence.']}

def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__); g = p.add_mutually_exclusive_group(required=True); g.add_argument('--write', action='store_true'); g.add_argument('--check', action='store_true'); args = p.parse_args(argv)
    try:
        value = build()
        if args.write: OUTPUT.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8', newline='\n'); print('Wrote', len(value['recipes']), 'conditional recipe/model comparisons.')
        else:
            if not OUTPUT.exists() or json.loads(OUTPUT.read_text(encoding='utf-8')) != value: raise ValueError('cross-candidate evidence missing or stale')
            print('Conditional recipe/model comparisons reproduced.')
        return 0
    except (ValueError, OSError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        print('ERROR:', str(exc), file=sys.stderr); return 1

if __name__ == '__main__': raise SystemExit(main())
