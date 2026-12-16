"""Pin manifest records to exact Modrinth files and emit packwiz .pw.toml metadata.

For each record: take the single receipt-matched local candidate, read the Modrinth project and
version IDs from its recorded source URL, ask the public Modrinth API for that exact version, and
require (a) NeoForge loader, (b) Minecraft 1.21.1, (c) the API file size and SHA-512 equal the local
JAR's. Anything else is reported as a failure and nothing is written for it.

This pins identity and hashes only. It does NOT establish rights, dependencies, or gameplay
compatibility; those stay with the audit steps in the requirements (PKG-005, PKG-007). Output goes to
a staging directory (default .tmp/pins) so pack/ is only changed by an explicit later step.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "agent"))

API = "https://api.modrinth.com/v2/version/"
USER_AGENT = "epochs-of-genesis-pack-tooling"
SOURCE_RE = re.compile(r"^https://api\.modrinth\.com/maven/maven/modrinth/([A-Za-z0-9]{8})/([A-Za-z0-9]{8})/")
SIDE_MAP = {"Both": "both", "Client only": "client", "Server only": "both"}  # PKG-004
SLUG_RE = re.compile(r"[^a-z0-9]+")


def ids_from_source(url: str | None) -> tuple[str, str] | None:
    match = SOURCE_RE.match(url or "")
    return (match.group(1), match.group(2)) if match else None


def slug(name: str) -> str:
    value = SLUG_RE.sub("-", name.lower()).strip("-")
    return value or "mod"


def pack_side(manifest_side: str) -> str:
    try:
        return SIDE_MAP[manifest_side]
    except KeyError:
        raise ValueError(f"unknown side {manifest_side!r}") from None


def toml_str(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)  # raw UTF-8; ASCII escapes would emit invalid surrogate pairs


def render_pw(name: str, filename: str, side: str, url: str, sha512: str, project_id: str, version_id: str) -> str:
    return (
        f"name = {toml_str(name)}\n"
        f"filename = {toml_str(filename)}\n"
        f"side = {toml_str(side)}\n\n"
        "[download]\n"
        f"url = {toml_str(url)}\n"
        'hash-format = "sha512"\n'
        f"hash = {toml_str(sha512)}\n\n"
        "[update.modrinth]\n"
        f"mod-id = {toml_str(project_id)}\n"
        f"version = {toml_str(version_id)}\n"
    )


def verify_version(data: dict, version_id: str, project_id: str, local_size: int, local_sha512: str) -> tuple[dict | None, str]:
    """Return (file entry, "") on success or (None, reason)."""
    if data.get("id") != version_id or data.get("project_id") != project_id:
        return None, "api_identity_mismatch"
    if "neoforge" not in data.get("loaders", []):
        return None, "not_neoforge"
    if "1.21.1" not in data.get("game_versions", []):
        return None, "not_minecraft_1_21_1"
    for entry in data.get("files", []):
        hashes = entry.get("hashes", {})
        if hashes.get("sha512") == local_sha512 and entry.get("size") == local_size:
            if not str(entry.get("url", "")).startswith("https://cdn.modrinth.com/"):
                return None, "unexpected_download_host"
            return entry, ""
    return None, "no_file_matches_local_candidate"


def fetch_version(version_id: str) -> dict:
    request = urllib.request.Request(API + version_id, headers={"User-Agent": USER_AGENT})
    last: Exception | None = None
    for attempt in range(3):  # bounded retries with backoff
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except Exception as error:  # noqa: BLE001 - reported to caller
            last = error
            time.sleep(2 ** attempt)
    raise RuntimeError(f"api_unavailable: {last}")


def fetch_version_by_hash(sha512: str) -> dict | None:
    """Modrinth version containing a file with exactly this SHA-512, or None if unknown (404)."""
    request = urllib.request.Request(f"https://api.modrinth.com/v2/version_file/{sha512}?algorithm=sha512",
                                     headers={"User-Agent": USER_AGENT})
    last: Exception | None = None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            last = error
        except Exception as error:  # noqa: BLE001
            last = error
        time.sleep(2 ** attempt)
    raise RuntimeError(f"api_unavailable: {last}")


def sha512_of(path: Path) -> str:
    digest = hashlib.sha512()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def pin_record(record_id: str, records: dict, candidates: dict, manifest_side: str, out: Path) -> dict:
    record = records[record_id]
    good = [c for c in candidates.get(record_id, []) if c.get("receipt_matches")]
    if len(good) != 1:
        return {"record_id": record_id, "status": "failed", "reason": f"receipt_candidates={len(good)}"}
    candidate = good[0]
    path = ROOT / candidate["path"]
    local_size, local_sha512 = path.stat().st_size, sha512_of(path)
    ids = ids_from_source(candidate.get("source_url"))
    via = "maven_ids"
    try:
        if ids:
            project_id, version_id = ids
            data = fetch_version(version_id)
        else:  # downloaded elsewhere: accept only if Modrinth hosts these exact bytes
            data = fetch_version_by_hash(local_sha512)
            if data is None:
                return {"record_id": record_id, "status": "failed", "reason": "not_on_modrinth_by_hash"}
            project_id, version_id, via = data["project_id"], data["id"], "sha512_lookup"
        entry, reason = verify_version(data, version_id, project_id, local_size, local_sha512)
    except RuntimeError as error:
        return {"record_id": record_id, "status": "failed", "reason": str(error)}
    if entry is None:
        return {"record_id": record_id, "status": "failed", "reason": reason}
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{slug(record['name'])}.pw.toml"
    if target.exists():
        return {"record_id": record_id, "status": "failed", "reason": f"slug_collision:{target.name}"}
    target.write_text(render_pw(record["name"], entry["filename"], pack_side(manifest_side), entry["url"],
                                entry["hashes"]["sha512"], project_id, version_id), encoding="utf-8", newline="\n")
    return {"record_id": record_id, "status": "pinned", "file": target.name, "version_id": version_id, "via": via}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("record_ids", nargs="*", help="manifest record IDs such as manifest:000001")
    parser.add_argument("--all", action="store_true", help="every receipt-matched manifest record not already pinned in pack/mods")
    parser.add_argument("--out", default=str(ROOT / ".tmp" / "pins"), help="staging directory inside the project")
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if not out.is_relative_to(ROOT):
        parser.error("--out must stay inside the project root")
    import csv
    import mod_downloads
    records, candidates, _ = mod_downloads.inventory(ROOT)
    with (ROOT / "docs/spec/csv/mod_manifest.csv").open(encoding="utf-8-sig", newline="") as handle:
        sides = [row["Side"] for row in csv.DictReader(handle)]
    ids = list(args.record_ids)
    if args.all:
        done = {p.name for p in (ROOT / "pack" / "mods").glob("*.pw.toml")}
        ids = [rid for rid in records if rid.startswith("manifest:")
               and any(c.get("receipt_matches") for c in candidates.get(rid, []))
               and slug(records[rid]["name"]) + ".pw.toml" not in done]
    if not ids:
        parser.error("give record IDs or --all")
    results = []
    for record_id in ids:
        if not re.fullmatch(r"manifest:[0-9]{6}", record_id) or record_id not in records:
            results.append({"record_id": record_id, "status": "failed", "reason": "unknown_manifest_record"})
            continue
        results.append(pin_record(record_id, records, candidates, sides[int(record_id[-6:]) - 1], out))
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(results, indent=1), encoding="utf-8", newline="\n")
    counts = {}
    for r in results:
        key = r["status"] if r["status"] == "pinned" else "failed:" + r["reason"].split(":")[0]
        counts[key] = counts.get(key, 0) + 1
    print(json.dumps(counts, indent=1))
    return 0 if all(r["status"] == "pinned" for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
