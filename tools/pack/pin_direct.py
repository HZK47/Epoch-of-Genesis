"""Pin unpinned manifest records hosted on official upstream hosts (Maven repositories, GitHub releases).

Candidate source URLs must be https on an allowlisted host. The URL is downloaded (64 MiB cap;
redirects only to allowlisted hosts or GitHub's asset hosts) and the SHA-256 of the bytes must equal
the local candidate's SHA-256, so only byte-identical files are pinned. When a record has several
receipt-matched candidates, the one whose recorded version equals the manifest build token is
used; otherwise the record is reported, not guessed. Output goes to a staging directory.
Provenance limit: the allowlist names hosts; it does not by itself establish that a host is the
mod's official publisher or that its licence allows redistribution (see the rights matrix).
"""
from __future__ import annotations

import argparse
import csv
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
import pin_by_build  # noqa: E402
import pin_curseforge  # noqa: E402
import pin_modrinth as pin  # noqa: E402

SOURCE_HOSTS = {
    "maven.ftb.dev", "ldtteam.jfrog.io", "maven.blamejared.com", "maven.tamaized.com", "maven.commoble.net",
    "github.com", "raw.githubusercontent.com", "maven.theillusivec4.top", "maven.createmod.net", "modmaven.dev",
    "maven.architectury.dev",
}
REDIRECT_SUFFIXES = (".githubusercontent.com", ".jfrog.io", ".forgecdn.net")
REDIRECT_HOSTS = {"storage.googleapis.com"}  # JFrog Artifactory serves signed downloads from here
MAX_BYTES = 64 * 1024 * 1024


def source_allowed(url: str | None) -> bool:
    parts = urllib.parse.urlsplit(url or "")
    return (parts.scheme == "https" and (parts.hostname or "") in SOURCE_HOSTS
            and not parts.username and not parts.query and not parts.fragment)


def redirect_allowed(url: str) -> bool:
    parts = urllib.parse.urlsplit(url)
    host = parts.hostname or ""
    return parts.scheme == "https" and (host in SOURCE_HOSTS or host in REDIRECT_HOSTS or host.endswith(REDIRECT_SUFFIXES))


def jar_name(url: str) -> str:
    name = urllib.parse.unquote(urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1])
    return name if name.lower().endswith(".jar") and "/" not in name and "\\" not in name else ""


def choose_candidate(cands: list[dict], build: str) -> tuple[dict | None, str]:
    good = [c for c in cands if (c.get("receipt_matches") or c.get("catalog_matches")) and source_allowed(c.get("source_url"))]
    if len(good) == 1:
        return good[0], ""
    if not good:
        return None, "no_allowed_candidate"
    wanted = pin_by_build.norm(build)
    same = [c for c in good if wanted and pin_by_build.norm(str(c.get("version") or "")) == wanted]
    return (same[0], "") if len(same) == 1 else (None, "multiple_candidates_version_unmatched")


def fetch_sha256(url: str, limit: int = MAX_BYTES) -> tuple[str | None, str]:
    digest, total = hashlib.sha256(), 0
    try:
        request = urllib.request.Request(url, headers={"User-Agent": pin.USER_AGENT})
        with urllib.request.urlopen(request, timeout=120) as response:
            if not redirect_allowed(response.geturl()):
                return None, "unexpected_redirect_host"
            for block in iter(lambda: response.read(1 << 20), b""):
                total += len(block)
                if total > limit:
                    return None, "exceeds_size_limit"
                digest.update(block)
    except Exception as caught:  # noqa: BLE001
        return None, str(caught)
    return digest.hexdigest(), ""


def render_pw(name: str, filename: str, side: str, url: str, sha256: str) -> str:
    return (f"name = {pin.toml_str(name)}\nfilename = {pin.toml_str(filename)}\nside = {pin.toml_str(side)}\n\n"
            f"[download]\nurl = {pin.toml_str(url)}\nhash-format = \"sha256\"\nhash = {pin.toml_str(sha256)}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / ".tmp" / "pins-direct"))
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if not out.is_relative_to(ROOT):
        parser.error("--out must stay inside the project root")
    import mod_downloads
    records, candidates, _ = mod_downloads.inventory(ROOT)
    with (ROOT / "docs/spec/csv/mod_manifest.csv").open(encoding="utf-8-sig", newline="") as handle:
        manifest = list(csv.DictReader(handle))
    done = {p.name for p in (ROOT / "pack" / "mods").glob("*.pw.toml")}
    jobs, report = [], []
    for rid, record in records.items():
        if not rid.startswith("manifest:") or pin.slug(record["name"]) + ".pw.toml" in done:
            continue
        row = manifest[int(rid[-6:]) - 1]
        chosen, reason = choose_candidate(candidates.get(rid, []), pin_by_build.build_token(row["NeoForge 1.21.1 build"]))
        if chosen is None:
            report.append({"record_id": rid, "name": record["name"], "status": "failed", "reason": reason})
        else:
            jobs.append((rid, record, row, chosen))

    def work(job):
        rid, record, row, cand = job
        base = {"record_id": rid, "name": record["name"], "host": urllib.parse.urlsplit(cand["source_url"]).hostname}
        digest, error = fetch_sha256(cand["source_url"])
        if digest is None:
            return {**base, "status": "failed", "reason": error}
        if digest != (cand.get("sha256_from_filename") or cand.get("sha256_recorded")):
            return {**base, "status": "failed", "reason": "sha256_differs_from_local_candidate"}
        name = jar_name(cand["source_url"])
        if not name:
            return {**base, "status": "failed", "reason": "no_safe_filename"}
        return {**base, "status": "pinned", "via": "direct_sha256", "version": cand.get("version"),
                "toml": render_pw(record["name"], name, pin.pack_side(row["Side"]), cand["source_url"], digest)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(work, jobs))
    out.mkdir(parents=True, exist_ok=True)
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
