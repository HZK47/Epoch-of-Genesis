"""Generate the 42 FTB Quests chapter skeletons (QST-001, AD-077).

8 eras x 3 lanes (Steward, Engineer, Adventurer), one chapter per realm (16), one for the Primordial Dragon and one for
the Codex and settings. Chapters are empty skeletons: ids, titles, icons and order only. Quest content is a later job.
Output goes to pack/config/ftbquests/quests/ (chapters/*.snbt, chapter_groups.snbt). Ids are derived from the chapter
file name, so reruns are byte-identical.
"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'pack' / 'config' / 'ftbquests' / 'quests'

ERAS = ['Settlement', 'Industrialization', 'Dimensional science', 'End conquest', 'Convergence', 'Genesis',
        'Matter and life', 'Mature civilization']
LANES = [('steward', 'Steward', 'minecraft:wheat'), ('engineer', 'Engineer', 'minecraft:redstone'),
         ('adventurer', 'Adventurer', 'minecraft:iron_sword')]
REALMS = ['nether', 'aether', 'tropics', 'undergarden', 'twilight_forest', 'iceika', 'bumblezone', 'chrono_dawn',
          'otherside', 'arcana', 'divine_twilight', 'abyss', 'eternal_starlight', 'voidscape', 'vethea', 'astral']
ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII']


def quest_id(key):
    return hashlib.sha256(key.encode('utf-8')).hexdigest()[:16].upper()


def chapters():
    """(filename, title, icon, group) in display order."""
    out = []
    for e, era in enumerate(ERAS):
        for slug, lane, icon in LANES:
            out.append(('era%d_%s' % (e + 1, slug), 'Era %s: %s (%s)' % (ROMAN[e], era, lane), icon, 'eras'))
    for realm in REALMS:
        out.append(('realm_' + realm, realm.replace('_', ' ').title(), 'minecraft:ender_eye', 'realms'))
    out.append(('primordial_dragon', 'The Primordial Dragon', 'minecraft:dragon_head', ''))
    out.append(('codex_and_settings', 'Codex and settings', 'minecraft:book', ''))
    return out


def chapter_text(index, filename, title, icon, group):
    # Values are comma separated: FTB Quests accepts both forms and the repository SNBT validator (nbtlib) needs commas.
    return ('{\n\tid: "%s",\n\tgroup: "%s",\n\torder_index: %d,\n\tfilename: "%s",\n\ttitle: "%s",\n'
            '\ticon: { id: "%s" },\n\tdefault_quest_shape: "",\n\tquests: [ ]\n}\n'
            % (quest_id('chapter:' + filename), quest_id('group:' + group) if group else '', index, filename, title, icon))


def groups_text():
    names = [('eras', 'Eras'), ('realms', 'Realms')]
    body = ',\n'.join('\t\t{\n\t\t\tid: "%s",\n\t\t\ttitle: "%s"\n\t\t}' % (quest_id('group:' + key), title) for key, title in names)
    return '{\n\tchapter_groups: [\n' + body + '\n\t]\n}\n'


def generate(out=OUT):
    (out / 'chapters').mkdir(parents=True, exist_ok=True)
    items = chapters()
    for index, (filename, title, icon, group) in enumerate(items):
        (out / 'chapters' / (filename + '.snbt')).write_text(
            chapter_text(index, filename, title, icon, group), encoding='utf-8', newline='\n')
    (out / 'chapter_groups.snbt').write_text(groups_text(), encoding='utf-8', newline='\n')
    return len(items)


if __name__ == '__main__':
    sys.stdout.write('%d chapters\n' % generate())
