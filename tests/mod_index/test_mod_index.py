"""Independent, read-only regression checks for the mod research index."""
import collections
import csv
import hashlib
import importlib.util
import io
import json
import os
import re
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
RESEARCH = ROOT / 'docs' / 'research'
OUTPUTS = ('mod-index.jsonl', 'mod-index.sources.json', 'mod-index-unresolved.jsonl')


def source_snapshot(raw):
    # Match the published LF-canonical hashing contract across Git checkouts.
    data = raw.replace(b'\r\n', b'\n')
    reader = csv.DictReader(io.StringIO(data.decode('utf-8-sig'), newline=''))
    columns = reader.fieldnames
    previous = reader.line_num
    rows = []
    for fields in reader:
        rows.append((dict(fields), previous + 1, reader.line_num))
        previous = reader.line_num
    return {'rows': rows, 'columns': columns, 'bytes': data,
            'sha256_lf_canonical': hashlib.sha256(data).hexdigest()}


def references(value):
    if isinstance(value, dict):
        if isinstance(value.get('source'), dict) and isinstance(value.get('fields'), dict):
            yield value
        for child in value.values():
            yield from references(child)
    elif isinstance(value, list):
        for child in value:
            yield from references(child)


class ModIndexIntegrityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.metadata = json.loads((RESEARCH / OUTPUTS[1]).read_text(encoding='utf-8'))
        with (RESEARCH / OUTPUTS[0]).open(encoding='utf-8') as handle:
            cls.entries = [json.loads(line) for line in handle]
        with (RESEARCH / OUTPUTS[2]).open(encoding='utf-8') as handle:
            cls.unresolved = [json.loads(line) for line in handle]
        cls.sources = {}
        for table in cls.metadata['source_tables'].values():
            path = ROOT / table['path']
            cls.sources[table['path']] = source_snapshot(path.read_bytes())
        cls.by_id = {entry['record_id']: entry for entry in cls.entries}

    def test_lf_and_crlf_sources_have_identical_canonical_content(self):
        lf = b'Name,Notes\nAlpha,"first\nsecond"\nBeta,single\n'
        windows = lf.replace(b'\n', b'\r\n')
        first, second = source_snapshot(lf), source_snapshot(windows)
        self.assertEqual(first, second)
        self.assertEqual(first['rows'][0], ({'Name': 'Alpha', 'Notes': 'first\nsecond'}, 2, 3))

    def test_generator_load_csv_accepts_crlf_inside_quoted_multiline_fields(self):
        path = ROOT / 'tools/agent/mod_index.py'
        spec = importlib.util.spec_from_file_location('eog_mod_index_test', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        staging = ROOT / '.tmp'
        staging.mkdir(exist_ok=True)
        lf = b'Name,Notes\nAlpha,"first\nsecond"\nBeta,single\n'
        with tempfile.TemporaryDirectory(prefix='mod-index-newlines-', dir=staging) as directory:
            fixture = Path(directory) / 'fixture.csv'
            with mock.patch.object(module, 'BASE', Path(directory)):
                fixture.write_bytes(lf)
                first = module.load_csv(fixture.name)
                fixture.write_bytes(lf.replace(b'\n', b'\r\n'))
                second = module.load_csv(fixture.name)
        self.assertEqual(first, second)
        self.assertEqual(first['records'][0]['fields']['Notes'], 'first\nsecond')
        self.assertEqual((first['records'][0]['source']['line_start'],
                          first['records'][0]['source']['line_end']), (2, 3))

    def test_list_rows_and_atlas_coverage(self):
        self.assertEqual(len(self.by_id), len(self.entries), 'duplicate record IDs')
        groups = {'manifest': 'mod_manifest.csv', 'excluded': 'mods_excluded.csv',
                  'reserve': 'mods_reserve.csv'}
        for group, filename in groups.items():
            source = self.sources['docs/spec/csv/' + filename]['rows']
            selected = [entry for entry in self.entries if entry['research_list'] == group]
            self.assertEqual(len(selected), len(source))
            self.assertEqual({entry['list_entry']['source']['record'] for entry in selected},
                             set(range(1, len(source) + 1)))
            for entry in selected:
                self.assertEqual(entry['name'], entry['list_entry']['fields']['Mod'])
                self.assertEqual(entry['record_id'],
                                 f"{group}:{entry['list_entry']['source']['record']:06d}")
                if group == 'manifest':
                    atlas = entry['atlas_entry']['fields']
                    self.assertEqual((atlas['Mod'], atlas['Link']),
                                     (entry['name'], entry['list_entry']['fields']['Link']))
                else:
                    self.assertIsNone(entry['atlas_entry'])
        manifest = [entry for entry in self.entries if entry['research_list'] == 'manifest']
        self.assertEqual(len(manifest), len(self.sources['docs/spec/csv/atlas_mods.csv']['rows']))
        self.assertEqual({entry['atlas_entry']['source']['record'] for entry in manifest},
                         set(range(1, len(manifest) + 1)))

    def test_original_fields_line_spans_and_complete_source_coverage(self):
        seen = set()
        refs = list(references(self.entries)) + list(references(self.unresolved))
        for ref in refs:
            source = ref['source']
            path, number = source['path'], source['record']
            table = self.sources[path]
            fields, first, last = table['rows'][number - 1]
            self.assertEqual(ref['fields'], fields, (path, number))
            self.assertEqual((source['line_start'], source['line_end']), (first, last), (path, number))
            self.assertEqual(source['sha256_lf_canonical'], table['sha256_lf_canonical'], (path, number))
            seen.add((path, number))
        # Supplemental design sources may contain rows without any mod mention.
        core = {'mod_manifest.csv', 'mods_excluded.csv', 'mods_reserve.csv',
                'atlas_mods.csv', 'atlas_dependencies.csv', 'atlas_connections.csv',
                'atlas_system_members.csv', 'mod_changes.csv', 'config_changes.csv',
                'requirements.csv'}
        expected = {(path, number) for path, table in self.sources.items()
                    if Path(path).name in core for number in range(1, len(table['rows']) + 1)}
        self.assertTrue(expected.issubset(seen), 'core source row absent from index and unresolved references')
        atlas_path = 'docs/spec/csv/atlas_mods.csv'
        atlas = self.sources[atlas_path]
        candidates = [(fields, first, last) for fields, first, last in atlas['rows'] if last > first]
        self.assertTrue(candidates, 'expected at least one multiline source record')
        fields, first, last = candidates[0]
        lines = atlas['bytes'].decode('utf-8-sig').splitlines(keepends=True)
        parsed = list(csv.reader(io.StringIO(''.join(lines[first - 1:last]), newline='')))
        self.assertEqual(parsed, [[fields[column] for column in atlas['columns']]])

    def test_relationships_preserve_direction_and_all_rows(self):
        manifest = {entry['name']: entry for entry in self.entries if entry['research_list'] == 'manifest'}
        dep_path = 'docs/spec/csv/atlas_dependencies.csv'
        conn_path = 'docs/spec/csv/atlas_connections.csv'
        systems_path = 'docs/spec/csv/atlas_system_members.csv'
        outgoing, incoming, connections, systems = (collections.Counter() for _ in range(4))
        for entry in self.entries:
            name = entry['name']
            for row in entry['dependencies_outgoing']:
                self.assertEqual(row['fields']['Mod'], name)
                outgoing[row['source']['record']] += 1
            for row in entry['dependencies_incoming']:
                self.assertEqual((row['fields']['Depends on'], row['fields']['In pack']), (name, 'Yes'))
                incoming[row['source']['record']] += 1
            for connection in entry['connections']:
                endpoint = connection['endpoint']
                self.assertIn(endpoint, ('A', 'B'))
                self.assertEqual(connection['source_row']['fields']['Mod ' + endpoint], name)
                connections[(connection['source_row']['source']['record'], endpoint)] += 1
            for row in entry['pack_systems']:
                self.assertEqual(row['fields']['Mod'], name)
                systems[row['source']['record']] += 1
        deps = self.sources[dep_path]['rows']
        self.assertEqual(outgoing, collections.Counter(range(1, len(deps) + 1)))
        expected_incoming = [i for i, (row, _, _) in enumerate(deps, 1)
                             if row['In pack'] == 'Yes' and row['Depends on'] in manifest]
        self.assertEqual(incoming, collections.Counter(expected_incoming))
        self.assertEqual(connections, collections.Counter(
            (i, endpoint) for i in range(1, len(self.sources[conn_path]['rows']) + 1)
            for endpoint in ('A', 'B')))
        self.assertEqual(systems, collections.Counter(range(1, len(self.sources[systems_path]['rows']) + 1)))

    def test_name_collisions_are_flagged_without_merging(self):
        exact, folded = collections.defaultdict(list), collections.defaultdict(list)
        for entry in self.entries:
            exact[entry['name']].append(entry['record_id'])
            folded[entry['name'].casefold()].append(entry['record_id'])
        for entry in self.entries:
            name = entry['name']
            self.assertEqual(entry['identity_ambiguity']['exact_name_record_ids'],
                             exact[name] if len(exact[name]) > 1 else [])
            self.assertEqual(entry['identity_ambiguity']['casefold_name_record_ids'],
                             folded[name.casefold()] if len(folded[name.casefold()]) > 1 else [])
        for name in ('Clumps', 'Paper Doll', 'Dynamic Lights'):
            self.assertEqual(len(exact[name]), 2)
            links = {self.by_id[key]['list_entry']['fields']['Link'] for key in exact[name]}
            self.assertEqual(len(links), 2, name)
        self.assertEqual(len(exact['Mindful Darkness']), 2)
        self.assertEqual(len(folded['advent of ascension']), 2)

    def test_optional_design_mentions_are_labeled_and_source_grounded(self):
        exact = collections.Counter(entry['name'] for entry in self.entries)
        folded = collections.Counter(entry['name'].casefold() for entry in self.entries)
        total = 0
        entries_with_mentions = 0
        for entry in self.entries:
            name = entry['name']
            mentions = entry.get('possible_design_mentions', [])
            if mentions:
                entries_with_mentions += 1
                self.assertEqual(exact[name], 1, name)
                self.assertEqual(folded[name.casefold()], 1, name)
                self.assertGreaterEqual(sum(character.isalnum() for character in name), 5)
            self.assertEqual(entry['research_analysis']['possible_design_mention_count'], len(mentions))
            seen = set()
            for mention in mentions:
                self.assertEqual(mention['matched_literal'], name)
                self.assertIn('unverified', mention['interpretation'].lower())
                source = mention['source_row']
                self.assertIn(Path(source['source']['path']).name,
                              ('design_items.csv', 'spec_tables.csv', 'custom_content.csv'))
                field = mention['matched_field']
                self.assertIn(field, source['fields'])
                self.assertRegex(source['fields'][field], re.compile(r'(?<!\w)' + re.escape(name) + r'(?!\w)'))
                key = (source['source']['path'], source['source']['record'], field)
                self.assertNotIn(key, seen)
                seen.add(key)
                total += 1
        self.assertGreater(total, 0, 'expected at least one lexical reference in this snapshot')
        self.assertEqual(self.metadata['possible_design_mentions']['matched_fields'], total)
        self.assertEqual(self.metadata['possible_design_mentions']['entries_with_mentions'], entries_with_mentions)

    def test_deterministic_rebuild_check_is_read_only(self):
        before = {name: hashlib.sha256((RESEARCH / name).read_bytes()).hexdigest() for name in OUTPUTS}
        env = os.environ.copy()
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        for _ in range(2):
            result = subprocess.run([sys.executable, str(ROOT / 'tools/agent/mod_index.py'), 'build', '--check'],
                                    cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(json.loads(result.stdout)['status'], 'PASS')
        after = {name: hashlib.sha256((RESEARCH / name).read_bytes()).hexdigest() for name in OUTPUTS}
        self.assertEqual(before, after)


if __name__ == '__main__':
    unittest.main()
