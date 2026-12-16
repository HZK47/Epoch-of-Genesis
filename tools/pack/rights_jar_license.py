"""Record the licence each non-Modrinth pin declares in its own JAR metadata (PKG-007, second pass).

Reads only `license` from META-INF/neoforge.mods.toml of the installed JAR (the file the installer
fetched from the pinned URL, found by file name in --mods). Rights-held mods are skipped and never
opened (OD-011: the research-read hold stays). The value is self-declared by the mod author and is
not verified against the upstream repository.
"""
from __future__ import annotations

import argparse
import csv
import sys
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "pack"))
import rights_matrix  # noqa: E402

FIELDS = ["mod", "filename", "source", "declared_license", "status"]


def declared_license(jar: Path) -> str:
    """Return the declared licence string, or '' when absent or unreadable."""
    try:
        with zipfile.ZipFile(jar) as archive:
            data = tomllib.loads(archive.read("META-INF/neoforge.mods.toml").decode("utf-8"))
    except (OSError, KeyError, zipfile.BadZipFile, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return ""
    value = data.get("license", "")
    return value.strip() if isinstance(value, str) else ""


def source_of(pin: dict) -> str:
    if "curseforge" in pin.get("update", {}):
        return "curseforge"
    url = pin.get("download", {}).get("url", "")
    return "modrinth" if "modrinth" in url else "direct"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--mods", default=str(ROOT / ".tmp" / "install-client" / "mods"))
    parser.add_argument("--out", default=str(ROOT / "docs" / "evidence" / "rights-matrix-nonmodrinth.csv"))
    args = parser.parse_args()
    held = rights_matrix.held_names(ROOT / "docs/spec/csv/mod_manifest.csv", ROOT / "docs/research/artifact-rights-hold.json")
    rows = []
    for path in sorted((ROOT / "pack" / "mods").glob("*.pw.toml")):
        pin = tomllib.loads(path.read_text(encoding="utf-8"))
        source = source_of(pin)
        if source == "modrinth":
            continue
        if pin["name"] in held:
            rows.append({"mod": pin["name"], "filename": pin["filename"], "source": source, "declared_license": "", "status": "held-not-read"})
            continue
        jar = Path(args.mods) / pin["filename"]
        if not jar.is_file():
            rows.append({"mod": pin["name"], "filename": pin["filename"], "source": source, "declared_license": "", "status": "jar-not-installed"})
            continue
        text = declared_license(jar)
        rows.append({"mod": pin["name"], "filename": pin["filename"], "source": source, "declared_license": text,
                     "status": "declared" if text else "none-declared"})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["status"]] = counts.get(row["status"], 0) + 1
    print({"rows": len(rows), **counts})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
