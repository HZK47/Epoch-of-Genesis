"""Lite install profile selector (PERF-002, AD-076).

Lite leaves out client-only cosmetic mods: animation, sound, particle, shader, Distant Horizons, menu cosmetics and
extra map overlays (structure doc, performance section). Content mods stay because a client must match the server,
and always-on performance, library and core mods stay (PERF-005). The selector works from the manifest CSV: a mod is
dropped when its Side is "Client only", its Decision/Area are not protected and its purpose text matches a cosmetic
keyword. The result is a reviewable list, not a final verdict: run it and read the output before using it.
"""
import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / 'docs' / 'spec' / 'csv' / 'mod_manifest.csv'

PROTECTED_AREAS = {'Performance', 'Library', 'Multiplayer & admin', 'Pack scripting'}
PROTECTED_DECISIONS = {'Core', 'Library'}
# Reviewed by hand (AD-076 update): matched the cosmetic keywords but are quest content, performance options or
# loading and lighting fixes, so Lite keeps them.
KEEP = {'Certain Questing Additions', "Reese's Sodium Options", 'Better World Loading', 'Lighty',
        'Sodium Shadowy Path Blocks (SSPB)', 'Euphoria Patches'}
COSMETIC = re.compile(
    r'\b(animation|animations|animated|sound|sounds|ambient|audio|music|particle|particles|shader|shaders|'
    r'distant horizons|lod|menu|title screen|loading screen|minimap overlay|map overlay|overlay|visual|'
    r'cosmetic|skin|skins|emissive|glow|lighting|dynamic light|camera|bobbing|footstep)\b', re.I)


def is_lite_exclusion(row):
    """row: dict with Mod, Area, Decision, Purpose and role in the pack, Side."""
    if row.get('Side', '').strip() != 'Client only':
        return False
    if row.get('Mod') in KEEP:
        return False
    if row.get('Area') in PROTECTED_AREAS or row.get('Decision') in PROTECTED_DECISIONS:
        return False
    if row.get('Decision', '').startswith('Core'):
        return False
    return bool(COSMETIC.search(row.get('Purpose and role in the pack', '')))


def lite_exclusions(manifest=MANIFEST):
    with open(manifest, encoding='utf-8', errors='replace', newline='') as handle:
        return [row['Mod'] for row in csv.DictReader(handle) if is_lite_exclusion(row)]


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    names = lite_exclusions()
    sys.stdout.write('%d mods\n' % len(names))
    for name in names:
        sys.stdout.write(name + '\n')
