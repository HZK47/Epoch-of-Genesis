"""Inspect only the exact researched BlockFront JAR without extracting or executing it."""
import json
import sys
from pathlib import Path
import nolijium_collision_probe as base

RECORD_ID = 'reserve:000039'
EXPECTED_SHA256 = '49379e77141cf00cfa5713188f22fd0f8a47e1e8b7ae3b7f2c1eedc1c4a359a5'
ROOT = Path(__file__).resolve().parents[2]
DEFAULT_JAR = ROOT / '.cache/mod-research/artifacts' / ('reserve-000039--' + EXPECTED_SHA256 + '.jar')

def main():
    if len(sys.argv) != 1:
        print('ERROR: this probe accepts no arguments', file=sys.stderr)
        return 1
    previous = base.RECORD_ID
    try:
        base.RECORD_ID = RECORD_ID
        result = base.inspect(DEFAULT_JAR, EXPECTED_SHA256)
        print(json.dumps(result, ensure_ascii=True, sort_keys=True, separators=(',', ':')))
        return 0
    except (ValueError, OSError, base.zipfile.BadZipFile) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        return 1
    finally:
        base.RECORD_ID = previous

if __name__ == '__main__':
    raise SystemExit(main())
