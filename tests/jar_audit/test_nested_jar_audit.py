import hashlib
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import warnings
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import nested_jar_audit as audit


def archive(entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for name, content in entries:
            z.writestr(name, content)
    return out.getvalue()


class NestedAuditTests(unittest.TestCase):
    def setUp(self):
        (ROOT / '.tmp').mkdir(exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=ROOT / '.tmp', prefix='nested-audit-')
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / 'parent.jar'

    def row(self, content):
        self.path.write_bytes(content)
        return {'record_id':'test:1','name':'Fixture','path':str(self.path),
                'sha256':hashlib.sha256(content).hexdigest(),'source_url':'https://example.org/a.jar'}

    def test_outer_native_bundle_is_visible_and_marks_scan_incomplete(self):
        row = self.row(archive([('libs/ffmpeg-windows.zip', b'not read')]))
        result = audit.inspect_parent(row)
        self.assertTrue(result['scan_incomplete'])
        self.assertEqual(result['outer_uninspected_native_bundles'], ['libs/ffmpeg-windows.zip'])

    def test_outer_mapping_table_marks_scan_incomplete(self):
        row = self.row(archive([('mappings/mappings.tiny', b'not read')]))
        result = audit.inspect_parent(row)
        self.assertTrue(result['scan_incomplete'])
        self.assertEqual(result['outer_uninspected_bulk_data'], ['mappings/mappings.tiny'])

    def test_towntalk_sound_manifest_is_uninspected_and_incomplete(self):
        name = 'respack/assets/minecolonies/sounds.json'
        row = self.row(archive([(name, b'not read')]))
        original_open = zipfile.ZipFile.open
        def guarded_open(archive_file, member, *args, **kwargs):
            path = member.filename if isinstance(member, zipfile.ZipInfo) else member
            if path == name: raise AssertionError('Sound manifest was opened')
            return original_open(archive_file, member, *args, **kwargs)
        with patch.object(zipfile.ZipFile, 'open', new=guarded_open):
            result = audit.inspect_parent(row)
        self.assertTrue(result['scan_incomplete'])
        self.assertEqual(result['outer_uninspected_bulk_data'], [name])

    def test_nested_metadata_digest_and_declaration(self):
        nested = archive([('META-INF/neoforge.mods.toml',b'[[mods]]\nmodId="nested"\nversion="1.0"\n')])
        declaration = {'jars':[{'path':'META-INF/jarjar/nested.jar','identifier':{'group':'example','artifact':'nested'},'version':{'range':'[1,)', 'artifactVersion':'1.0'}}]}
        row = self.row(archive([('META-INF/jarjar/nested.jar',nested),('META-INF/jarjar/metadata.json',json.dumps(declaration))]))
        result = audit.inspect_parent(row); item = result['nested'][0]
        self.assertFalse(result['scan_incomplete'])
        self.assertEqual(item['sha256'],hashlib.sha256(nested).hexdigest())
        self.assertEqual(item['metadata']['META-INF/neoforge.mods.toml']['mods'][0]['modId'],'nested')
        self.assertEqual(item['declaration']['identifier']['artifact'],'nested')

    def test_absent_declared_jar_is_incomplete(self):
        row = self.row(archive([('META-INF/jarjar/metadata.json',json.dumps({'jars':[{'path':'missing.jar'}]}))]))
        result = audit.inspect_parent(row)
        self.assertTrue(result['scan_incomplete']); self.assertIn('missing.jar',result['declaration_errors'][0])

    def test_non_object_metadata_is_reported(self):
        row = self.row(archive([('META-INF/jarjar/metadata.json', b'[]')]))
        result = audit.inspect_parent(row)
        self.assertTrue(result['scan_incomplete']); self.assertTrue(result['declaration_errors'])

    def test_duplicate_documentation_inside_nested_archive_is_reported(self):
        with warnings.catch_warnings():
            warnings.filterwarnings('ignore', message='Duplicate name:.*', category=UserWarning)
            inner = archive([('META-INF/LICENSE.txt', b'first'), ('META-INF/LICENSE.txt', b'second')])
        result = audit.inspect_parent(self.row(archive([('inner.jar', inner)])))
        self.assertEqual(result['nested'][0]['duplicate_documentation_entries'], {'META-INF/LICENSE.txt': 2})
        self.assertFalse(result['scan_incomplete'])

    def test_native_bundle_is_visible_and_marks_scan_incomplete(self):
        inner = archive([('natives/lib/package.zip.l4z', b'uninspected')])
        result = audit.inspect_parent(self.row(archive([('inner.jar', inner)])))
        self.assertEqual(result['nested'][0]['uninspected_native_bundles'], ['natives/lib/package.zip.l4z'])
        self.assertTrue(result['scan_incomplete'])

    def test_invalid_nested_archive_is_not_silent(self):
        result = audit.inspect_parent(self.row(archive([('bad.jar',b'not a jar')])))
        self.assertTrue(result['scan_incomplete']); self.assertTrue(result['nested'][0]['errors'])

    def test_nested_archive_limit_is_reported(self):
        row = self.row(archive([('inner.jar',archive([('file',b'x')]))]))
        with patch.object(audit,'MAX_NESTED',1): result = audit.inspect_parent(row)
        self.assertTrue(result['scan_incomplete']); self.assertIsNone(result['nested'][0]['sha256'])

    def test_nested_class_budget_reports_skipped_classes(self):
        fake = b'\xca\xfe\xba\xbe\x00\x00\x00\x41\x00\x01'
        row = self.row(archive([('one.jar', archive([('A.class', fake), ('B.class', fake)]))]))
        with patch.object(audit, 'MAX_CLASSES', 1): result = audit.inspect_parent(row)
        scan = result['nested'][0]['class_scan']
        self.assertEqual(scan['scanned'], 1); self.assertEqual(scan['skipped_due_to_limits'], 1)
        self.assertTrue(result['scan_incomplete'])

    def test_second_level_archive_is_not_claimed_inspected(self):
        row = self.row(archive([('one.jar',archive([('two.jar',archive([]))]))]))
        result = audit.inspect_parent(row)
        self.assertTrue(result['scan_incomplete']); self.assertEqual(result['nested'][0]['nested_archives'],['two.jar'])

    def test_changed_or_untrusted_parent_hash_rejected(self):
        row = self.row(archive([])); row['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError,'hash mismatch'): audit.inspect_parent(row)

    def test_shared_coordinates_do_not_claim_compatibility(self):
        declaration = {'identifier':{'group':'dev.example','artifact':'library'},'version':{'artifactVersion':'1.0','range':'[1,)'}}
        child = {'declaration':declaration,'path':'inner.jar','sha256':'a' * 64}
        rows = [{'record_id':'test:1','parent_sha256':'1'*64,'nested':[child]},
                {'record_id':'test:2','parent_sha256':'2'*64,'nested':[child]}]
        shared = audit.find_shared(rows)
        self.assertEqual(len(shared),1); self.assertEqual(len(shared[0]['instances']),2)
        self.assertIn('not evidence of a conflict',shared[0]['interpretation'])
        rows[1]['parent_sha256'] = rows[0]['parent_sha256']
        self.assertEqual(audit.find_shared(rows),[])

    def test_invalid_class_is_recorded(self):
        row = self.row(archive([('one.jar',archive([('Invalid.class',b'bad')]))]))
        result = audit.inspect_parent(row)
        self.assertTrue(result['scan_incomplete']); self.assertEqual(result['nested'][0]['class_scan']['scanned'],0)
        self.assertTrue(result['nested'][0]['errors'])


if __name__ == '__main__': unittest.main()
