"""Focused offline tests for the pinned JDT LS installer."""
import hashlib
import importlib.util
import io
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('eog_jdtls_install', HERE / 'install_jdtls.py')
installer = importlib.util.module_from_spec(spec)
spec.loader.exec_module(installer)
TMP = installer.ROOT / '.tmp'


def make_archive(entries):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w:gz') as archive:
        for name, kind, content in entries:
            item = tarfile.TarInfo(name)
            item.type = kind
            item.size = len(content) if kind == tarfile.REGTYPE else 0
            if kind in (tarfile.SYMTYPE, tarfile.LNKTYPE):
                item.linkname = 'outside'
            archive.addfile(item, io.BytesIO(content) if item.size else None)
    return stream.getvalue()


class InstallerTests(unittest.TestCase):
    def setUp(self):
        TMP.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=TMP, prefix='jdtls-test-')
        self.path = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def test_extracts_verified_archive_and_detects_modified_file(self):
        data = make_archive([('bin/launcher', tarfile.REGTYPE, b'abc')])
        files = {'bin/launcher': hashlib.sha256(b'abc').hexdigest()}
        with patch.object(installer, 'SHA256', hashlib.sha256(data).hexdigest()):
            installer.extract_verified(data, self.path / 'dist', files)
        self.assertTrue(installer.verify_install(self.path / 'dist', files)[0])
        (self.path / 'dist' / 'bin' / 'launcher').write_bytes(b'tampered')
        self.assertFalse(installer.verify_install(self.path / 'dist', files)[0])

    def test_archive_hash_mismatch_fails_before_extraction(self):
        data = make_archive([('file', tarfile.REGTYPE, b'abc')])
        with patch.object(installer, 'SHA256', '0' * 64):
            with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
                installer.extract_verified(data, self.path / 'dist', {})
        self.assertFalse((self.path / 'dist').exists())

    def test_rejects_unsafe_paths_links_and_duplicate_names(self):
        for name, kind in [('../escape', tarfile.REGTYPE), ('/absolute', tarfile.REGTYPE),
                           ('a\\b', tarfile.REGTYPE), ('C:escape', tarfile.REGTYPE),
                           ('link', tarfile.SYMTYPE), ('hardlink', tarfile.LNKTYPE)]:
            with self.subTest(name=name, kind=kind):
                data = make_archive([(name, kind, b'x')])
                with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
                    with self.assertRaises(ValueError):
                        installer.safe_members(archive)
        data = make_archive([('File', tarfile.REGTYPE, b'a'), ('file', tarfile.REGTYPE, b'b')])
        with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as archive:
            with self.assertRaisesRegex(ValueError, 'duplicate'):
                installer.safe_members(archive)

    def test_repair_replaces_corruption_and_preserves_previous_install(self):
        data = make_archive([('file', tarfile.REGTYPE, b'healthy')])
        target = self.path / 'installed'
        target.mkdir()
        (target / 'file').write_bytes(b'corrupt')
        files = {'file': hashlib.sha256(b'healthy').hexdigest()}
        with patch.object(installer, 'DEST', target), patch.object(installer, 'SHA256', hashlib.sha256(data).hexdigest()), patch.object(installer, 'expected_files', return_value=files), patch.object(installer, 'archive_bytes', return_value=data):
            installer.install()
        self.assertEqual((target / 'file').read_bytes(), b'healthy')
        backups = list(self.path.glob('.jdtls-1.60.0-previous-*'))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / 'file').read_bytes(), b'corrupt')

    def test_existing_valid_install_never_downloads(self):
        target = self.path / 'installed'
        target.mkdir()
        (target / 'file').write_bytes(b'healthy')
        files = {'file': hashlib.sha256(b'healthy').hexdigest()}
        with patch.object(installer, 'DEST', target), patch.object(installer, 'expected_files', return_value=files), patch.object(installer, 'archive_bytes', side_effect=AssertionError('unexpected download')):
            installer.install()


if __name__ == '__main__':
    unittest.main()