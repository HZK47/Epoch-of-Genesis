import contextlib, importlib.util, io, sys, unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/agent'))
spec = importlib.util.spec_from_file_location('blockfront_probe', ROOT / 'tools/agent/blockfront_collision_probe.py')
probe = importlib.util.module_from_spec(spec); spec.loader.exec_module(probe)

class BlockFrontProbeTests(unittest.TestCase):
    def test_cli_uses_exact_artifact_and_restores_probe_record(self):
        old = probe.base.RECORD_ID
        def inspect(path, sha):
            self.assertEqual(sha, probe.EXPECTED_SHA256)
            self.assertEqual(path, probe.DEFAULT_JAR)
            self.assertEqual(probe.base.RECORD_ID, 'reserve:000039')
            return {'result': 'fixture'}
        with patch.object(sys, 'argv', ['probe']), patch.object(probe.base, 'inspect', side_effect=inspect), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(probe.main(), 0)
        self.assertEqual(probe.base.RECORD_ID, old)
    def test_cli_refuses_arguments(self):
        with patch.object(sys, 'argv', ['probe','other.jar']), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(probe.main(), 1)

if __name__ == '__main__': unittest.main()
