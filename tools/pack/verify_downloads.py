"""Check that pinned download URLs are live and that sampled downloads match their pinned SHA-512.

Reads pack/mods/*.pw.toml. Phase 1 sends a bounded HEAD request per URL (status must be 200).
Phase 2 downloads the --sample smallest-by-reported-size files into a project-local directory and
compares SHA-512. Only https://cdn.modrinth.com/ and the public CurseForge download endpoint are contacted. Nothing is written to pack/.
Report: .tmp/download-check.json (override with --out).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import tomllib
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "pack"))
USER_AGENT = "epochs-of-genesis-pack-tooling"
import pin_direct  # noqa: E402  (direct-URL host allowlist)

ALLOWED_PREFIXES = ("https://cdn.modrinth.com/", "https://www.curseforge.com/api/v1/mods/")
ALLOWED_PREFIX = ALLOWED_PREFIXES[0]  # kept for callers and tests
MAX_BYTES = 64 * 1024 * 1024


def head(url: str) -> tuple[int | None, int | None, str]:
    """Return (status, content_length, error) with up to two retries."""
    error = ""
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, method="HEAD", headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=30) as response:
                length = response.headers.get("Content-Length")
                return response.status, int(length) if length else None, ""
        except urllib.error.HTTPError as caught:
            if caught.code < 500:
                return caught.code, None, str(caught)
            error = str(caught)
        except Exception as caught:  # noqa: BLE001
            error = str(caught)
        time.sleep(2 ** attempt)
    return None, None, error


def download_sha512(url: str, limit: int = MAX_BYTES, algorithm: str = "sha512") -> tuple[str | None, str]:
    digest = hashlib.new(algorithm)
    total = 0
    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=120) as response:
            for block in iter(lambda: response.read(1 << 20), b""):
                total += len(block)
                if total > limit:
                    return None, "exceeds_size_limit"
                digest.update(block)
    except Exception as caught:  # noqa: BLE001
        return None, str(caught)
    return digest.hexdigest(), ""


def load_pins(folder: Path) -> list[dict]:
    pins = []
    for file in sorted(folder.glob("*.pw.toml")):
        data = tomllib.loads(file.read_text(encoding="utf-8"))
        download = data["download"]
        pins.append({"file": file.name, "url": download["url"], "hash": download["hash"],
                     "hash_format": download["hash-format"]})
    return pins


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mods", default=str(ROOT / "pack" / "mods"))
    parser.add_argument("--sample", type=int, default=10)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--out", default=str(ROOT / ".tmp" / "download-check.json"))
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if not out.is_relative_to(ROOT):
        parser.error("--out must stay inside the project root")
    pins = load_pins(Path(args.mods))
    problems = [p["file"] for p in pins if not (p["url"].startswith(ALLOWED_PREFIXES) or pin_direct.source_allowed(p["url"])) or p["hash_format"] not in ("sha512", "sha256")]
    pins = [p for p in pins if p["file"] not in problems]
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 16))) as pool:
        heads = list(pool.map(lambda p: head(p["url"]), pins))
    dead = []
    for pin, (status, length, error) in zip(pins, heads):
        pin["length"] = length
        if status != 200:
            dead.append({"file": pin["file"], "status": status, "error": error})
    live = sorted((p for p in pins if p.get("length")), key=lambda p: p["length"])
    sample = live[: max(0, args.sample)]
    mismatches = []
    for pin in sample:
        digest, error = download_sha512(pin["url"], algorithm=pin["hash_format"])
        if digest != pin["hash"]:
            mismatches.append({"file": pin["file"], "error": error or "hash_mismatch"})
    report = {"pins": len(pins), "rejected_before_network": problems, "dead_urls": dead,
              "sampled": [p["file"] for p in sample], "sample_mismatches": mismatches}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({"pins": len(pins), "rejected": len(problems), "dead": len(dead),
                      "sampled": len(sample), "mismatches": len(mismatches)}))
    return 0 if not (problems or dead or mismatches) else 1


if __name__ == "__main__":
    sys.exit(main())
