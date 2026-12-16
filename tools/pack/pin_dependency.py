"""Pin a library mod that other pinned mods require but the manifest does not list (PKG-005/006).

Looks the project up on the public Modrinth API by slug, selects one exact NeoForge 1.21.1 version,
and writes pack/mods/<slug>.pw.toml with the file's SHA-512 as reported by Modrinth. It never
searches or guesses: the caller names the slug and the exact version number, which comes from the
loader's own "missing dependency" report. Every pin is appended to docs/evidence/dependency-pins.csv
with the reason, so these additions stay distinguishable from manifest mods.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "pack"))
import pin_modrinth as pin  # noqa: E402

USER_AGENT = "eog-pack-tooling/1.0 (dependency pinning)"
LEDGER = ROOT / "docs" / "evidence" / "dependency-pins.csv"
FIELDS = ["slug", "name", "version", "license", "side", "required_by", "reason", "file", "sha512"]


def get(url: str):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def choose_side(project: dict) -> str:
    client, server = project.get("client_side"), project.get("server_side")
    if server == "unsupported":
        return "client"
    if client == "unsupported":
        return "server"
    return "both"


def select_version(versions: list[dict], number: str) -> dict:
    matches = [v for v in versions if v["version_number"] == number and "neoforge" in v["loaders"]
               and "1.21.1" in v["game_versions"]]
    if len(matches) != 1:
        raise SystemExit(f"expected exactly one NeoForge 1.21.1 version {number!r}, found {len(matches)}")
    return matches[0]


def render(project: dict, version: dict, side: str) -> tuple[str, dict]:
    files = [f for f in version["files"] if f.get("primary")] or version["files"][:1]
    if len(files) != 1 or not files[0]["filename"].lower().endswith(".jar"):
        raise SystemExit("version has no single primary jar")
    file = files[0]
    text = (f"name = {pin.toml_str(project['title'])}\n"
            f"filename = {pin.toml_str(file['filename'])}\n"
            f"side = {pin.toml_str(side)}\n\n[download]\n"
            f"url = {pin.toml_str(file['url'])}\n"
            'hash-format = "sha512"\n'
            f"hash = {pin.toml_str(file['hashes']['sha512'])}\n\n"
            f"[update.modrinth]\nmod-id = {pin.toml_str(project['id'])}\nversion = {pin.toml_str(version['id'])}\n")
    return text, file


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("slug")
    parser.add_argument("version", help="exact Modrinth version_number")
    parser.add_argument("--required-by", required=True, help="mods that need it, as reported by the loader")
    parser.add_argument("--reason", required=True)
    args = parser.parse_args()
    project = get("https://api.modrinth.com/v2/project/" + urllib.parse.quote(args.slug))
    query = urllib.parse.urlencode({"loaders": json.dumps(["neoforge"]), "game_versions": json.dumps(["1.21.1"])})
    versions = get(f"https://api.modrinth.com/v2/project/{project['id']}/version?{query}")
    version = select_version(versions, args.version)
    side = choose_side(project)
    text, file = render(project, version, side)
    target = ROOT / "pack" / "mods" / (pin.slug(project["slug"]) + ".pw.toml")
    if target.exists():
        raise SystemExit(f"{target.name} already exists; not overwriting")
    target.write_text(text, encoding="utf-8", newline="\n")
    new = not LEDGER.exists()
    with LEDGER.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        if new:
            writer.writeheader()
        writer.writerow({"slug": project["slug"], "name": project["title"], "version": args.version,
                         "license": project["license"]["id"], "side": side, "required_by": args.required_by,
                         "reason": args.reason, "file": file["filename"], "sha512": file["hashes"]["sha512"]})
    print(json.dumps({"pinned": target.name, "version": args.version, "side": side, "license": project["license"]["id"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
