"""Inventory bounded datapack and item-asset evidence from cached mod candidates.

No archive is extracted or executed. This summarizes named archive entries and
bounded recipe/tag JSON; it is not a resolved registry, recipe, or runtime test.
"""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import jar_audit
import artifact_rights

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / 'docs/research/artifact-catalog.jsonl'
OUTPUT = ROOT / 'docs/research/artifact-data-inventory.jsonl'
MAX_JSON_FILE = 512 * 1024
MAX_JSON_TOTAL = 32 * 1024 * 1024
MAX_JSON_FILES = 12_000
MAX_ERROR_DETAILS = 20
MAX_EXAMPLES = 40
MAX_VALUES = 100


def category(parts):
    if len(parts) < 4 or parts[0] != 'data':
        return None
    kind = parts[2]
    if kind in ('recipe', 'recipes'): return 'recipes'
    if kind in ('loot_table', 'loot_tables'): return 'loot_tables'
    if kind in ('tags', 'tag'): return 'tags'
    if kind in ('advancement', 'advancements'): return 'advancements'
    if kind in ('function', 'functions'): return 'functions'
    if kind in ('worldgen', 'dimension', 'dimension_type', 'structure', 'structures'):
        return 'world_generation'
    if kind in ('neoforge', 'forge') and len(parts) > 3 and parts[3] in ('biome_modifier', 'biome_modifiers', 'structure_modifier', 'structure_modifiers', 'loot_modifier', 'loot_modifiers'):
        return 'loader_modifiers'
    return 'other_data'


def bounded_counter(counter):
    return [{'value': key, 'count': value} for key, value in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[:MAX_VALUES]]


def inspect(row, policy=None):
    policy = policy if policy is not None else artifact_rights.load_current_policy()
    artifact_rights.assert_allowed(row, policy)
    path = jar_audit.local_path(row['path'])
    before = path.stat()
    with path.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    if sha != row['sha256']:
        raise ValueError('Catalog hash mismatch: ' + row['record_id'])
    categories = Counter(); namespaces = Counter(); recipe_types = Counter(); outputs = Counter(); assets = Counter()
    errors = []; error_count = attempts = parsed = skipped = used = conditioned = replacements = 0
    worldgen = []; replaced = []
    with zipfile.ZipFile(path) as archive:
        infos = archive.infolist(); jar_audit.validate_entries(infos)
        for info in sorted(infos, key=lambda x: x.filename):
            if info.is_dir(): continue
            parts = info.filename.split('/')
            if len(parts) >= 5 and parts[0] == 'assets':
                if parts[2:4] == ['textures', 'item']: assets['item_textures'] += 1
                elif parts[2:4] == ['models', 'item']: assets['item_models'] += 1
                elif parts[2] == 'items': assets['item_definitions'] += 1
            cat = category(parts)
            if cat is None: continue
            categories[cat] += 1; namespaces[parts[1]] += 1
            if cat in ('world_generation', 'loader_modifiers') and len(worldgen) < MAX_EXAMPLES:
                worldgen.append(info.filename)
            if cat not in ('recipes', 'tags') or not info.filename.endswith('.json'): continue
            if attempts >= MAX_JSON_FILES or info.file_size > MAX_JSON_FILE or used + info.file_size > MAX_JSON_TOTAL:
                skipped += 1; continue
            attempts += 1; used += info.file_size
            try:
                data = json.loads(jar_audit.read_limited(archive, info, MAX_JSON_FILE).decode('utf-8-sig'))
                if not isinstance(data, dict): raise ValueError('JSON root is not an object')
                parsed += 1
                if any(key in data for key in ('neoforge:conditions', 'forge:conditions', 'fabric:load_conditions')):
                    conditioned += 1
                if cat == 'tags' and data.get('replace') is True:
                    replacements += 1
                    if len(replaced) < MAX_EXAMPLES: replaced.append(info.filename)
                if cat == 'recipes':
                    kind = data.get('type')
                    if isinstance(kind, str) and 0 < len(kind) <= 256: recipe_types[kind] += 1
                    result = data.get('result')
                    if isinstance(result, dict): result = result.get('id', result.get('item'))
                    if isinstance(result, str) and 0 < len(result) <= 256: outputs[result] += 1
            except (ValueError, UnicodeError, zipfile.BadZipFile, RecursionError) as exc:
                error_count += 1
                if len(errors) < MAX_ERROR_DETAILS: errors.append({'entry':info.filename, 'error':str(exc)})
    after = path.stat()
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise ValueError('JAR changed during inspection')
    return {'schema':'eog-static-data-inventory/v1','record_id':row['record_id'],
            'source_url':row['source_url'],'sha256':sha,
            'data_categories':dict(sorted(categories.items())), 'data_namespaces':bounded_counter(namespaces),
            'observed_distinct_namespaces':len(namespaces), 'item_assets':dict(sorted(assets.items())),
            'recipe_types':bounded_counter(recipe_types), 'observed_distinct_recipe_types':len(recipe_types),
            'recipe_results':bounded_counter(outputs), 'observed_distinct_recipe_results':len(outputs),
            'conditional_recipe_or_tag_files':conditioned,
            'replace_true_tags':replacements, 'replace_true_tag_examples':replaced,
            'worldgen_or_modifier_examples':worldgen,
            'json_scan':{'attempted':attempts,'parsed':parsed,'skipped_due_to_limits':skipped,
                         'bytes_attempted':used,'errors':error_count,'error_examples':errors,
                         'max_files':MAX_JSON_FILES,'max_file_bytes':MAX_JSON_FILE,'max_total_bytes':MAX_JSON_TOTAL,
                         'max_values':MAX_VALUES,'max_examples':MAX_EXAMPLES},
            'scope':'Static archive entries and bounded recipe/tag JSON only; counters and examples can be incomplete. Conditions, datapack precedence, generated registries, recipes, loader selection and runtime are not resolved.'}


def build(rows):
    policy = artifact_rights.load_policy_with_backlog(rows)
    result = []
    for row in rows:
        if artifact_rights.is_held(row, policy):
            result.append({'schema':'eog-static-data-inventory/v1', 'record_id':row['record_id'],
                           'source_url':row['source_url'], 'sha256':row['sha256'],
                           'inspection_status':'rights_review_hold', 'scan_incomplete':True,
                           'data_categories':None, 'item_assets':None, 'json_scan':None,
                           'scope':'Artifact content not inspected because of a rights-review hold; data inventory is unknown.'})
        else:
            result.append(inspect(row, policy))
    return sorted(result, key=lambda x:(x['record_id'],x['sha256']))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group();group.add_argument('--write',action='store_true');group.add_argument('--check',action='store_true')
    args=parser.parse_args()
    try:
        rows=[json.loads(x) for x in CATALOG.read_text(encoding='utf-8').splitlines() if x]
        report=build(rows);text=''.join(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n' for x in report)
        if args.write:
            OUTPUT.write_text(text,encoding='utf-8',newline='\n');print('Wrote',len(report),'candidate data inventories.');return 0
        if args.check:
            if not OUTPUT.exists() or OUTPUT.read_text(encoding='utf-8').replace('\r\n','\n')!=text:
                print('Data inventory is missing or stale.',file=sys.stderr);return 1
            print('Data inventory matches the catalog and locally cached JARs.');return 0
        print(text,end='');return 0
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        print('ERROR: '+str(exc),file=sys.stderr);return 1


if __name__=='__main__':
    raise SystemExit(main())
