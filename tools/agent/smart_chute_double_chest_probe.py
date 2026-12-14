"""Check static anchors for the creator's mounted-double-chest Smart Chute fix."""
import argparse, hashlib, json, re, subprocess, sys, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/agent"))
import artifact_rights, jar_audit
RECORD = "manifest:000976"
SHA = "3619962dd70f10c60c678db7f083ffb084312cc38978a2c7c2e76d43921e7221"
CLASS = "net.p3pp3rf1y.sophisticatedstoragecreateintegration.storage.MountedSophisticatedStorage"

def verify(text):
    found = re.findall(r"(?ms)^  protected [^\n]* getExternalItemHandler\(\);\s*\n(.*?)(?=^  (?:public|protected|private|static)\b|\Z)", text)
    if len(found) != 1:
        raise ValueError("handler method missing or ambiguous")
    body = found[0]
    ordered = ("MountedStorageHolder.isDoubleChest:()Z", "ifeq", "MountedStorageHolder.isMainStorage:()Z", "ifne", "NoopStorageWrapper.INSTANCE:", "NoopStorageWrapper.getInventoryForInputOutput:", "areturn", "MountedStorageHolder.getMainStorageWrapper:", "IStorageWrapper.getInventoryForInputOutput:", "areturn")
    cursor = 0
    for anchor in ordered:
        cursor = body.find(anchor, cursor)
        if cursor < 0:
            raise ValueError("handler anchor missing: " + anchor)
        cursor += len(anchor)
    if not re.search(r"isDoubleChest:\(\)Z\s*\n\s*\d+: ifeq\s+(\d+)[\s\S]*?isMainStorage:\(\)Z\s*\n\s*\d+: ifne\s+\1\b", body):
        raise ValueError("handler branch targets differ")
    return True

def digest(p):
    with p.open("rb") as s:
        return hashlib.file_digest(s, "sha256").hexdigest()

def inspect(input_root):
    root = Path(input_root).resolve(strict=True)
    if not ROOT.is_relative_to(root) or not (root / ".git").exists():
        raise ValueError("input root must contain the project worktree")
    artifact_rights.POLICY_PATH = root / "docs/research/artifact-rights-hold.json"
    artifact_rights.CATALOG_PATH = root / "docs/research/artifact-catalog.jsonl"
    artifact_rights.BACKLOG_PATH = root / "docs/research/artifact-acquisition-backlog.jsonl"
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    directory = (root / ".cache/mod-research/artifacts").resolve(strict=True)
    path = (directory / ("manifest-000976--" + SHA + ".jar")).resolve(strict=True)
    if not directory.is_relative_to(root) or not path.is_relative_to(directory) or path.stat().st_size > 50000000:
        raise ValueError("invalid archive path or size")
    if digest(path) != SHA:
        raise ValueError("candidate hash mismatch")
    with zipfile.ZipFile(path) as z:
        jar_audit.validate_entries(z.infolist())
        jar_audit.read_limited(z, z.getinfo(CLASS.replace(".", "/") + ".class"), 1000000)
    p = subprocess.run(["javap", "-c", "-p", "-classpath", str(path), CLASS], capture_output=True, text=True, encoding="utf8", errors="replace", timeout=30)
    if p.returncode or len(p.stdout) > 2000000:
        raise ValueError("javap failed or output too large")
    verify(p.stdout)
    artifact_rights.assert_allowed({"record_id": RECORD, "sha256": SHA}, artifact_rights.load_current_policy())
    if digest(path) != SHA:
        raise ValueError("candidate changed during inspection")
    return {"record_id": RECORD, "sha256": SHA, "creator_fix_shape_present": True,
            "limits": "Static candidate evidence only; source ancestry, runtime conservation and pack selection are unverified."}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", required=True, type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(inspect(args.input_root), sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, zipfile.BadZipFile, subprocess.TimeoutExpired) as exc:
        print("FAIL:", exc, file=sys.stderr)
        return 1
if __name__ == "__main__":
    raise SystemExit(main())
