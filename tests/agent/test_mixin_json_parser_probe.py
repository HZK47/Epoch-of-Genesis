"""Safety and recorded-evidence tests; candidate mod classes are never executed."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'tools/agent'))
import mixin_json_parser_probe as probe


class MixinJsonProbeTests(unittest.TestCase):
    def setUp(self):
        parent = ROOT/'.tmp'; parent.mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(prefix='mixin-json-tests-', dir=parent)
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)

    def test_rights_hold_is_checked_before_any_artifact_is_opened(self):
        case = {'manifest:000001': ('a'*64, 'mixin.json')}
        rows = [{'record_id':'manifest:000001','sha256':'a'*64}]
        with patch.object(probe, 'CASES', case), \
             patch.object(probe.artifact_rights, 'assert_allowed', side_effect=ValueError('held')), \
             patch.object(probe, 'checked', side_effect=AssertionError('opened held input')):
            with self.assertRaisesRegex(ValueError, 'held'):
                probe.select_rows(rows, {})

    def test_missing_or_ambiguous_candidate_fails_closed(self):
        case = {'manifest:000001': ('a'*64, 'mixin.json')}
        row = {'record_id':'manifest:000001','sha256':'a'*64}
        with patch.object(probe, 'CASES', case):
            for rows in ([], [row, row]):
                with self.assertRaisesRegex(ValueError, 'missing or ambiguous'):
                    probe.select_rows(rows, {})

    def test_hash_and_path_are_checked(self):
        f = self.base/'test'; f.write_bytes(b'content')
        self.assertEqual(f.resolve(), probe.checked(self.base.resolve(), 'test', hashlib.sha256(b'content').hexdigest()))
        with self.assertRaisesRegex(ValueError, 'hash differs'):
            probe.checked(self.base.resolve(), 'test', '0'*64)
        with tempfile.TemporaryDirectory(prefix='mixin-sibling-', dir=self.base.parent) as other:
            sibling = Path(other)/'outside'; sibling.write_bytes(b'outside')
            with self.assertRaisesRegex(ValueError, 'outside project'):
                probe.checked(self.base.resolve(), '../'+Path(other).name+'/outside', '0'*64)

    def test_zip_entry_bytes_and_missing_entry(self):
        path = self.base/'test.jar'
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('mixin.json', '{"mixins":[]}')
        self.assertEqual(b'{"mixins":[]}', probe.config_bytes(path, 'mixin.json'))
        with self.assertRaisesRegex(ValueError, 'missing'):
            probe.config_bytes(path, 'absent.json')

    def test_oversize_config_is_rejected(self):
        path = self.base/'oversize.jar'
        with zipfile.ZipFile(path, 'w') as z:
            z.writestr('mixin.json', b'x'*(probe.MAX_ENTRY+1))
        with self.assertRaisesRegex(ValueError, 'oversized'):
            probe.config_bytes(path, 'mixin.json')

    def test_report_records_exact_cases_and_scope(self):
        report = json.loads(probe.OUT.read_text(encoding='utf-8'))
        cases = {row['record_id']:row for row in report['results']}
        self.assertEqual(set(probe.CASES), set(cases))
        self.assertEqual(probe.MIXIN_SHA, report['mixin_sha256'])
        self.assertIn('not full MixinConfig deserialization', report['scope'])
        self.assertEqual(['ItemEntityMixin'], cases['manifest:001210']['parser_result']['config']['mixins'])
        client = cases['manifest:001213']['parser_result']['config']['client']
        self.assertEqual(1, sum(x is None for x in client))
        for identity, (digest, entry) in probe.CASES.items():
            self.assertEqual((digest, entry), (cases[identity]['sha256'], cases[identity]['entry']))


if __name__ == '__main__': unittest.main()
