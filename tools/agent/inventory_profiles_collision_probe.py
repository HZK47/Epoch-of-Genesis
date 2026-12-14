"""Inspect one exact excluded candidate using the bounded case-collision class probe.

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
RECORD_ID = 'excluded:000004'
EXPECTED_SHA256 = '05f1b8660f74f543fba61d4ce7cf8632d4c69a95b7c15b1a6fd442be2e397ca6'
SOURCE_URL = 'https://api.modrinth.com/maven/maven/modrinth/O7RBXm3n/vjuNnHLv/O7RBXm3n-vjuNnHLv.jar'
DEFAULT_JAR = ROOT / '.cache/mod-research/artifacts' / ('excluded-000004--' + EXPECTED_SHA256 + '.jar')

def inspect():
    result = base.inspect(DEFAULT_JAR, EXPECTED_SHA256)
    result['record_id'] = RECORD_ID
    result['source_url'] = SOURCE_URL
    result['scope'] = 'Excluded, unselected research candidate; exclusion unchanged. Static class constant-pool evidence only; runtime is unverified.'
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
