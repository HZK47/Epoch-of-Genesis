"""Generate the 42 FTB Quests chapters (QST-001, AD-077, AD-080).

8 eras x 3 lanes (Steward, Engineer, Adventurer), one chapter per realm (16), one for the Primordial Dragon and one for
the Codex and settings. Era lane chapters hold two checkmark quests built from the structure doc's era table: the
lane's content and the era's exit milestone (which depends on the first). Realm chapters hold a Conquest and a Survey quest from the realm tables. The Primordial Dragon chapter has one quest per module and the Codex chapter one reading quest.
Output goes to pack/config/ftbquests/quests/ (chapters/*.snbt, chapter_groups.snbt). Ids are derived from names, so
reruns are byte-identical. Values are comma separated: FTB Quests accepts them and nbtlib (the repository validator)
needs them.
"""
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STRUCTURE = ROOT / 'docs' / 'spec' / '03 Structure doc.md'
OUT = ROOT / 'pack' / 'config' / 'ftbquests' / 'quests'

ERAS = ['Settlement', 'Industrialization', 'Dimensional science', 'End conquest', 'Convergence', 'Genesis',
        'Matter and life', 'Mature civilization']
LANES = [('steward', 'Steward', 'minecraft:wheat'), ('engineer', 'Engineer', 'minecraft:redstone'),
         ('adventurer', 'Adventurer', 'minecraft:iron_sword')]
REALMS = ['nether', 'aether', 'tropics', 'undergarden', 'twilight_forest', 'iceika', 'bumblezone', 'chrono_dawn',
          'otherside', 'arcana', 'divine_twilight', 'abyss', 'eternal_starlight', 'voidscape', 'vethea', 'astral']
# Experience-level-free XP points granted per quest (AD-082): exit milestones pay more. Placeholder balance numbers.
XP_DEFAULT = 100
# Lightman's Currency gold coins paid for major quests (placeholder balance, AD-082).
COIN_REWARD = {'Exit milestone': 2, 'Conquest': 1}
XP_REWARD = {'Exit milestone': 500, 'Conquest': 300}
ROMAN = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII']

# Item tasks for the Era I-V and VIII lane content quests (AD-081). Ids were checked against the item models of the installed jars;
# every other quest stays a checkmark until its era is designed in detail.
ITEM_TASKS = {
    'era1_steward': ['minecolonies:blockhuttownhall', 'minecolonies:blockhutbuilder', 'minecolonies:blockhutfarmer',
                     'farmersdelight:cooking_pot'],
    'era1_engineer': ['create:andesite_alloy', 'create:water_wheel', 'create:mechanical_press',
                      'sophisticatedstorage:chest'],
    'era1_adventurer': ['irons_spellbooks:scroll', 'apotheosis:gem'],
    'era2_steward': ['minecolonies:blockhutuniversity', 'lightmanscurrency:coin_iron', 'lightmanscurrency:trading_core',
                     'cdg:colony_ledger'],
    'era2_engineer': ['create:brass_ingot', 'immersiveengineering:ingot_steel', 'mekanism:metallurgic_infuser',
                      'powah:energizing_orb', 'pipez:item_pipe', 'pipez:energy_pipe'],
    'era2_adventurer': ['ars_nouveau:novice_spell_book', 'occultism:book_of_binding_empty',
                        'cdg:codex_lens'],
    'era3_steward': ['minecolonies:blockhutguardtower', 'minecolonies:blockhutarchery', 'cdg:expedition_beacon'],
    'era3_adventurer': ['cdg:gadget_cell', 'cdg:hazard_suit_heat', 'cdg:grapple_coil'],
    'era4_adventurer': ['cdg:aegis_nullifier_1', 'cdg:kinetic_dampener_1'],
    'era5_adventurer': ['cdg:primordial_alloy', 'cdg:arcane_anvil'],
    'era3_engineer': ['ae2:controller', 'mekanism:ultimate_control_circuit', 'modern_industrialization:bronze_boiler',
                      'pneumaticcraft:drone', 'computercraft:computer_normal', 'integrateddynamics:variable'],
    'era4_engineer': ['draconicevolution:draconium_ingot', 'draconicevolution:wyvern_core'],
    'era5_steward': ['minecolonies:blockhutmechanic'],
    'era5_engineer': ['mekanism:pellet_antimatter'],
    'era6_adventurer': ['cdg:primordial_anvil'],
    'era8_engineer': ['ad_astra:tier_1_rocket'],
    'era4_steward': ['minecolonies:blockhutcook'],
    'era6_engineer': ['draconicevolution:awakened_core'],
    'era6_steward': ['minecolonies:blockhuthospital'],
    'era7_engineer': ['hostilenetworks:sim_chamber', 'hostilenetworks:loot_fabricator', 'modern_industrialization:replicator'],
    'era7_steward': ['minecolonies:blockhutcrusher'],
    'era7_adventurer': ['cdg:reinforced_anvil'],
    'era8_adventurer': ['cdg:continuity_anchor'],
}


def quest_id(key):
    return hashlib.sha256(key.encode('utf-8')).hexdigest()[:16].upper()


def esc(text):
    return text.replace('\\', '\\\\').replace('"', '\\"')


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


def era_rows(structure=STRUCTURE):
    """Era table of the structure doc: era index (0-7) -> (entry gate, steward, engineer, adventurer, exit)."""
    rows = {}
    with open(structure, encoding='utf-8', errors='replace') as handle:
        for line in handle:
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if len(cells) == 6 and ' ' in cells[0]:
                numeral, name = cells[0].split(' ', 1)
                if numeral in ROMAN and name in ERAS:
                    rows[ROMAN.index(numeral)] = tuple(cells[1:])
    return rows


def lane_quests(filename, rows):
    """Quests of an era lane chapter as tuples (id, title, subtitle, description, x, y, dependency)."""
    if not filename.startswith('era'):
        return []
    era = int(filename[3]) - 1
    lane = filename.split('_', 1)[1]
    if era not in rows:
        return []
    gate, steward, engineer, adventurer, exit_ = rows[era]
    content = {'steward': steward, 'engineer': engineer, 'adventurer': adventurer}[lane]
    first = quest_id('quest:' + filename + ':content')
    second = quest_id('quest:' + filename + ':exit')
    return [
        (first, 'Era %s %s' % (ROMAN[era], lane.title()), 'Entry gate: ' + gate, content, 0.0, 0.0, None),
        (second, 'Exit milestone', 'Era %s' % ROMAN[era], exit_, 2.0, 0.0, first),
    ]


def realm_rows(structure=STRUCTURE):
    """Realm tables of the structure doc: realm id -> (zones, bosses, conquest, survey)."""
    rows, inside = {}, False
    with open(structure, encoding='utf-8', errors='replace') as handle:
        for line in handle:
            line = line.strip()
            if line.startswith('| Realm | Zones | Bosses | Conquest | Survey |'):
                inside = True
            elif inside and not line.startswith('|'):
                inside = False
            elif inside and not set(line) <= set('|- '):
                cells = [c.strip().replace('**', '').replace('`', '') for c in line.strip('|').split('|')]
                if len(cells) == 5:
                    rows[cells[0].lower().replace(' ', '_')] = tuple(cells[1:])
    return rows


def realm_quests(filename, rows):
    """Conquest and Survey quests of a realm chapter, from the realm tables."""
    realm = filename[len('realm_'):] if filename.startswith('realm_') else None
    if realm not in rows:
        return []
    zones, bosses, conquest, survey = rows[realm]
    return [
        (quest_id('quest:' + filename + ':conquest'), 'Conquest', 'Bosses: ' + bosses, conquest, 0.0, 0.0, None),
        (quest_id('quest:' + filename + ':survey'), 'Survey', 'Zones: ' + zones, survey, 2.0, 0.0, None),
    ]


def module_rows(structure=STRUCTURE):
    """The 16 dragon modules: (tier and phase, module, attacks, counterplay) from 'The 16 modules' table."""
    rows, inside = [], False
    with open(structure, encoding='utf-8', errors='replace') as handle:
        for line in handle:
            line = line.strip()
            if line.startswith('| Tier / phase | Module |'):
                inside = True
            elif inside and not line.startswith('|'):
                inside = False
            elif inside and not set(line) <= set('|- '):
                cells = [c.strip().replace('**', '').replace('`', '') for c in line.strip('|').split('|')]
                if len(cells) == 4:
                    rows.append(tuple(cells))
    return rows


def dragon_quests(filename, modules):
    """One checkmark quest per module in a 4 x 4 grid; the Codex chapter gets a single reading quest."""
    if filename == 'codex_and_settings':
        return [(quest_id('quest:codex:open'), 'Open the Codex', 'Given when you place a Town Hall',
                 'The pack journal: one page per mechanic, dragon module and realm.', 0.0, 0.0, None)]
    if filename != 'primordial_dragon':
        return []
    return [(quest_id('quest:dragon:' + module.lower()), module + ' module', 'Tier / phase: ' + tier,
             'Counterplay: ' + counter, float(i % 4 * 2), float(i // 4 * 2), None)
            for i, (tier, module, attacks, counter) in enumerate(modules)]


def task_lines(qid, filename):
    items = ITEM_TASKS.get(filename) if qid == quest_id('quest:' + filename + ':content') else None
    if not items:
        return '{ id: "%s", type: "checkmark" }' % quest_id('task:' + qid)
    return ', '.join('{ id: "%s", type: "item", item: { id: "%s", count: 1 } }' % (quest_id('task:' + qid + ':' + i), i)
                     for i in items)


def quest_text(quest, filename=''):
    qid, title, subtitle, description, x, y, dependency = quest
    lines = ['\t\t{', '\t\t\tid: "%s",' % qid, '\t\t\ttitle: "%s",' % esc(title),
             '\t\t\tsubtitle: "%s",' % esc(subtitle), '\t\t\tx: %sd,' % x, '\t\t\ty: %sd,' % y,
             '\t\t\tdescription: [ "%s" ],' % esc(description)]
    if dependency:
        lines.append('\t\t\tdependencies: [ "%s" ],' % dependency)
    lines.append('\t\t\ttasks: [ %s ],' % task_lines(qid, filename))
    rewards = ['{ id: "%s", type: "xp", xp: %d }' % (quest_id('reward:' + qid), XP_REWARD.get(title, XP_DEFAULT))]
    if title in COIN_REWARD:
        rewards.append('{ id: "%s", type: "item", item: { id: "lightmanscurrency:coin_gold" }, count: %d }'
                       % (quest_id('coin:' + qid), COIN_REWARD[title]))
    lines.append('\t\t\trewards: [ %s ]' % ', '.join(rewards))
    lines.append('\t\t}')
    return '\n'.join(lines)


def chapter_text(index, filename, title, icon, group, quests=()):
    body = '[ ]' if not quests else '[\n' + ',\n'.join(quest_text(q, filename) for q in quests) + '\n\t]'
    return ('{\n\tid: "%s",\n\tgroup: "%s",\n\torder_index: %d,\n\tfilename: "%s",\n\ttitle: "%s",\n'
            '\ticon: { id: "%s" },\n\tdefault_quest_shape: "",\n\tquests: %s\n}\n'
            % (quest_id('chapter:' + filename), quest_id('group:' + group) if group else '', index, filename,
               esc(title), icon, body))


def groups_text():
    names = [('eras', 'Eras'), ('realms', 'Realms')]
    body = ',\n'.join('\t\t{\n\t\t\tid: "%s",\n\t\t\ttitle: "%s"\n\t\t}' % (quest_id('group:' + key), title)
                      for key, title in names)
    return '{\n\tchapter_groups: [\n' + body + '\n\t]\n}\n'


def generate(out=OUT):
    (out / 'chapters').mkdir(parents=True, exist_ok=True)
    rows = era_rows()
    realms = realm_rows()
    modules = module_rows()
    items = chapters()
    for index, (filename, title, icon, group) in enumerate(items):
        (out / 'chapters' / (filename + '.snbt')).write_text(
            chapter_text(index, filename, title, icon, group,
                         lane_quests(filename, rows) + realm_quests(filename, realms) + dragon_quests(filename, modules)),
            encoding='utf-8', newline='\n')
    (out / 'chapter_groups.snbt').write_text(groups_text(), encoding='utf-8', newline='\n')
    return len(items)


if __name__ == '__main__':
    sys.stdout.write('%d chapters\n' % generate())
