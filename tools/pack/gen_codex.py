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

STRUCTURE = ROOT / 'docs' / 'spec' / '03 Structure doc.md'
ERA_NAMES = ['Settlement', 'Industrialization', 'Dimensional science', 'End conquest', 'Convergence', 'Genesis',
             'Matter and life', 'Mature civilization']
ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII']
MILESTONE = re.compile(r'^\*\*(VIII|VII|VI|IV|V|III|II|I)-(\d+) ([^*]+?)\.?\*\*\s*(.*)$')
PAGE_CHARS = 420

CATEGORIES = [
    ('blocks', 'Blocks', 'minecraft:crafting_table', 'Placeable machines and stations.'),
    ('items', 'Items', 'minecraft:compass', 'Tools, charms and consumables.'),
    ('gadgets', 'Gadgets', 'minecraft:redstone', 'Belt gadgets: defence, lifeline and utility.'),
    ('systems', 'Systems', 'minecraft:book', 'Rules and mechanics that are not items.'),
    ('modules', 'Dragon modules', 'minecraft:dragon_head', 'The 16 modules of the Primordial Dragon fight.'),
    ('realms', 'Realms', 'minecraft:ender_eye', 'The 16 realms: zones, bosses, conquest and survey.'),
] + [('era%d' % (i + 1), 'Era %s: %s' % (ROMAN[i], ERA_NAMES[i]), 'minecraft:clock',
      'What the structure doc says happens in this era.') for i in range(8)]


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


def clean(text):
    text = re.sub(r'\*\*|`', '', text)
    text = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', text)
    return text.strip()


def split_pages(text):
    """Pages of at most PAGE_CHARS characters, broken at sentence ends where possible."""
    pages, current = [], ''
    for sentence in re.split(r'(?<=[.!?])\s+', text):
        while len(sentence) > PAGE_CHARS:
            cut = sentence.rfind(' ', 0, PAGE_CHARS)
            cut = cut if cut > 0 else PAGE_CHARS
            if current:
                pages.append(current)
                current = ''
            pages.append(sentence[:cut])
            sentence = sentence[cut:].lstrip()
        if current and len(current) + 1 + len(sentence) > PAGE_CHARS:
            pages.append(current)
            current = sentence
        else:
            current = (current + ' ' + sentence).strip()
    if current:
        pages.append(current)
    return pages


def milestones():
    """(era index 1-8, number, title, text) for every milestone line in the structure doc."""
    out = []
    with open(STRUCTURE, encoding='utf-8', errors='replace') as handle:
        for line in handle:
            m = MILESTONE.match(line.strip())
            if m:
                out.append((ROMAN.index(m.group(1)) + 1, int(m.group(2)), m.group(3).strip(), clean(m.group(4))))
    return out


def table_rows(header_prefix):
    """Rows (cell lists) of every structure doc table whose header line starts with header_prefix."""
    rows, inside = [], False
    with open(STRUCTURE, encoding='utf-8', errors='replace') as handle:
        for line in handle:
            line = line.strip()
            if line.startswith(header_prefix):
                inside = True
                continue
            if inside:
                if not line.startswith('|'):
                    inside = False
                elif not set(line) <= set('|- '):
                    rows.append([clean(c) for c in line.strip('|').split('|')])
    return rows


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
    for era, number, title, text in milestones():
        key = 'era%d_%02d_%s' % (era, number, re.sub(r'[^a-z0-9]+', '_', title.lower()).strip('_')[:32].rstrip('_'))
        write(lang / 'entries' / (key + '.json'), {
            'name': '%s-%d %s' % (ROMAN[era - 1], number, title),
            'icon': 'minecraft:clock',
            'category': 'cdg:era%d' % era,
            'pages': [{'type': 'patchouli:text', 'text': page} for page in split_pages(text)] or
                     [{'type': 'patchouli:text', 'text': title}],
        })
        count += 1
    for tier, module, attacks, counter in table_rows('| Tier / phase | Module |'):
        key = 'module_' + re.sub(r'[^a-z0-9]+', '_', module.lower()).strip('_')
        text = 'Tier / phase: %s. Attacks: %s. Counterplay: %s' % (tier, attacks, counter)
        write(lang / 'entries' / (key + '.json'), {
            'name': module + ' module', 'icon': 'minecraft:dragon_head', 'category': 'cdg:modules',
            'pages': [{'type': 'patchouli:text', 'text': page} for page in split_pages(text)]})
        count += 1
    for realm, zones, bosses, conquest, survey in table_rows('| Realm | Zones | Bosses | Conquest | Survey |'):
        key = 'realm_' + re.sub(r'[^a-z0-9]+', '_', realm.lower()).strip('_')
        text = 'Zones: %s. Bosses: %s. Conquest: %s. Survey: %s' % (zones, bosses, conquest, survey)
        write(lang / 'entries' / (key + '.json'), {
            'name': realm, 'icon': 'minecraft:ender_eye', 'category': 'cdg:realms',
            'pages': [{'type': 'patchouli:text', 'text': page} for page in split_pages(text)]})
        count += 1
    return count


if __name__ == '__main__':
    sys.stdout.write('%d entries\n' % generate())
