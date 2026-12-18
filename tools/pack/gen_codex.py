"""Generate the first Codex pages from custom_content.csv (QST-002, AD-078).

A Patchouli book `cdg:codex` with one entry per custom content row (42 rows: items, blocks, gadgets, systems) in four
categories. The text is the row's one-line description plus its era; mechanic pages (about 90 planned) and the 16
module pages are not written yet. Output goes to companion/src/main/resources/data/cdg/patchouli_books/codex/.
"""
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSV = ROOT / 'docs' / 'spec' / 'csv' / 'custom_content.csv'
RES = ROOT / 'companion' / 'src' / 'main' / 'resources'
BOOK = RES / 'data' / 'cdg' / 'patchouli_books' / 'codex'

CATEGORIES = [
    ('blocks', 'Blocks', 'minecraft:crafting_table', 'Placeable machines and stations.'),
    ('items', 'Items', 'minecraft:compass', 'Tools, charms and consumables.'),
    ('gadgets', 'Gadgets', 'minecraft:redstone', 'Belt gadgets: defence, lifeline and utility.'),
    ('systems', 'Systems', 'minecraft:book', 'Rules and mechanics that are not items.'),
]


# Built behaviour that differs from the spec line (AD-060, AD-062, AD-064..066).
OVERRIDES = {
    'cdg:codex_lens': 'Use on a block to read its name, id (click to copy for a Codex or EMI search), source mod and tags.',
    'cdg:colony_ledger': 'Lists the MineColonies colonies you own: name, id, centre and citizen count.',
    'cdg:blueprint_table': 'Hands out the Structurize Scan Tool and Build Tool you lack. Scans are built by a MineColonies Builder.',
    'cdg:field_lab': 'Hold a sample in the other hand: reports its provenance and, for a realm gem, its realm and element.',
    'cdg:survey_drone': 'Counts ores in the loaded chunks around you and lists the top results; five minute cooldown.',
}


def category_of(kind):
    if kind.startswith('Block'):
        return 'blocks'
    if kind.startswith('Gadget'):
        return 'gadgets'
    if kind.startswith(('Item', 'Armour', 'Potion', 'Ritual', 'Apotheosis')):
        return 'items'
    return 'systems'


def slug(registry_id, name):
    base = registry_id.split(':', 1)[-1] if registry_id.startswith('cdg:') else name
    return re.sub(r'[^a-z0-9_]+', '_', base.lower()).strip('_')[:48].rstrip('_')


def icon_for(registry_id):
    """The item id when the companion has an item model for it, else a plain book."""
    if registry_id.startswith('cdg:'):
        path = registry_id.split(':', 1)[1]
        if (RES / 'assets' / 'cdg' / 'models' / 'item' / (path + '.json')).exists():
            return registry_id
    return 'minecraft:book'


def rows():
    with open(CSV, encoding='utf-8', errors='replace', newline='') as handle:
        return list(csv.DictReader(handle))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8', newline='\n')


def generate(book=BOOK):
    write(book / 'book.json', {
        'name': 'Codex',
        'landing_text': 'The Epochs of Genesis Codex. Pages are added as each mechanic is documented.',
        'version': 1,
    })
    lang = book / 'en_us'
    for index, (key, name, icon, text) in enumerate(CATEGORIES):
        write(lang / 'categories' / (key + '.json'), {'name': name, 'description': text, 'icon': icon, 'sortnum': index})
    used = set()
    count = 0
    for row in rows():
        registry_id = row['Registry ID (proposed)'].strip()
        name = row['Name'].strip()
        key = slug(registry_id, name)
        if not key or key in used:
            key = key + '_' + str(count)
        used.add(key)
        text = '%s\n$(br2)Era: %s\n$(br2)%s' % (OVERRIDES.get(registry_id, row['What it does'].strip()), row['Era'].strip() or 'any', row['Kind'].strip())
        write(lang / 'entries' / (key + '.json'), {
            'name': name,
            'icon': icon_for(registry_id),
            'category': 'cdg:' + category_of(row['Kind']),
            'pages': [{'type': 'patchouli:text', 'text': text}],
        })
        count += 1
    return count


if __name__ == '__main__':
    sys.stdout.write('%d entries\n' % generate())
