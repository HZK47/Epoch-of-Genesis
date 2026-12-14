"""Tests for the LightLoad static probe: branch anchors and fail-closed guards."""
import importlib.util
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("lightload_bootstrap_probe", ROOT / "tools/agent/lightload_bootstrap_probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)

LOCATOR = """  public void findCandidates(java.lang.Object);
  RuntimeAgentBootstrap.installEarly: resolveGameDirectory: hasExternalGameJar: String external return EmbeddedGamePayload.materialize: String embedded IDiscoveryPipeline.addPath:
}
"""
PAYLOAD = """  static java.nio.file.Path materialize(java.nio.file.Path, byte[]);
  sha256: String cache String lightload String bundle Files.createDirectories: matches: Files.write: move: matches: removeStalePayloads:
  private static boolean isLightloadGameJar(java.nio.file.Path);
  java/util/jar/JarFile META-INF/neoforge.mods.toml lightload java/lang/String.matches:
}
"""
AGENT = """  public static void install();
  ignored
  private static void install(java.lang.String);
  AtomicBoolean.compareAndSet: lightload.disable lightload.runtimeAgent.disable enabled: resolveAgentJar: String jdk.attach AgentAttacher ProcessBuilder.start: Process.waitFor:
  private static boolean enabled(java.nio.file.Path);
  lightload-client.toml String enabled String true String runtimeTransformerPatches String true
}
"""
ATTACHER = """  public static void main(java.lang.String[]);
  VirtualMachine.attach: VirtualMachine.loadAgent: VirtualMachine.detach:
}
"""


class LightloadProbeTests(unittest.TestCase):
    def test_expected_conditional_paths_are_identified(self):
        self.assertTrue(all(probe.verify_disassembly([LOCATOR, PAYLOAD, AGENT, ATTACHER]).values()))

    def test_missing_or_reordered_control_flow_is_rejected(self):
        samples = [
            [LOCATOR.replace("hasExternalGameJar:", "changed:"), PAYLOAD, AGENT, ATTACHER],
            [LOCATOR, PAYLOAD.replace("Files.write:", "changed:"), AGENT, ATTACHER],
            [LOCATOR, PAYLOAD, AGENT.replace("String jdk.attach", "changed"), ATTACHER],
            [LOCATOR, PAYLOAD, AGENT, ATTACHER.replace("VirtualMachine.loadAgent:", "changed:")],
        ]
        for outputs in samples:
            with self.subTest(changed=outputs):
                with self.assertRaises(ValueError):
                    probe.verify_disassembly(outputs)

    def test_ambiguous_method_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            probe.method(LOCATOR + LOCATOR, "findCandidates")

    def test_rights_hold_blocks_before_file_open_or_disassembly(self):
        (ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".tmp") as d:
            root = Path(d); (root / ".git").mkdir()
            rights = types.ModuleType("artifact_rights"); rights.load_current_policy = lambda: {}
            def deny(row, policy): raise ValueError("rights hold")
            rights.assert_allowed = deny
            with patch.object(probe, "ROOT", root), patch.dict("sys.modules", {"artifact_rights": rights, "jar_audit": types.ModuleType("jar_audit")}), patch.object(probe.subprocess, "run", side_effect=AssertionError("javap ran")):
                with self.assertRaisesRegex(ValueError, "rights hold"):
                    probe.inspect(root, javap="javap")

    def test_wrong_hash_blocks_archive_read_and_disassembly(self):
        (ROOT / ".tmp").mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT / ".tmp") as d:
            root = Path(d); (root / ".git").mkdir(); folder = root / ".cache/mod-research/artifacts"; folder.mkdir(parents=True)
            sha = next(iter(probe.CANDIDATES)); (folder / ("manifest-001219--" + sha + ".jar")).write_bytes(b"incorrect bytes")
            rights = types.ModuleType("artifact_rights"); rights.load_current_policy = lambda: {}; rights.assert_allowed = lambda row, policy: None
            with patch.object(probe, "ROOT", root), patch.dict("sys.modules", {"artifact_rights": rights, "jar_audit": types.ModuleType("jar_audit")}), patch.object(probe.subprocess, "run", side_effect=AssertionError("javap ran")):
                with self.assertRaisesRegex(ValueError, "SHA-256"):
                    probe.inspect(root, javap="javap")


if __name__ == "__main__":
    unittest.main()
