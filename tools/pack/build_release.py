"""Build the lightweight client and server ZIPs and release.json into a staging directory.

Each ZIP holds only an installer script, a pinned-installer description and a README. The script
downloads the pinned packwiz bootstrap and installer from the project's toolchain lock, verifies their
SHA-256, then runs packwiz-installer against the pack metadata at an immutable commit URL, so mod
files are downloaded and hash-verified at install time (no mod JAR is bundled). The server ZIP uses
--side server. ZIP bytes are deterministic (sorted entries, fixed timestamps) for a given source SHA.

This stages a build only. It never writes releases/latest: promotion needs the gates in AGENTS.md
and this build reports STATIC VALIDATION ONLY — RUNTIME UNVERIFIED. Both installer paths were executed once
(2026-12-16, see docs/evidence/installer-server-2026-12-16.md); no game boot has been run on an installed pack.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPO = "HZK47/Epoch-of-Genesis"
TIER = "STATIC VALIDATION ONLY — RUNTIME UNVERIFIED"
PENDING = ["client boot", "dedicated server boot with the installed pack", "full-pack side-flag boot validation", "CurseForge and direct-pin licence review"]
SHA_RE = re.compile(r"^(?:[0-9a-f]{40}|[0-9a-f]{64})$")  # SHA-1 or SHA-256 object format


def pack_url(source_sha: str) -> str:
    if not SHA_RE.match(source_sha):
        raise ValueError("source_sha must be a full 40- or 64-hex commit id")
    return f"https://raw.githubusercontent.com/{REPO}/{source_sha}/pack/pack.toml"


def bash_script(side: str, url: str, boot: dict, inst: dict) -> str:
    return f"""#!/usr/bin/env bash
# Epochs of Genesis {side} installer. Downloads pinned packwiz tools, verifies them, installs the pack.
set -euo pipefail
cd "$(dirname "$0")"
fetch() {{ curl -fsSL --retry 2 --max-time 120 -o "$1" "$2"; echo "$3  $1" | sha256sum -c -; }}
fetch {boot['filename']} {boot['url']} {boot['sha256']}
fetch {inst['filename']} {inst['url']} {inst['sha256']}
java -jar {boot['filename']} --bootstrap-no-update --bootstrap-main-jar {inst['filename']} -g -s {side} {url}
"""


def powershell_script(side: str, url: str, boot: dict, inst: dict) -> str:
    return f"""# Epochs of Genesis {side} installer. Downloads pinned packwiz tools, verifies them, installs the pack.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Get-Pinned($name, $url, $sha) {{
    Invoke-WebRequest -Uri $url -OutFile $name -TimeoutSec 120
    if ((Get-FileHash $name -Algorithm SHA256).Hash.ToLower() -ne $sha) {{ throw "Hash mismatch for $name" }}
}}
Get-Pinned '{boot['filename']}' '{boot['url']}' '{boot['sha256']}'
Get-Pinned '{inst['filename']}' '{inst['url']}' '{inst['sha256']}'
java -jar {boot['filename']} --bootstrap-no-update --bootstrap-main-jar {inst['filename']} -g -s {side} {url}
"""


def readme(side: str, version: str, source_sha: str) -> str:
    return (f"Epochs of Genesis {version} ({side})\nSource commit: {source_sha}\nStatus: {TIER}\n\n"
            "Requires Java 21. Run install.sh (Linux/macOS) or install.ps1 (Windows) in an empty game folder.\n"
            "Third-party mods are downloaded from their providers and hash-verified at install time; none are bundled.\n"
            "mods/ holds only the project's own MIT-licensed companion mod (cdg_core), if present.\n"
            "This package has not been run: boot, side filtering and the installer command are unverified.\n")


def build_zip(files: dict[str, str], executable: frozenset[str] = frozenset(),
              binaries: dict[str, bytes] | None = None) -> bytes:
    buffer = io.BytesIO()
    entries = {name: (text.replace("\r\n", "\n") if name.endswith(".sh") else text).encode("utf-8")
               for name, text in files.items()}
    entries.update(binaries or {})
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name in sorted(entries):
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if name in executable else 0o644) << 16
            archive.writestr(info, entries[name])
    return buffer.getvalue()


def build_side(side: str, version: str, source_sha: str, boot: dict, inst: dict,
               companion: tuple[str, bytes] | None = None) -> bytes:
    url = pack_url(source_sha)
    files = {"install.sh": bash_script(side, url, boot, inst), "install.ps1": powershell_script(side, url, boot, inst),
             "README.txt": readme(side, version, source_sha)}
    return build_zip(files, frozenset({"install.sh"}), {f"mods/{companion[0]}": companion[1]} if companion else None)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True, timeout=30).stdout.strip()


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / ".tmp" / "release"))
    parser.add_argument("--companion-jar", help="built cdg_core jar under companion/build/libs to include in both ZIPs")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if not out.is_relative_to(ROOT) or out == (ROOT / "releases" / "latest").resolve():
        parser.error("--out must be a staging directory inside the project, not releases/latest")
    if git("status", "--porcelain", "--", "pack", "tools/toolchain/lock.json", "tools/pack"):
        parser.error("pack/, lock.json and tools/pack must be committed so the ZIPs match the source commit")
    source_sha = git("rev-parse", "HEAD")
    lock = json.loads((ROOT / "tools/toolchain/lock.json").read_text(encoding="utf-8"))
    boot, inst = lock["packwiz_installer_bootstrap"], lock["packwiz_installer"]
    version = tomllib.loads((ROOT / "pack/pack.toml").read_text(encoding="utf-8"))["version"]
    companion = None
    if args.companion_jar:
        jar = Path(args.companion_jar).resolve()
        if not jar.is_relative_to((ROOT / "companion" / "build" / "libs").resolve()) or jar.suffix != ".jar":
            parser.error("--companion-jar must be a jar under companion/build/libs")
        companion = (jar.name, jar.read_bytes())
    out.mkdir(parents=True, exist_ok=True)
    sizes = {}
    for side, name in (("client", "client.zip"), ("server", "server.zip")):
        data = build_side(side, version, source_sha, boot, inst, companion)
        (out / name).write_bytes(data)
        sizes[name] = {"sha256": digest(data), "size_bytes": len(data)}
    manifest = {
        "version": version, "source_commit": source_sha, "validation_tier": TIER, "pending_tests": PENDING,
        "pack_toml_sha256": digest((ROOT / "pack/pack.toml").read_bytes()),
        "pack_index_sha256": digest((ROOT / "pack/index.toml").read_bytes()),
        "installer": {"bootstrap": boot["sha256"], "installer": inst["sha256"]},
        "companion_jar": {"name": companion[0], "sha256": digest(companion[1])} if companion else None,
        "artifacts": sizes, "promotable": False,
        "promotion_blockers": ["dedicated server and client boot with the installed pack not run", "3 manifest mods unpinned", "full-pack loader check fails (2 unmet libraries, 2 declared incompatibilities, 1 invalid version, 1 invalid file; docs/evidence/pack-load-2026-12-16.md)", "CurseForge and direct-pin licences unverified (OD-010)"],
    }
    (out / "release.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8", newline="\n")
    print(json.dumps({"source": source_sha, **sizes}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
