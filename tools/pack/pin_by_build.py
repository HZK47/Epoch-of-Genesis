"""Pin Modrinth-listed manifest records to the version recorded in the manifest's build column.

For records not pinned by pin_modrinth.py: resolve the project from the manifest Link slug, list its
NeoForge / Minecraft 1.21.1 versions, and require exactly one whose version_number matches the
manifest's recorded build token. The file hash comes from Modrinth, so these pins are NOT verified
against a local JAR (provider-trusted); the report marks them "build_match". Ambiguous or missing
matches are reported and nothing is written. Output goes to a staging directory.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "pack"))
import pin_modrinth as pin  # noqa: E402
import dep_audit  # noqa: E402

LINK_RE = re.compile(r"^https://modrinth\.com/(?:mod|project)/([A-Za-z0-9_\-]+)/?$")


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9.]", "", text.lower())


def build_token(recorded: str) -> str:
    """'6.0.10+mc1.21.1 (2026-04-21)' -> '6.0.10+mc1.21.1'."""
    return recorded.split(" (")[0].strip()


def build_date(recorded: str) -> str:
    """'6.0.10 (2026-04-21)' -> '2026-04-21' ('' when absent)."""
    match = re.search(r"\((\d{4}-\d{2}-\d{2})\)", recorded)
    return match.group(1) if match else ""


def select_version(versions: list[dict], token: str, date: str = "") -> tuple[dict | None, str]:
    """Pick one version by recorded build; a recorded publish date breaks exact-match ties only."""
    chosen, reason = _select(versions, token)
    if chosen is None and reason == "ambiguous_exact" and date:
        wanted = norm(token)
        same_day = [v for v in versions
                    if norm(v.get("version_number", "")) == wanted and v.get("date_published", "").startswith(date)]
        if len(same_day) == 1:
            return same_day[0], ""
        return None, "ambiguous_same_date" if same_day else "ambiguous_exact"
    return chosen, reason


def _select(versions: list[dict], token: str) -> tuple[dict | None, str]:
    wanted = norm(token)
    if not wanted:
        return None, "no_recorded_build"
    exact = [v for v in versions if norm(v.get("version_number", "")) == wanted]
    if len(exact) == 1:
        return exact[0], ""
    if len(exact) > 1:
        return None, "ambiguous_exact"
    loose = [v for v in versions if wanted in norm(v.get("version_number", ""))
             or norm(v.get("version_number", "")) in wanted and len(norm(v.get("version_number", ""))) >= 3]
    if len(loose) == 1:
        return loose[0], ""
    return None, "no_match" if not loose else "ambiguous_loose"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", default=str(ROOT / ".tmp" / "pins-build"))
    args = parser.parse_args()
    out = Path(args.out).resolve()
    if not out.is_relative_to(ROOT):
        parser.error("--out must stay inside the project root")
    done = {p.name for p in (ROOT / "pack" / "mods").glob("*.pw.toml")}
    with (ROOT / "docs/spec/csv/mod_manifest.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    results = []
    for index, row in enumerate(rows, 1):
        rid = f"manifest:{index:06d}"
        match = LINK_RE.match(row["Link"].strip())
        if not match or pin.slug(row["Mod"]) + ".pw.toml" in done:
            continue
        project = match.group(1)
        try:
            query = urllib.parse.urlencode({"loaders": '["neoforge"]', "game_versions": '["1.21.1"]'})
            versions = dep_audit.get_json(f"project/{project}/version?{query}")
        except RuntimeError as error:
            results.append({"record_id": rid, "status": "failed", "reason": str(error)})
            continue
        chosen, reason = select_version(versions, build_token(row["NeoForge 1.21.1 build"]),
                                         build_date(row["NeoForge 1.21.1 build"]))  # type: ignore[arg-type]
        if chosen is None:
            results.append({"record_id": rid, "name": row["Mod"], "status": "failed", "reason": reason})
            continue
        files = [f for f in chosen["files"] if f.get("primary")] or chosen["files"][:1]
        entry = files[0]
        if not str(entry.get("url", "")).startswith("https://cdn.modrinth.com/") or "sha512" not in entry["hashes"]:
            results.append({"record_id": rid, "name": row["Mod"], "status": "failed", "reason": "bad_file_entry"})
            continue
        out.mkdir(parents=True, exist_ok=True)
        target = out / f"{pin.slug(row['Mod'])}.pw.toml"
        target.write_text(pin.render_pw(row["Mod"], entry["filename"], pin.pack_side(row["Side"]), entry["url"],
                                        entry["hashes"]["sha512"], chosen["project_id"], chosen["id"]),
                          encoding="utf-8", newline="\n")
        results.append({"record_id": rid, "name": row["Mod"], "status": "pinned", "via": "build_match",
                        "version_number": chosen["version_number"]})
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(results, indent=1), encoding="utf-8", newline="\n")
    counts: dict[str, int] = {}
    for r in results:
        key = r["status"] if r["status"] == "pinned" else "failed:" + r["reason"]
        counts[key] = counts.get(key, 0) + 1
    print(json.dumps(counts, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
