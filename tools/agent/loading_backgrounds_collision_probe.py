"""Inspect one exact reserve candidate using the bounded case-collision class probe.

This wrapper pins the artifact hash and retains all generic archive rejections. It
never selects, installs, extracts, imports, decompiles, or executes mod code.
"""
from __future__ import annotations
import json
from pathlib import Path
import sys
import zipfile
import nolijium_collision_probe as base

ROOT = Path(__file__).resolve().parents[2]
RECORD_ID = 'reserve:000088'
EXPECTED_SHA256 = 'b6a8294942e841c3844254fa4eb1dbb88d1ffe2674aa1829e3f9eccf36a775ba'
SOURCE_URL = 'https://api.modrinth.com/maven/maven/modrinth/dH40biZd/JlI4EiOe/dH40biZd-JlI4EiOe.jar'
DEFAULT_JAR = ROOT / '.cache/mod-research/artifacts' / ('reserve-000088--' + EXPECTED_SHA256 + '.jar')

def inspect():
    result = base.inspect(DEFAULT_JAR, EXPECTED_SHA256)
    result['record_id'] = RECORD_ID
    result['source_url'] = SOURCE_URL
    result['scope'] = 'Reserve, unselected research candidate; reserve status unchanged. Static class constant-pool evidence only; runtime is unverified.'
    return result

def main():
    try:
        print(json.dumps(inspect(), ensure_ascii=True, sort_keys=True, separators=(',', ':')))
        return 0
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        return 1

if __name__ == '__main__':
    raise SystemExit(main())
