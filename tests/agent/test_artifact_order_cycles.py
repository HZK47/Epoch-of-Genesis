import contextlib
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools' / 'agent'))
import artifact_order_cycles as subject


def row(record, sha, mod, dependencies=()):
    return {'record_id': record, 'sha256': hashlib.sha256(sha.encode()).hexdigest(), 'source_url': 'https://example.com/' + record,
            'name': record, 'mod_ids': [mod], 'dependency_metadata_source': 'META-INF/neoforge.mods.toml',
            'declared_dependencies': {mod: list(dependencies)}}


def dep(target, order, side='BOTH', kind='required'):
    return {'modId': target, 'ordering': order, 'side': side, 'type': kind, 'versionRange': '[1,)'}


class OrderingCyclesTest(unittest.TestCase):
    def test_before_after_cycle_and_side_evidence(self):
        rows = [row('A', 'sha_a', 'a', [dep('b', 'BEFORE')]),
                row('B', 'sha_b', 'b', [dep('a', 'BEFORE', 'CLIENT', 'optional')])]
        report = subject.analyze(rows, 'digest')
        summary, edges = report[0], [x for x in report if x['type'] == 'order_edge']
        cycles = [x for x in report if x['type'] == 'possible_ordering_cycle']
        self.assertEqual(len(cycles), 1)
        self.assertEqual(cycles[0]['side'], 'CLIENT')
        self.assertEqual({x['mod_id'] for x in cycles[0]['vertices']}, {'a','b'})
        self.assertIn('not', summary['limitations'][1])
        self.assertTrue(any(x['before']['mod_id']=='a' and x['after']['mod_id']=='b' for x in edges))
        self.assertEqual(summary['cyclic_components'], {'CLIENT':1,'SERVER':0})
        rows[1]['declared_dependencies']['b'] = [dep('a', 'AFTER')]
        self.assertEqual(subject.analyze(rows, 'digest')[0]['cycle_witnesses'], 0)

    def test_side_disjoint_and_unobserved_are_not_conflicts(self):
        rows = [row('A','sha_a','a',[dep('b','BEFORE','CLIENT'), dep('missing','AFTER')]),
                row('B','sha_b','b',[dep('a','BEFORE','SERVER')])]
        summary = subject.analyze(rows, 'x')[0]
        self.assertEqual(summary['cycle_witnesses'], 0)
        self.assertEqual(summary['counts']['ordered_declarations_without_observed_provider'], 1)

    def test_alternative_artifacts_cannot_form_single_cycle(self):
        rows = [row('A','sha1','a',[dep('b','BEFORE')]),
                row('B','sha2','b',[dep('c','BEFORE')]),
                row('A','sha3','c',[dep('a','BEFORE')])]
        summary = subject.analyze(rows, 'x')[0]
        self.assertEqual(summary['cycle_witnesses'], 0)
        self.assertGreater(summary['counts']['incompatible_alternative_edges_suppressed'], 0)

    def test_alternatives_in_separate_edges_are_rejected_in_a_cycle(self):
        rows = [row('A','sha1','a',[dep('b','BEFORE')]),
                row('B','sha2','b',[dep('c','BEFORE')]),
                row('A','sha3','c',[dep('d','BEFORE')]),
                row('D','sha4','d',[dep('a','BEFORE')])]
        summary = subject.analyze(rows, 'x')[0]
        self.assertEqual(summary['cycle_witnesses'], 0)
        self.assertGreater(summary['counts']['incompatible_alternative_paths_suppressed'], 0)

    def test_length_and_expansion_limits_are_reported(self):
        rows = [row('A','sha1','a',[dep('b','BEFORE')]),
                row('B','sha2','b',[dep('a','BEFORE')])]
        with patch.dict(subject.LIMITS, {'cycle_length':1}):
            summary = subject.analyze(rows, 'x')[0]
        self.assertTrue(summary['scan_incomplete'])
        self.assertGreater(summary['budget_used']['length_limited_paths'], 0)
        with patch.dict(subject.LIMITS, {'expansions':0}):
            summary = subject.analyze(rows, 'x')[0]
        self.assertTrue(summary['budget_used']['expansion_limit_reached'])

    def test_unowned_or_disagreeing_metadata_does_not_form_an_edge(self):
        a=row('A','sha_a','a'); b=row('B','sha_b','b')
        a['declared_dependencies']['ghost']=[dep('b','BEFORE')]
        result=subject.analyze([a,b],'digest')
        self.assertFalse(any(x['type']=='order_edge' for x in result))
        self.assertEqual(result[0]['counts']['unmatched_owner_groups'],1)
        self.assertEqual(result[0]['unowned_dependency_tables'][0]['declaring_mod_id'],'ghost')
        a['declared_mod_versions']={'other':'1'}
        a['declared_dependencies']={'a':[dep('b','BEFORE')]}
        result=subject.analyze([a,b],'digest')
        self.assertFalse(any(x['type']=='order_edge' for x in result))
        self.assertEqual(result[0]['counts']['inconsistent_owner_metadata_ids'],1)

    def test_invalid_shapes_and_unsupported_are_visible(self):
        rows = [row('A','sha1','a',[dep('b','BEFORE',kind='incompatible')]),
                row('B','sha2','b')]
        summary = subject.analyze(rows, 'x')[0]
        self.assertTrue(summary['scan_incomplete'])
        self.assertEqual(summary['counts']['unsupported_ordered_declarations'], 1)
        with self.assertRaisesRegex(ValueError,'duplicate candidate'):
            subject.analyze([rows[0],rows[0]], 'x')

    def test_write_check_crlf_and_changed_catalog(self):
        rows = [row('A','sha1','a',[dep('b','BEFORE')]),
                row('B','sha2','b',[dep('a','BEFORE')])]
        with tempfile.TemporaryDirectory() as dirname:
            catalog, output = Path(dirname)/'catalog.jsonl', Path(dirname)/'out.jsonl'
            catalog.write_text(''.join(json.dumps(x)+'\n' for x in rows),encoding='utf-8')
            with patch.object(subject,'CATALOG',catalog), patch.object(subject,'OUTPUT',output):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(subject.main(['--write']),0)
                result = output.read_bytes()
                output.write_bytes(result.replace(b'\n',b'\r\n'))
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(subject.main(['--check']),0)
                catalog.write_text(json.dumps(rows[0])+'\n',encoding='utf-8')
                with contextlib.redirect_stderr(io.StringIO()):
                    self.assertEqual(subject.main(['--check']),1)

if __name__ == '__main__':
    unittest.main()
