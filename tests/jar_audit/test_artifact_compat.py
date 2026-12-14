"""Conservative pairwise mod-declaration checks."""
import importlib.util
import hashlib
import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT / 'tools/agent'))
spec = importlib.util.spec_from_file_location('artifact_compat', ROOT / 'tools/agent/artifact_compat.py')
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def artifact(name, mod_id, version, deps=None):
    return {'record_id': name, 'sha256': hashlib.sha256(name.encode()).hexdigest(), 'source_url': 'https://example.org/' + name,
            'dependency_metadata_source': 'META-INF/neoforge.mods.toml',
            'declared_mod_versions': {mod_id: version}, 'declared_dependencies': {mod_id: deps or []}}


class ArtifactCompatibilityTests(unittest.TestCase):
    def test_numeric_intervals_and_unsupported_versions(self):
        cases = [('2101.1.28','[2101.1.35,)',False), ('2101.1.35','[2101.1.35,)',True),
                 ('1.2.0','[1.2]',True), ('1.2','(1.2,2.0]',False),
                 ('2.0','(1.2,2.0]',True), ('2.0','(,2.0)',False),
                 ('1.9.9','[,1.9.9]',True), ('1.9.11','[,1.9.9]',False),
                 ('1.0-beta','[1.0,)',None), ('1.0','1.0',None),
                 ('1.0','[1.0,2.0),(3.0,4.0]',None), ('1.0','[broken,)',None), ('1.0','(1.0,1.0]',None),
                 ('12345678901234567890','[1,)',None), ('𝟚','[2]',None),
                 ('${file.jarVersion}','*',True), ('1.0',None,True)]
        for version, expression, expected in cases:
            with self.subTest(version=version, expression=expression):
                self.assertEqual(expected, mod.in_range(version, expression))

    def test_candidate_alternatives_and_dependency_types(self):
        deps = [{'modId':'lib', 'versionRange':'[2,)'},
                {'modId':'opt', 'type':'OPTIONAL', 'versionRange':'[3,)'},
                {'modId':'bad', 'type':'incompatible', 'versionRange':'(,2]'},
                {'modId':'warn', 'type':'discouraged'},
                {'modId':'missing', 'type':'required'},
                {'modId':'weird', 'type':'required', 'versionRange':'[1.0-beta,)'}]
        rows = [artifact('source','main','1',deps), artifact('lib-old','lib','1'),
                artifact('lib-new','lib','2'), artifact('opt','opt','2'),
                artifact('bad','bad','2'), artifact('warn','warn','1'),
                artifact('weird','weird','1')]
        out = [r for r in mod.build(rows) if r['source_record_id']=='source']
        statuses = {(r['dependency_mod_id'], (r['target'] or {}).get('record_id')):r['status'] for r in out}
        self.assertEqual('outside_declared_range_if_present', statuses[('lib','lib-old')])
        self.assertEqual('within_declared_range', statuses[('lib','lib-new')])
        self.assertEqual('outside_declared_range_if_present', statuses[('opt','opt')])
        self.assertEqual('declared_incompatible_if_present', statuses[('bad','bad')])
        self.assertEqual('discouraged_if_present', statuses[('warn','warn')])
        self.assertEqual('candidate_unobserved', statuses[('missing',None)])
        self.assertEqual('range_unknown', statuses[('weird','weird')])
        self.assertEqual('BOTH', next(r for r in out if r['dependency_mod_id']=='opt')['declared_side'] or 'BOTH')

    def test_forge_and_unknown_metadata_do_not_use_neoforge_rules(self):
        source = artifact('forge', 'main', '1', [{'modId':'lib', 'mandatory':False}])
        source['dependency_metadata_source'] = 'META-INF/mods.toml'
        target = artifact('neo', 'lib', '1')
        self.assertEqual('loader_scope_unknown', mod.build([source, target])[0]['status'])
        second = artifact('forge2', 'lib', '2')
        second['dependency_metadata_source'] = 'META-INF/mods.toml'
        duplicates = [r for r in mod.build([target, second]) if r['dependency_type']=='duplicate_mod_id']
        self.assertEqual('duplicate_mod_id_loader_unknown', duplicates[0]['status'])

    def test_duplicate_mod_ids_are_unselected_candidates(self):
        rows = [artifact('old','library','1'), artifact('new','library','2')]
        result = mod.build(rows)
        self.assertEqual(1, len(result))
        self.assertEqual('duplicate_mod_id_if_both_selected', result[0]['status'])
        self.assertEqual({'old','new'}, {result[0]['source_record_id'], result[0]['target']['record_id']})

    def test_multiple_mods_in_same_jar_are_considered(self):
        row = artifact('bundle', 'first', '1', [{'modId':'second', 'versionRange':'[2]'}])
        row['declared_mod_versions']['second'] = '2'
        result = mod.build([row])
        self.assertEqual('within_declared_range', result[0]['status'])
        self.assertEqual('bundle', result[0]['target']['record_id'])

    def test_generated_report_matches_catalog(self):
        import json
        catalog = [json.loads(x) for x in (ROOT / 'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines()]
        report = [json.loads(x) for x in (ROOT / 'docs/research/artifact-compatibility.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertEqual('rights_hold_coverage',report[0]['type'])
        self.assertEqual(mod.build(catalog), report[1:])

    def test_real_ftb_alternatives_and_determinism(self):
        import json
        rows = [json.loads(x) for x in (ROOT / 'docs/research/artifact-catalog.jsonl').read_text(encoding='utf-8').splitlines()]
        first = mod.build(rows)
        self.assertEqual(first, mod.build(list(reversed(rows))))
        matches = [r for r in first if r['source_record_id']=='manifest:000096' and r['dependency_mod_id']=='ftblibrary']
        outcomes = {r['target']['declared_version']:r['status'] for r in matches}
        self.assertEqual('outside_declared_range_if_present', outcomes['2101.1.28'])
        self.assertEqual('within_declared_range', outcomes['2101.1.35'])


if __name__ == '__main__':
    unittest.main()
