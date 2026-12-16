"""Pin CurseForge-sourced manifest records whose exact bytes were verified by download.

For each unpinned manifest record with one receipt-matched candidate whose source is
https://www.curseforge.com/api/v1/mods/<project>/files/<file>/download: fetch that URL (bounded
size and time, redirects only to *.forgecdn.net), require the SHA-256 of the downloaded bytes to
equal the local candidate's SHA-256 (from its filename and receipt), then write a packwiz
.pw.toml using a direct URL, sha256, and the CurseForge project and file IDs.

Limits: the CurseForge "allow third-party distribution" flag is not visible without an API key, so
every row produced here carries rights status "curseforge_distribution_unverified"; the project
rights matrix must treat them as needing review. Output goes to a staging directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "agent"))
sys.path.insert(0, str(ROOT / "tools" / "pack"))
import pin_modrinth as pin  # noqa: E402

SOURCE_RE = re.compile(r"^https://www\.curseforge\.com/api/v1/mods/([0-9]{1,9})/files/([0-9]{1,9})/download$")
MAX_BYTES = 64 * 1024 * 1024
USER_AGENT = "epochs-of-genesis-pack-tooling"


def parse_source(url: str | None) -> tuple[str, str] | None:
    match = SOURCE_RE.match(url or "")
    return (match.group(1), match.group(2)) if match else None


def host_allowed(url: str) -> bool:
    host = urllib.parse.urlsplit(url).hostname or ""
    return urllib.parse.urlsplit(url).scheme == "https" and (host == "forgecdn.net" or host.endswith(".forgecdn.net"))


def filename_from_url(url: str) -> str:
    name = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1])
    return name if name.lower().endswith(".jar") and "/" not in name and "\\" not in name else ""


def fetch_sha256(url: str) -> tuple[str | None, str, str]:
    """Return (sha256 or None, final_url, error)."""
    digest, total = hashlib.sha256(), 0
    try:
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(request, timeout=120) as response:
            final = response.geturl()
            if not host_allowed(final):
                return None, final, "unexpected_redirect_host"
            for block in iter(lambda: response.read(1 << 20), b""):
                total += len(block)
                if total > MAX_BYTES:
                    return None, final, "exceeds_size_limit"
                digest.update(block)
    except Exception as caught:  # noqa: BLE001
        return None, "", str(caught)
    return digest.hexdigest(), final, ""


def render_pw(name: str, filename: str, side: str, url: str, sha256: str, project_id: str, file_id: str) -> str:
    return (
        f"name = {pin.toml_str(name)}\n"
        f"filename = {pin.toml_str(filename)}\n"
        f"side = {pin.toml_str(side)}\n\n"
        "[download]\n"
        f"url = {pin.toml_str(url)}\n"
        'hash-format = "sha256"\n'
        f"hash = {pin.toml_str(sha256)}\n\n"
        "[update.curseforge]\n"
        f"file-id = {int(file_id)}\n"
        f"project-id = {int(project_id)}\n"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / ".tmp" / "pins-cf"))
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if not out.is_relative_to(ROOT):
        parser.error("--out must stay inside the project root")
    import csv
    import mod_downloads
    records, candidates, _ = mod_downloads.inventory(ROOT)
    with (ROOT / "docs/spec/csv/mod_manifest.csv").open(encoding="utf-8-sig", newline="") as handle:
        manifest = list(csv.DictReader(handle))
    done = {p.name for p in (ROOT / "pack" / "mods").glob("*.pw.toml")}
    jobs, results = [], []
    for rid, record in records.items():
        if not rid.startswith("manifest:") or pin.slug(record["name"]) + ".pw.toml" in done:
            continue
        good = [c for c in candidates.get(rid, []) if c.get("receipt_matches") and parse_source(c.get("source_url"))]
        if len(good) == 1:
            jobs.append((rid, record, good[0]))
        elif len(good) > 1:
            results.append({"record_id": rid, "name": record["name"], "status": "failed", "reason": "multiple_candidates"})

    def work(job):
        rid, record, cand = job
        project_id, file_id = parse_source(cand["source_url"])  # type: ignore[misc]
        digest, final, error = fetch_sha256(cand["source_url"])
        base = {"record_id": rid, "name": record["name"]}
        if digest is None:
            return {**base, "status": "failed", "reason": error}
        if digest != cand["sha256_from_filename"]:
            return {**base, "status": "failed", "reason": "sha256_differs_from_local_candidate"}
        filename = filename_from_url(final)
        if not filename:
            return {**base, "status": "failed", "reason": "no_safe_filename"}
        side = pin.pack_side(manifest[int(rid[-6:]) - 1]["Side"])
        return {**base, "status": "pinned", "via": "download_sha256", "rights": "curseforge_distribution_unverified",
                "toml": render_pw(record["name"], filename, side, cand["source_url"], digest, project_id, file_id)}

    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 8))) as pool:
        results.extend(pool.map(work, jobs))
    out.mkdir(parents=True, exist_ok=True)
    report = []
    for result in results:
        text = result.pop("toml", None)
        if text:
            target = out / f"{pin.slug(result['name'])}.pw.toml"
            if target.exists():
                result.update(status="failed", reason="slug_collision")
            else:
                target.write_text(text, encoding="utf-8", newline="\n")
        report.append(result)
    (out / "report.json").write_text(json.dumps(report, indent=1), encoding="utf-8", newline="\n")
    counts: dict[str, int] = {}
    for item in report:
        key = item["status"] if item["status"] == "pinned" else "failed:" + item["reason"]
        counts[key] = counts.get(key, 0) + 1
    print(json.dumps(counts, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
