"""Guard tests for the two static control-flow patterns and rights gate."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
import simple_backups_biomancy_probe as probe


class EvidenceGuards(unittest.TestCase):
    def test_backup_changed_return_fails(self):
        text = ('public java.nio.file.FileVisitResult visitFile(\n'
                '15: aload_1\n16: ldc #59 // String biomancy.spatial.db\n'
                '18: invokeinterface #47, 2 // InterfaceMethod java/nio/file/Path.endsWith:(Ljava/lang/String;)Z\n'
                '23: ifeq 50\n46: getstatic #53 // Field java/nio/file/FileVisitResult.CONTINUE:Ljava/nio/file/FileVisitResult;\n'
                '49: areturn\n50: aload_0')
        probe.check_backup(text)
        with self.assertRaises(ValueError):
            probe.check_backup(text.replace('FileVisitResult.CONTINUE', 'FileVisitResult.TERMINATE'))

    def test_backup_changed_branch_fails(self):
        text = ('public java.nio.file.FileVisitResult visitFile(\n'
                '15: aload_1\n16: ldc #59 // String biomancy.spatial.db\n'
                '18: invokeinterface #47, 2 // InterfaceMethod java/nio/file/Path.endsWith:(Ljava/lang/String;)Z\n'
                '23: ifne 50\n46: getstatic #53 // Field java/nio/file/FileVisitResult.CONTINUE:Ljava/nio/file/FileVisitResult;\n'
                '49: areturn\n50: aload_0')
        with self.assertRaises(ValueError):
            probe.check_backup(text)

    def test_biomancy_changed_filename_fails(self):
        text = ('private static com.github.elenterius.spatialdb.mvstore.SpatialDB openDB(\n'
                'MinecraftServer.overworld: ServerLevel.getDataStorage: '
                'DimensionDataStorageAccessor.biomancy$getDataFolder: '
                'String biomancy.spatial.db\n'
                '22: invokeinterface #35, 2 // InterfaceMethod java/nio/file/Path.resolve:(Ljava/lang/String;)Ljava/nio/file/Path;\n'
                'SpatialDB.open:')
        probe.check_biomancy(text)
        with self.assertRaises(ValueError):
            probe.check_biomancy(text.replace('biomancy.spatial.db', 'other.db'))

    def test_snapshot_submission_guard(self):
        text = ('private static void backupDB( DATABASES: Map.containsKey: '
                'EXECUTOR_SERVICE: InvokeDynamic #1:run: ExecutorService.submit:'
                '\n  private static void other()'
                '\n  public static void onLevelSave( Level.OVERWORLD: backupDB:'
                '\n  public static void other()')
        probe.check_save_handler(text)
        with self.assertRaises(ValueError):
            probe.check_save_handler(text.replace('ExecutorService.submit:', 'ExecutorService.shutdown:'))

    def test_snapshot_lambda_target_guard(self):
        text = ('BootstrapMethods:\n  1: metafactory\n  Method arguments:\n'
                '  REF_invokeVirtual com/github/elenterius/spatialdb/mvstore/SpatialDB.backup:()V')
        probe.check_lambda(text)
        with self.assertRaises(ValueError):
            probe.check_lambda(text.replace('SpatialDB.backup:', 'SpatialDB.shutdown:'))

    def test_mismatched_digest_rejected_before_zip_and_disassembly(self):
        from types import SimpleNamespace
        original_stat = Path.stat
        original_exists = Path.exists
        def fake_stat(path, *args, **kwargs):
            return SimpleNamespace(st_size=1) if path.suffix == '.jar' else original_stat(path, *args, **kwargs)
        with patch.object(probe.artifact_rights, 'load_current_policy', return_value={}), \
             patch.object(probe.artifact_rights, 'assert_allowed'), \
             patch.object(Path, 'exists', autospec=True, side_effect=lambda p: p.name == '.git' or original_exists(p)), \
             patch.object(Path, 'stat', autospec=True, side_effect=fake_stat), \
             patch.object(Path, 'read_bytes', return_value=b'fake candidate'), \
             patch.object(probe.hashlib, 'sha256', return_value=SimpleNamespace(hexdigest=lambda: '0' * 64)), \
             patch.object(probe.zipfile, 'ZipFile') as archive, \
             patch.object(probe.subprocess, 'run') as javap:
            with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
                probe.inspect(ROOT)
            archive.assert_not_called()
            javap.assert_not_called()

    def test_held_candidate_rejected_before_open(self):
        original_exists = Path.exists
        with patch.object(Path, 'exists', autospec=True, side_effect=lambda p: p.name == '.git' or original_exists(p)), \
             patch.object(probe.artifact_rights, 'load_current_policy', return_value={}), \
             patch.object(probe.artifact_rights, 'assert_allowed', side_effect=probe.artifact_rights.RightsHoldError('held')), \
             patch.object(probe.zipfile, 'ZipFile') as archive:
            with self.assertRaises(probe.artifact_rights.RightsHoldError):
                probe.inspect(ROOT)
            archive.assert_not_called()


if __name__ == '__main__':
    unittest.main()
