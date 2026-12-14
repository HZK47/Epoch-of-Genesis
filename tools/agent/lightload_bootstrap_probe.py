"""Bounded LightLoad bootstrap inspection: no extraction or execution of mod code."""
from __future__ import annotations
import argparse, hashlib, json, re, shutil, subprocess, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
RECORD = "manifest:001219"
CANDIDATES = {
    "42c7c659a631eb1b23332aa6e7c0c84dc678ea0d24c8ab5c545d128edc37052d": "e13e0f5207e0987b89c8477def63009da1546f1775cb10c40f47ab317b6840dd",
    "e3eb2f97e6c8b4f075b57034ddf5fb3651dce710836e95159faf25941d97148d": "05decfbcd34b4755f81f6705efb5ab5d69393c5e7d4d0a181ee85244a29aaf6d",
}
CLASSES = {
    "com.lightload.bootstrap.LightloadEarlyModLocator": "355eb71301888ba940e75f2e6216d59c0082c5169ee2a6f40423c559ff88d7a9",
    "com.lightload.bootstrap.EmbeddedGamePayload": "a2114778a3ed7a61f8694974775dc3ef53d664152661f03ea3148e8f22831d1f",
    "com.lightload.bootstrap.RuntimeAgentBootstrap": "dbf1633dcaeedae79a422ba25f836e5760accfb51ac1a618a492071b9c504a5a",
    "com.lightload.bootstrap.AgentAttacher": "8b749bcbc7100c02847a53fe67b9e4ae380e9b2c57efd4771f7d750bdc04079d",
}
SERVICE = "META-INF/services/net.neoforged.neoforgespi.locating.IModFileCandidateLocator"
PAYLOAD = "META-INF/lightload/lightload-game.jar"
OUTPUT = ROOT / "docs/research/lightload-bootstrap-evidence.json"


def method(text, name, signature_part=""):
    pattern = r"(?m)^  (?:public|private|protected|static|final).*\b" + re.escape(name) + r"\(.*;\s*$"
    matches = [m for m in re.finditer(pattern, text) if signature_part in m.group(0)]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous method " + name)
    start = matches[0].end()
    end = re.search(r"(?m)^  (?:public|private|protected|static|final)\b|^}\s*$", text[start:])
    return text[start:start + end.start()] if end else text[start:]


def require_order(text, tokens):
    position = 0
    for token in tokens:
        found = text.find(token, position)
        if found < 0:
            raise ValueError("Missing or reordered bytecode anchor: " + token)
        position = found + len(token)


def verify_disassembly(outputs):
    locate = method(outputs[0], "findCandidates")
    require_order(locate, ("RuntimeAgentBootstrap.installEarly:", "resolveGameDirectory:", "hasExternalGameJar:", "String external", "return", "EmbeddedGamePayload.materialize:", "String embedded", "IDiscoveryPipeline.addPath:"))
    # There are overloads; select the Path, byte[] form exactly.
    chunks = re.split(r"(?m)(?=^  (?:public|private|protected|static|final)\b)", outputs[1])
    matches = [x for x in chunks if x.split("\n", 1)[0].strip().startswith("static java.nio.file.Path materialize(java.nio.file.Path, byte[])")]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous payload materializer")
    require_order(matches[0], ("sha256:", "String cache", "String lightload", "String bundle", "Files.createDirectories:", "matches:", "Files.write:", "move:", "matches:", "removeStalePayloads:"))
    external = method(outputs[1], "isLightloadGameJar")
    require_order(external, ("java/util/jar/JarFile", "META-INF/neoforge.mods.toml", "lightload", "java/lang/String.matches:"))
    agent = method(outputs[2], "install", "java.lang.String")
    require_order(agent, ("AtomicBoolean.compareAndSet:", "lightload.disable", "lightload.runtimeAgent.disable", "enabled:", "resolveAgentJar:", "String jdk.attach", "AgentAttacher", "ProcessBuilder.start:", "Process.waitFor:"))
    enabled = method(outputs[2], "enabled")
    require_order(enabled, ("lightload-client.toml", "String enabled", "String true", "String runtimeTransformerPatches", "String true"))
    attach = method(outputs[3], "main")
    require_order(attach, ("VirtualMachine.attach:", "VirtualMachine.loadAgent:", "VirtualMachine.detach:"))
    return {"locator_checks_external_then_materializes": True, "payload_cache_write_and_verification": True, "external_metadata_id_check": True, "conditional_early_attach_process": True, "enabled_and_transformer_defaults_true": True, "helper_attach_load_detach": True}


def inspect(input_root, javap=None):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").is_dir():
        raise ValueError("Input root must be the containing project checkout")
    sys.path.insert(0, str(root / "tools/agent"))
    import artifact_rights, jar_audit
    policy = artifact_rights.load_current_policy()
    paths = []
    for sha, nested_sha in CANDIDATES.items():
        artifact_rights.assert_allowed({"record_id": RECORD, "sha256": sha}, policy)
        artifact_rights.assert_allowed({"record_id": RECORD, "sha256": nested_sha}, policy)
        p = (root / ".cache/mod-research/artifacts" / ("manifest-001219--" + sha + ".jar")).resolve(strict=True)
        if not p.is_relative_to(root) or p.stat().st_size > 2_000_000:
            raise ValueError("Candidate outside root or oversized")
        with p.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != sha:
                raise ValueError("Candidate SHA-256 mismatch")
            stream.seek(0)
            with zipfile.ZipFile(stream) as archive:
                jar_audit.validate_entries(archive.infolist())
                service = jar_audit.read_limited(archive, archive.getinfo(SERVICE), 4096).decode("utf-8").strip()
                if service != "com.lightload.bootstrap.LightloadEarlyModLocator":
                    raise ValueError("Unexpected locator service")
                raw = jar_audit.read_limited(archive, archive.getinfo(PAYLOAD), 1_000_000)
                if hashlib.sha256(raw).hexdigest() != nested_sha:
                    raise ValueError("Nested payload SHA-256 mismatch")
                for cls, expected in CLASSES.items():
                    data = jar_audit.read_limited(archive, archive.getinfo(cls.replace(".", "/") + ".class"), 100_000)
                    if hashlib.sha256(data).hexdigest() != expected:
                        raise ValueError("Bootstrap class changed: " + cls)
        paths.append(p)
    exe = javap or shutil.which("javap")
    if not exe:
        raise ValueError("javap not found; activate the project toolchain")
    outputs = []
    for cls in CLASSES:
        try:
            result = subprocess.run([str(exe), "-c", "-p", "-classpath", str(paths[0]), cls], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, check=False)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("javap timeout") from exc
        if result.returncode or len(result.stdout) > 500_000:
            raise ValueError("javap failure or output cap exceeded")
        outputs.append(result.stdout.replace("\r\n", "\n"))
    flags = verify_disassembly(outputs)
    for p, expected in zip(paths, CANDIDATES):
        with p.open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError("Candidate changed during inspection")
    return {"schema": "eog-lightload-bootstrap/v1", "record_id": RECORD, "candidate_payload_sha256": CANDIDATES, "bootstrap_class_sha256": CLASSES, "flags": flags, "limits": ["Static exact-candidate inspection only; no mod, loader, Java attach helper or Minecraft code was run.", "The same bootstrap class hashes do not make the distinct embedded payloads equivalent.", "Locator discovery, configuration, existing external files, attach permission, selection and runtime remain unverified.", "Exact-release license terms and lawful distribution remain unresolved; maintain the packaging hold."]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        report = inspect(args.input_root)
        if args.write:
            OUTPUT.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        elif json.loads(OUTPUT.read_text(encoding="utf-8")) != report:
            raise ValueError("Saved evidence differs")
        print("PASS: pinned LightLoad bootstrap evidence")
        return 0
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as exc:
        print("ERROR:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
