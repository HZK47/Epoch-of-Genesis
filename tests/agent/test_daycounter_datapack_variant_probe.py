"""Focused tests for the bounded day-counter variant comparison."""
import io
import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights
import daycounter_datapack_variant_probe as probe


class VariantProbeTests(unittest.TestCase):
    def test_compare_counts_changed_and_exclusive_files(self):
        got = probe.compare({'same': b'a', 'changed': b'a', 'only-jar': b'x'},
                            {'same': b'a', 'changed': b'b', 'only-pack': b'y'})
        self.assertEqual(got['counts']['common_identical'], 1)
        self.assertEqual(got['different_common_paths'], ['changed'])
        self.assertEqual(got['jar_only'], ['only-jar'])
        self.assertEqual(got['datapack_only'], ['only-pack'])

    def test_held_hash_rejected_before_archive_open(self):
        policy = {'record_ids': frozenset(), 'sha256': frozenset({probe.ZIP_SHA})}
        with patch.object(probe.zipfile, 'ZipFile', side_effect=AssertionError('opened')):
            with self.assertRaises(artifact_rights.RightsHoldError):
                probe.archive_members(ROOT, probe.ZIP_SHA, '.zip', policy)

    def test_wrong_hash_and_collision_fail_closed(self):
        temp_parent = ROOT / '.cache' / 'agent'
        temp_parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=temp_parent) as temp:
            root = Path(temp)
            directory = root / '.cache/mod-research/artifacts'
            directory.mkdir(parents=True)
            policy = {'record_ids': frozenset(), 'sha256': frozenset()}
            expected = 'a' * 64
            (directory / ('manifest-000920--' + expected + '.zip')).write_bytes(b'not zip')
            with patch.object(probe.zipfile, 'ZipFile', side_effect=AssertionError('opened')):
                with self.assertRaisesRegex(ValueError, 'digest'):
                    probe.archive_members(root, expected, '.zip', policy)
            output = io.BytesIO()
            with zipfile.ZipFile(output, 'w') as archive:
                archive.writestr('A.txt', 'one')
                archive.writestr('a.txt', 'two')
            data = output.getvalue()
            sha = hashlib.sha256(data).hexdigest()
            (directory / ('manifest-000920--' + sha + '.zip')).write_bytes(data)
            with self.assertRaisesRegex(ValueError, 'case-colliding'):
                probe.archive_members(root, sha, '.zip', policy)


if __name__ == '__main__':
    unittest.main()
