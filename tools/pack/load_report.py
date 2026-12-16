"""Summarise a NeoForge mod-loading failure log (PKG-006 evidence).

Reads a headless run log and groups the loader's own "Missing or unsupported mandatory dependencies",
"Unsupported installed optional dependencies" and "Incompatibilities" blocks, plus FATAL lines, into a
small JSON report: for every dependency the number of mods that ask for it, the expected range and
the version found. No game content is read; only the log text.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ENTRY = re.compile(r"Mod ID: '([^']+)', Requested by: '([^']+)', Expected range: '([^']*)', Actual version: '([^']*)'")
INVALID = re.compile(r"File (\S+\.jar) is not a valid mod file")
FATAL_REQUIRES = re.compile(r"Mod (\S+) requires (\S+) (.+)$")


def summarise(text: str) -> dict:
    section = ""
    groups: dict[str, dict[str, dict]] = {"mandatory": defaultdict(dict), "optional": defaultdict(dict)}
    incompatible: list[str] = []
    for line in text.splitlines():
        if "Missing or unsupported mandatory dependencies" in line:
            section = "mandatory"
        elif "Unsupported installed optional dependencies" in line:
            section = "optional"
        elif "Incompatibilities between mods" in line:
            section = "incompat"
        elif "/FATAL]" in line or "Error during pre-loading" in line:
            section = ""
        match = ENTRY.search(line)
        if match and section in groups:
            dep, requester, expected, actual = match.groups()
            entry = groups[section][dep]
            entry.setdefault("requested_by", []).append(requester)
            entry["expected"] = expected
            entry["actual"] = actual
        elif section == "incompat" and line.strip().startswith(("Mod ID", "\tMod")):
            incompatible.append(line.strip()[:200])
    invalid = sorted(set(INVALID.findall(text)))
    result = {"invalid_files": invalid, "incompatibilities": incompatible[:20]}
    for kind in ("mandatory", "optional"):
        items = []
        for dep, entry in sorted(groups[kind].items(), key=lambda kv: (-len(kv[1]["requested_by"]), kv[0])):
            items.append({"dependency": dep, "needed_by": len(entry["requested_by"]),
                          "example_requesters": entry["requested_by"][:2], "expected": entry["expected"],
                          "actual": entry["actual"]})
        result[kind] = items
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("log")
    parser.add_argument("--out", help="write the full JSON here")
    parser.add_argument("--top", type=int, default=0, help="print only the first N dependencies per kind")
    args = parser.parse_args()
    report = summarise(Path(args.log).read_text(encoding="utf-8", errors="replace"))
    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=1), encoding="utf-8", newline="\n")
    shown = dict(report)
    if args.top:
        for kind in ("mandatory", "optional"):
            shown[kind] = report[kind][: args.top]
    summary = {"invalid_files": report["invalid_files"], "mandatory_count": len(report["mandatory"]),
               "optional_count": len(report["optional"]), "incompatibilities": len(report["incompatibilities"])}
    print(json.dumps(summary))
    if args.top:
        for kind in ("mandatory", "optional"):
            for item in shown[kind]:
                print(kind[:3], item["dependency"], "x%d" % item["needed_by"], "exp", item["expected"], "have", item["actual"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
