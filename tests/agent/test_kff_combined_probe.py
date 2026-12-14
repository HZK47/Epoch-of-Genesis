import hashlib
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import artifact_rights
import kff_combined_probe as probe


def zip_bytes(entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for name, data in entries: z.writestr(name, data)
    return out.getvalue()


def tiny_class(value):
    encoded = value.encode('utf-8')
    return b'\xca\xfe\xba\xbe\x00\x00\x00\x3d\x00\x02\x01' + struct.pack('>H', len(encoded)) + encoded


class KffCombinedProbeTests(unittest.TestCase):
    def setUp(self):
        temp_root = ROOT / '.tmp'; temp_root.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=temp_root, prefix='test-kff-probe-')
        self.addCleanup(self.temp.cleanup)
        name = 'META-INF/jarjar/example.jar'
        nested = zip_bytes([('META-INF/MANIFEST.MF', b'Manifest-Version: 1.0\n'), ('Example.class', tiny_class('net/neoforged/test'))])
        self.nested_sha = hashlib.sha256(nested).hexdigest()
        meta = json.dumps({'jars': [{'path': name}]}).encode('utf-8')
        outer = zip_bytes([('META-INF/MANIFEST.MF', b'Manifest-Version: 1.0\nFMLModType: LIBRARY\n'), ('META-INF/jarjar/metadata.json', meta), (name, nested)])
        self.outer_sha = hashlib.sha256(outer).hexdigest()
        self.jar = Path(self.temp.name) / 'fixture.jar'; self.jar.write_bytes(outer)
        self.policy = {'record_ids': frozenset(), 'sha256': frozenset(), 'reason': 'fixture'}
        self.outer_patch = patch.object(probe, 'OUTER_SHA', self.outer_sha); self.outer_patch.start(); self.addCleanup(self.outer_patch.stop)
        self.components_patch = patch.object(probe, 'COMPONENTS', {name: self.nested_sha}); self.components_patch.start(); self.addCleanup(self.components_patch.stop)

    def test_nested_class_scanned_without_extraction(self):
        result = probe.inspect(self.jar, self.policy)
        self.assertEqual(result['declared_nested_count'], 1)
        self.assertEqual(result['components'][0]['sha256'], self.nested_sha)
        self.assertEqual(result['components'][0]['classes_scanned'], 1)
        self.assertEqual(result['components'][0]['constant_pool_signal_class_counts']['neoforge'], 1)
        self.assertEqual(sorted(p.name for p in Path(self.temp.name).iterdir()), ['fixture.jar'])

    def test_held_outer_and_nested_hashes_stop_inspection(self):
        for blocked in (self.outer_sha, self.nested_sha):
            policy = dict(self.policy, sha256=frozenset([blocked]))
            with self.subTest(blocked=blocked), self.assertRaises(artifact_rights.RightsHoldError):
                probe.inspect(self.jar, policy)

    def test_corruption_and_class_limit_are_explicit(self):
        with patch.object(probe, 'OUTER_SHA', '0' * 64), self.assertRaisesRegex(ValueError, 'outer SHA-256 mismatch'):
            probe.inspect(self.jar, self.policy)
        with patch.object(probe, 'MAX_CLASSES', 0), self.assertRaisesRegex(ValueError, 'class count exceeds limit'):
            probe.inspect(self.jar, self.policy)


if __name__ == '__main__': unittest.main()
