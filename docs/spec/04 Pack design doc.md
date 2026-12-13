# Civilization, Dimensions & Genesis — pack design

> **Historical design snapshot — current project: Epochs of Genesis.** Read [owner decisions](../decisions/OWNER_DECISIONS.md) and the [development constitution](../DEVELOPMENT_CONSTITUTION.md) first. OD-001–009 override conflicting fixed-count, client-testing, performance-cut, publication, localization and approval provisions; OD-009 supersedes the second-language portion of OD-008 and requires English only in current scope. Current execution and acceptance criteria are in the updated `csv/plan.csv`, `csv/requirements.csv` and `csv/tests.csv`. Original design text below is retained for provenance.

Dec 12, 2026 · @Henry

## Baseline and coverage

This is the design baseline for a NeoForge 1.21.1 pack of 1,378 mods, all on by default, including nearly all of ATM10's. About 180 of them carry the design and are named here, alongside 17 custom systems, 16 Eye-bearing realms plus the Overworld and End, every vanilla mob tuned, and about 70 new mechanics. Every Minecraft area in the matrix below has a vanilla or mod foundation plus a pack-specific layer, so there are no uncovered areas. The structure doc turns this design into eras, rules and integrations; the mod manifest lists every mod with its role.

**Decisions this baseline assumes** (each can be switched back):

- The Primordial Dragon is summoned with four identical Primordial Crystals. Each crystal fuses one alloy block from every tier, so there are 256 different dragons. Each drops the Aspects of its crystals; Hostile Neural Networks can predict any dragon once all 16 Aspects are collected.
- 48 minerals, three per realm (an ore vein, a grown crystal and a harvested catalyst), each with its own role.
- Three chunk-loader modes: Redstone & Machines (vanilla level 32), Full simulation, and Player-like ecology.
- An energy-only replicator that copies a real item placed in its template slot.
- Shapes for any block come from FramedBlocks and Copycats+, not from new slab, stair or wall registry entries. The one deliberate exception is compressed storage blocks, x1 to x9.
- One energy unit, FE. Mods with their own unit (Mekanism, Draconic Evolution, Ender IO, AE2, GregTech, Modern Industrialization) are set to show FE or run at 1:1 and are relabelled.
- One combat system (Better Combat) and one currency (Lightman's Currency).
- Pack systems run on existing mods wherever one fits: Custom Machinery for megaprojects and the Replicator, Cold Sweat for temperature, The Hordes for Rift Incursions, Bountiful for contracts.
- Everyday jobs (storage, transport, power, processing, chemistry, crafting automation, logic) get 2–5 mods, each with a different focus: simplicity, space, scale or automation. Niche systems and infrastructure keep one.

**Status legend for mods:** ✓ = a NeoForge 1.21.1 file was confirmed on its release page · K = confirmed by the Modrinth check of 12 December 2026; the mod manifest holds the exact build. Every mod in these tables is in the pack and on by default; recheck each file when the lockfile is cut. Names of new content are working names that still need a collision check.

The named mods are the design-relevant core. The road to 1,500+ projects runs through the census waves in the review: libraries, addons and style packs that the core pulls in. Those are not invented here.

### Coverage matrix

| Area | Foundation (vanilla + mods) | This pack's own layer |
| --- | --- | --- |
| Melee | Vanilla weapons and mace, Better Combat movesets, Simply Swords, Apotheosis affixes | Disciplines, posture and stagger, parry window, combo Resonance, Primordial modular weapons |
| Ranged | Bows, crossbows, tridents, Apotheosis gems, IE revolver | Ranger weak points, elemental ammunition through reactions |
| Magic | Iron's Spells 'n Spellbooks, Ars Nouveau, Occultism | Spell schools mapped to elements, lossy mana/source ↔ FE bridge, Arcanist reactions |
| Aerial | Elytra, mace, wind charges, Aether mounts, Create Aeronautics | Skyknight discipline, dive stagger, Gravity Snare and Kinetic Ward counters |
| Defensive tech | Curios slots, Artifacts, Relics | Gadget Belt with a Heat budget: shields, cleanses, stims, blinks, anchors |
| Classes and builds | Apotheosis, gear and spell mods | 8 swappable Disciplines, a hybrid slot at Tier III, alloy cores |
| Bosses | Realm-native bosses, Cataclysm, BOMD, Bosses'Rise, Wither, Dragon | Telegraph rules, Primordial Dragon, Apex re-fights, attunements |
| Biomes and terrain | Terralith, Tectonic, Biomes O' Plenty, realm mods | Zone audit per realm (5+ zones) |
| Structures | YUNG's suite, Dungeons and Taverns, Towns and Towers, Repurposed Structures | Realm relics, return chapters, Eye objectives tied to native structures |
| Dimensions | 16 realm mods plus Ad Astra planets (no Eyes) | Tier gate, 12-Eye End portal, ledger, dual-track Eyes |
| Hazards | Native realm hazards | 8 hazard meters, each with 2+ countermeasures |
| Building blocks | Chipped, Rechiseled, Macaw's, Handcrafted, Supplementaries, Domum Ornamentum | Functional alloy plating (16) |
| Building tools | Building Gadgets 2, Structurize, Create schematics, FramedBlocks, Copycats+ | Colony blueprint workflow |
| Logic and computing | Redstone, CC: Tweaked, Advanced Peripherals, Integrated Dynamics | Peripherals for every pack machine, read-only ledger API |
| Logistics and storage | AE2 and addons, Create logistics, Laser IO, XNet, Pipez, Refined Storage, Functional Storage, Storage Drawers, Colossal Chests | Permission-aware replicator and Bio-Spawner integration |
| Mechanical | Create and addons | Stress ↔ FE converters on one loss rule |
| Industrial and chemistry | Mekanism, IE, Modern Industrialization, PneumaticCraft, GregTech Modern, Industrial Foregoing, Oritech | Capability milestones (any qualifying machine counts) |
| Power | FE, Mekanism fusion, Powah, IE | High-Range Power Bus, Stellar Tokamak (Genesis onward) |
| Farming and food | Farmer's Delight family, Serene Seasons, Productive Bees, Mystical Agriculture, Aquaculture | Colony food demand, Bio scrap feeds |
| Mobs | Vanilla plus realm mobs, Friends & Foes, Creeper/Enderman Overhaul | Per-mob tuning, regional tiers, elite affixes, telegraphs |
| Civilization | MineColonies, Structurize, Trade Post, CreateColonies | Colony services, expedition kits, Rift defence |
| Economy and trade | Lightman's Currency, Trade Post | Provenance tags for replicated and synthetic items |
| PvP and multiplayer | FTB Teams, FTB Chunks, LuckPerms, PvP Flag | PvP ruleset, arenas, team ledger rules |
| Transport | Create trains, Waystones, Aeronautics, Aether mounts | Tiered travel network: waystones cost XP, FE and cooldowns; powered gates for other dimensions |
| Matter and life | HNN (virtual loot) | Replicator, Bio-Spawner, biotech research |
| Simulation | Native tickets | Three loader modes, budgets, fast-forward, job queue |
| QoL and access | EMI, Jade, FTB Quests, Patchouli, Xaero's maps | Codex, readable gates, text labels on all rarities |
| Performance | ModernFix, FerriteCore, Sodium, spark, Chunky | Measured waves, release gates |

## Mod list

The tables below are the design-relevant core, about 180 mods in 15 groups. Each mod has one role; mods that repeat another mod's job and focus are listed as excluded at the end. The other mods in the pack (add-ons, libraries, visuals and performance mods) are in the manifest with their roles.

**Full list:** the tables below are the core. The complete 1,378-mod list, with each mod's purpose and role in the pack, checked NeoForge 1.21.1 build, area and decision, plus the current gap status, is in the [mod manifest](https://claude.ai/artifact/FrADwvwtgKECNU2RjmQ1Xr).

### Performance and stability

| Mod | Role | Status |
| --- | --- | --- |
| ModernFix | Startup time, dynamic resources, memory | ✓ |
| FerriteCore | Memory reduction | ✓ |
| Sodium (NeoForge) | Client rendering | ✓ |
| Lithium (NeoForge) | Server tick optimisations | ✓ |
| ImmediatelyFast | Immediate-mode rendering | K |
| Entity Culling | Skip hidden entities and block entities | K |
| spark | Profiling (release gates) | K |
| Chunky | Bounded pregeneration | ✓ |
| Neruina | Recover from ticking-entity crashes | K |
| Clumps | Merge XP orbs | K |
| Iris | Shaders, switched on by the High client preset | K |

### UI, quality of life and documentation

| Mod | Role | Status |
| --- | --- | --- |
| EMI | Recipe viewer (the one viewer; reads JEI plugins) | K |
| Jade + Jade Addons | Look-at tooltips | K |
| AppleSkin | Food values | K |
| Mouse Tweaks, Inventory Essentials, Crafting Tweaks | Inventory handling | K |
| Controlling, Searchables, Configured, Catalogue | Keybinds, menus, mod list | K |
| Polymorph | Recipe conflict picker | K |
| FTB Quests, FTB Library | Campaign quest graph (the 256-route checker reads it) | ✓ |
| FTB Ultimine | Vein mining | ✓ |
| Xaero's Minimap + World Map | Navigation, waypoints | K |
| Waystones | Fast travel, unlocked by discovery | K |
| Sophisticated Backpacks / Storage | Portable and chest storage with upgrades | K |
| Carry On | Move chests and mobs | K |
| Corpse | Death recovery without despawn | K |
| Comforts | Sleeping bags for expeditions | K |
| Patchouli + Akashic Tome | Guidebooks in one book | K |
| Enchantment Descriptions, Just Enough Effect Descriptions | Readable enchantments and effects | ✓ |
| KubeJS | Pack scripting (recipes, milestones) | ✓ |

### Worldgen and structures

| Mod | Role | Status |
| --- | --- | --- |
| Terralith + Tectonic (or Terratonic) | Overworld terrain and biomes | ✓ |
| Biomes O' Plenty | Extra Overworld and Nether biomes | K |
| Geophilic | Vanilla biome polish | ✓ |
| Incendium | Nether biomes and structures | K |
| Luminous: Nether | Nether biomes and foes | ✓ |
| YUNG's suite (Better Dungeons, Mineshafts, Strongholds, Ocean Monuments, Desert/Jungle Temples, Witch Huts, Nether Fortresses, Bridges, Extras) | Richer vanilla structures; Better Strongholds hosts the 12-Eye portal | ✓ |
| Dungeons and Taverns | Overworld points of interest | ✓ |
| Towns and Towers | Villages and outposts | K |
| Repurposed Structures | Biome-matched structure variants | K |
| Serene Seasons | Seasons for farming and colonies | ✓ |

### Realms

| Mod | Role | Status |
| --- | --- | --- |
| The Aether (+ Deep Aether if confirmed) | Tier I realm | ✓ (Deep Aether ?) |
| Tropicraft | Tier I realm | ✓ |
| The Undergarden | Tier I realm | ✓ |
| The Twilight Forest (+ Final Boss Remake addon) | Tier II realm | ✓ |
| The Bumblezone | Tier II realm | ✓ |
| Chrono Dawn | Tier II realm | ✓ |
| DivineRPG | Iceika (II), Arcana and the Divine Twilight chain (III), Vethea (IV) | ✓ |
| Deeper and Darker | Otherside, Tier III | K |
| Eternal Starlight | Tier IV realm | ✓ |
| Voidscape | Tier IV realm | ✓ |
| Astral Dimension | Tier IV realm (Setback + Astral) | ✓ |

### Mobs and bosses

| Mod | Role | Status |
| --- | --- | --- |
| L\_Ender's Cataclysm | Structure bosses across all three vanilla dimensions | K |
| Bosses of Mass Destruction | Overworld and Nether bosses | ✓ |
| Bosses'Rise | Souls-like side bosses | ✓ |
| Friends & Foes | Vanilla-style mob additions | K |
| Creeper Overhaul, Enderman Overhaul | Biome variants of vanilla mobs | ✓ |
| Guard Villagers | Village defenders | K |
| Mowzie's Mobs, Mutant Monsters | Candidates for extra encounters | ? |

### Combat and equipment

| Mod | Role | Status |
| --- | --- | --- |
| Apotheosis + Apothic Attributes / Enchanting / Spawners | Affixes, gems, enchanting depth, attributes | ✓ |
| Better Combat | Weapon movesets and combos | K |
| Combat Roll | Dodge roll | ✓ |
| Simply Swords | Weapon families with unique abilities | K |
| Artifacts, Relics | Accessory gear | ✓ |
| Curios API, Accessories | Gear slots (Gadget Belt lives here) | K |
| Silent Gear | Part-based tools and armour | ✓ |

### Magic

| Mod | Role | Status |
| --- | --- | --- |
| Iron's Spells 'n Spellbooks | Spell schools, spellbooks, magic bosses | ✓ |
| Ars Nouveau + Ars Elemental | Glyph spellcrafting, magical automation | K |
| Occultism | Ritual summoning, spirit workers | K |
| Reliquary Reincarnations | Magical utility items | K |
| Botania Revived (+ Extra Botany Revived, Masterful Botany) | Natural mana tech | ✓ (unofficial port) |

### Mechanical and industrial

| Mod | Role | Status |
| --- | --- | --- |
| Create (6.x) | Mechanical engineering, trains, logistics | K |
| Create Crafts & Additions | Stress ↔ FE bridge | ✓ |
| Create Enchantment Industry, Slice & Dice, Connected, Deco, Copycats+ | Create depth and shapes | K |
| Create Aeronautics | Flying contraptions | K |
| CreateColonies | Create ↔ Structurize bridge | ✓ |
| Immersive Engineering | Early grids, multiblocks, turrets, revolver | K |
| Mekanism + Generators, Tools, Additions | Ore processing, chemistry, fission, fusion | K |
| Powah | Accessible generators and reactors | K |
| Modern Industrialization | Multiblock industry, nuclear; runs on FE at 1 EU = 1 FE | K |
| PneumaticCraft: Repressurized | Pressure, drones, programmable logic | K |
| GregTech CEu Modern | Deep chemistry and materials; runs on FE at 1 EU = 1 FE | ✓ (7.0.2, labelled beta) |
| Industrial Foregoing | Farm and mob automation | K |
| Oritech | Late-game machines and arcane-tech | K |
| Draconic Evolution | Energy cores, Awakened Draconium, Fusion Crafting for the Primordial Crystals | ✓ (3.1.x, labelled beta) |
| Create: Chemistry | Hands-on chemistry in Create; the accessible entry to the chemistry catalogue | K |
| Flux Networks | Wireless FE networks across distance and dimensions | ✓ |

### Logistics, storage and computing

| Mod | Role | Status |
| --- | --- | --- |
| Applied Energistics 2 | Digital storage and autocrafting | K |
| ExtendedAE, MEGA Cells, Applied Flux, AE2WTLib, Applied Mekanistics | AE2 depth | K |
| Functional Storage, Storage Drawers | Bulk item storage | K |
| Colossal Chests | Huge multiblock chests with no power or network | K |
| Refined Storage | Digital storage built for scale with little setup; the simpler alternative to AE2 | K |
| Pipez, Laser IO, XNet, Modular Routers | Item, fluid and energy transport | K |
| Integrated Dynamics / Tunnels / Terminals | Visual logic networks | K |
| CC: Tweaked + Advanced Peripherals | Programmable computers and peripherals | K |
| RFTools Base / Utility | Utility tech | K |

### Farming, food and resources

| Mod | Role | Status |
| --- | --- | --- |
| Farmer's Delight | Cooking core | ✓ |
| Brewin' and Chewin', Twilight Delight | Food depth | ✓ |
| Productive Bees | Renewable resources after discovery | K |
| Mystical Agriculture + Agradditions | Resource crops after discovery; its Infusion Altar makes the Evolved Ghast Tear | K |
| Aquaculture 2 | Fishing depth | K |
| Hostile Neural Networks | Virtual mob loot | ✓ |

### Civilization and economy

| Mod | Role | Status |
| --- | --- | --- |
| MineColonies + Structurize, BlockUI, MultiPiston, Domum Ornamentum | Colonies and the construction stack | ✓ |
| MineColonies Compatibility and Tweaks addons | Integration | ✓ |
| Trade Post for MineColonies | Markets, new jobs | ✓ |
| Byzantine and other style packs | Colony architecture | ✓ |
| Lightman's Currency | Coins, shops, trading | ✓ |

### Building and decoration

| Mod | Role | Status |
| --- | --- | --- |
| Chipped, Rechiseled | Texture variants of existing blocks | K |
| FramedBlocks, Create: Copycats+ | Any block in any shape | K |
| Supplementaries + Amendments | Functional decoration | ✓ |
| Macaw's (Furniture, Roofs, Doors, Windows, Bridges, Lights, Paths, Fences) | Architecture kits | K |
| Handcrafted, Another Furniture | Furniture | K |
| Decorative Blocks | Beams, supports | K |
| Building Gadgets 2 | Area building tools | K |

### Transport

| Mod | Role | Status |
| --- | --- | --- |
| Create trains (core), Create Aeronautics | Rail and air logistics | K |
| Waystones (above) | Player fast travel | K |
| Immersive Aircraft | Light personal aircraft | ? |

### Multiplayer and administration

| Mod | Role | Status |
| --- | --- | --- |
| FTB Teams, FTB Chunks | Teams, claims, chunk map | ✓ |
| LuckPerms | Permissions | K |
| Simple Voice Chat | Proximity voice | ✓ |

### Space

| Mod | Role | Status |
| --- | --- | --- |
| Ad Astra | Orbital branch after Genesis; no Eyes | ✓ |

### Excluded on purpose

| Mod | Reason |
| --- | --- |
| Every Compat (Wood Good) | Generates variants for every wood × mod pair: padding |
| Replication (Buuz135) | Matter-based; this pack's replicator is energy-only |
| Advent of Ascension | Incomplete realms on 1.21.1; its own level gates fight the pack's |
| Deep Waters, The Steampunk Dimension | Too thin for an Eye-bearing realm |
| Croptopia | Hundreds of food items with little depth |
| Sinytra Connector | Running Fabric mods adds a fragile layer; only if a must-have needs it |
| Thermal series, Alex's Mobs / Caves | No NeoForge 1.21.1 build on Modrinth (checked 12 December 2026) |

## Dimensions

There are 18 required dimensions: the Overworld hub, the End, and 16 Eye-bearing realms in four tiers. Two realms are clusters of native dimensions (Divine Twilight has five, Astral has two), and Ad Astra adds planets with no Eyes. Zone and boss names marked *audit* must be inventoried in game before they are written into quests. The mineral column names each realm's structural mineral; all three minerals per realm are listed under New blocks and variants.

**The 12-Eye End portal:** a stronghold portal already has exactly 12 frame blocks, 3 per side. Each side becomes one tier, and each frame accepts one distinct Eye of that tier. A finished portal therefore *shows* which realms a player mastered.

**Eye tracks:** *Conquest* is the native boss chain. *Survey* is expedition, research or repair objectives. Either track records authentic mastery in the ledger.

### Hub and End

| Dimension | Role | Key content |
| --- | --- | --- |
| Overworld | Colony, industry, transport and trade centre | Terralith terrain, YUNG's structures, Cataclysm and BOMD bosses, MineColonies, Rift Incursions (opt-in) |
| The End | Campaign climax | Reworked Ender Dragon (unlocks End-grade extraction), Primordial ritual (four crystals on the exit portal), 256 Primordial Dragons, outer-island Terminite deposits |

### Tier I: learn the rules

| Realm | Zones | Bosses | Eye: Conquest / Survey | Mineral → alloy | Hazard → counters |
| --- | --- | --- | --- | --- | --- |
| Nether | Crimson and warped forests, soul sand valley, basalt deltas, wastes, plus Incendium and Luminous biomes | Wither; Cataclysm's Netherite Monstrosity and Ignis (optional) | Defeat the Wither / chart a fortress and a bastion and build a heat-proof outpost | Cinderite → Cinder Alloy: high-temperature processing, fire-proof gear | Heat → Fire Resistance, Thermal Regulator, Cinder gear |
| Aether | Highlands, skyroot forests, crystal islands, three dungeon tiers | Slider, Valkyrie Queen, Sun Spirit | Defeat the Sun Spirit / clear the Bronze and Silver dungeons, tame a Moa, chart the archipelago | Zephyrite → Zephyr Alloy: low weight, glide, fall negation | Falling → Aether gear, Grapple Coil, Zephyr gear |
| Tropics | Beaches, rainforest, mangroves, reefs and ocean, islands (*audit* for more) | No native boss chain | Survey only: chart the island chain, recover a sunken relic, complete a reef ecology survey | Verdalite → Verdant Alloy: regeneration, biological reinforcement | Drowning → Tropicraft scuba gear, Pressure Seal |
| Undergarden | Depths, Infected Depths, Puff Mushroom Forest, plus native caverns (*audit*) | Forgotten Guardian | Defeat the Guardian / map the Depths and resist Utheric infection with Rogdorium-infused armour | Umbracite → Umbral Alloy: corrosion resistance, darkvision | Darkness and Utheric infection → Rogdorium infusion, Cleanse Injector, Umbral gear |

### Tier II: expeditions

| Realm | Zones | Bosses | Eye: Conquest / Survey | Mineral → alloy | Hazard → counters |
| --- | --- | --- | --- | --- | --- |
| Twilight Forest | Enchanted Forest, Swamp, Fire Swamp, Dark Forest, Snowy Forest, Glacier, Highlands, Final Plateau | Naga, Lich, Minoshroom, Hydra, Knight Phantoms, Ur-Ghast, Alpha Yeti, Snow Queen; Castle Keeper via addon | Conquest only (native progression locks regions behind bosses; preserved): Snow Queen, then the castle vault | Duskite → Dusk Alloy: durable enchantment carriers | Region curses → native boss progression |
| Iceika | Frozen wastes, ice forests, workshops, ice dungeons (*audit*) | Native boss (*audit*) | Defeat it / open a Snowflake trade route with Workshop merchants and map an ice dungeon | Rimeite → Rime Alloy: cryogenics, reactor coolers | Cold → Iceika armour, Thermal Regulator, Cinder-lined gear |
| Bumblezone | Pollinated Field, hive caverns and gardens (*audit*) | Sanctum / Essence trials | Clear the Essence trials / reach top Bee Queen reputation and finish her quests | Melliferite → Comb Alloy: self-repair, swarm support | Swarm wrath → bee armour, reputation, Comb gear |
| Chrono Dawn | Faded Plains, temporal ocean, swamp, desert | Chronos Warden, Clockwork Colossus, Temporal Phantom | All three / stabilise the portal from Forgotten Library blueprints and reach the Desert Clock Tower | Horolite → Horologe Alloy: cooldown control, timing precision | One-way entry and slowed time → return kit, Horologe gear |

### Tier III: mastery

| Realm | Zones | Bosses | Eye: Conquest / Survey | Mineral → alloy | Hazard → counters |
| --- | --- | --- | --- | --- | --- |
| Otherside | Native sculk biomes (*audit*) | Native encounters (*audit*) | Defeat the realm's apex encounter / cross it undetected and map its ancient structures | Silencite → Hush Alloy: acoustics, detection, vibration control | Sound detection → Echo Damper, sneaking, Hush plating |
| Arcana | Dungeon wings and vaults (*audit*; dungeon zones count as zones) | Native Arcana bosses (*audit*) | Defeat them / solve the key-and-door puzzle set and complete Arcana research | Glyphite → Glyph Alloy: spell conduction and containment | Arcane traps → Arcanist gear, Glyph gear |
| Divine Twilight | Eden → Wildwood → Apalachia → Skythern → Mortum (five dimensions = five zones) | Native chain (*audit*) | Defeat the Mortum boss / forge each layer's native gear and chart all five | Auralite → Aural Alloy: radiance, holy-light damage | Escalating mob tiers, darkness in Mortum → native layer gear |
| Abyss (open slot) | Abyssal Planet | Cataclysm's Leviathan, Elder Guardians | Defeat the Leviathan / survey trench ruins under pressure | Bathyte → Bathic Alloy: pressure-resistant hydraulics | Pressure and oxygen → Pressure Seal, scuba gear, Bathic suit |

### Tier IV: convergence

| Realm | Zones | Bosses | Eye: Conquest / Survey | Mineral → alloy | Hazard → counters |
| --- | --- | --- | --- | --- | --- |
| Eternal Starlight | Starlight Forest, Permafrost Forest, Scarlet Forest, Crystallized Desert and 20+ more | Gatekeeper (in the Overworld), Starlight Golem, Lunar Monstrosity, Permafrost | Defeat the three in-realm bosses / complete the Starlight Story and a meteor survey | Astrelite → Astral Alloy: photonics, exotic energy containment | Crystal infection → Cleanse Injector, Astral gear |
| Voidscape | Native void regions (*audit*) | Native (*audit*) | Set after the audit | Vacuite → Vacuum Alloy: void protection, containment | Corruption and void falls → Void Tether, Vacuum gear |
| Vethea | Four nightmare layers | Native layer bosses (*audit*) | Defeat the deepest layer's boss / descend all four layers | Somnite → Somnial Alloy: illusion and stealth | Nightmare mobs → Vethea gear; inventory swap kept off |
| Astral | Setback and Astral dimensions, Crystal Pool, Astral Arboretum, electric swamps | Void Giant | Defeat the Void Giant / open the Astral Transmitter and chart both dimensions | Nexite → Nexus Alloy: dimensional anchoring | Electrified terrain → insulated gear, Grav Anchor |

### Beyond the Eyes

| Dimension | Role |
| --- | --- |
| Ad Astra Moon, Mars, Venus, Mercury, Glacio | Orbital logistics and solar power branch after Genesis. No Eyes, and no required content |

## Combat

Combat stays interesting to the end because new *verbs* arrive in every era, not because numbers grow. The verbs are: disciplines in Era I, elemental reactions in Era II, gadgets in Era III, aerial mastery and the hybrid discipline at Tier III, alloy cores after the Dragon, and Primordial modular gear after the Primordial Dragon. Every power has a stated counter.

### Disciplines (classes)

A player wears one Discipline Sigil in a dedicated slot. Sigils swap at a Discipline Altar with a 10-minute cooldown, so nobody is locked into a class. A second, hybrid sigil slot opens after the first Tier III Eye. Each sigil gains one upgrade per tier of Eyes earned, which ties combat growth to exploration.

| Discipline | Fantasy | Main tools | Signature passive | Upgrade path (Tiers I → IV) |
| --- | --- | --- | --- | --- |
| Vanguard | Heavy armour, front line | Shields, greatswords, maces | Posture damage taken −30%; Taunt pulls nearby mobs' aggro | Shield bash stagger → ally damage share → Bulwark stance → last-stand barrier |
| Duelist | Agile melee | Better Combat weapons, daggers, dual wield | Parry window widened to 8 ticks; a parry primes a guaranteed critical riposte | Dodge-roll refund → combo extender → bleed finisher → riposte chains |
| Ranger | Precision ranged | Bows, crossbows, tridents, IE revolver | Weak-point hits (head, glowing spots) deal +50% posture damage | Marked target → piercing volley → elemental ammunition → overwatch |
| Skyknight | Aerial striker | Elytra, mace, wind charges | Dive impacts stagger in a small radius; one mid-air dash per flight | Dash refresh on hit → glide brake → shockwave landing → air-hover window |
| Arcanist | Spellcaster | Iron's Spells, Ars Nouveau | Reactions you trigger deal +25% damage | Cheaper elemental spells → dual-school casting → reaction chains → spell echo |
| Artificer | Gadgeteer | Gadget Belt, PneumaticCraft drones, IE turrets | +40 Heat capacity; one extra gadget slot | Faster heat vent → deployable turret → drone escort → overclock |
| Summoner | Commander | Iron's summons, Ars familiars, tamed synthetic creatures | Summons inherit 20% of your armour and resistances | +1 summon → summon swap → command marks → bound Bio-Spawner companion |
| Stalker | Stealth | Daggers, Echo Damper, invisibility | Backstab from undetected = 2× damage; sculk and mob detection range halved | Silent sprint → smoke step → mark-and-vanish → shadow double |

### Weapon families

| Family | Sources | Pack hook |
| --- | --- | --- |
| Swords, greatswords, daggers, spears, glaives | Vanilla, Simply Swords, Better Combat movesets | Posture damage differs by family (greatswords high, daggers low) |
| Maces and hammers | Vanilla mace (Density, Breach, Wind Burst) | Skyknight and Vanguard synergy; a full smash can kill outright; Breach stops at VI; answered by archers, Gravity Snare, Kinetic Ward and the Nullifier's budget (one ruleset for PvE and PvP) |
| Bows, crossbows, tridents | Vanilla, Apotheosis gems | Elemental ammunition through reactions |
| Guns and turrets | Immersive Engineering | Artificer and Ranger tools; FE or ammunition supply chains |
| Staffs, spellbooks, wands | Iron's Spells, Ars Nouveau | Schools map to elements |
| Modular parts | Silent Gear | Materials from realms carry their element |
| Primordial weapons | Primordial Forge | Frame + three alloy cores (below) |

### Damage types and reactions

Seven elements sit beside physical damage, one per realm theme: Fire, Frost, Shock, Arcane, Void, Temporal and Sonic. Every mob and armour piece has resistances, shown on Jade tooltips. Statuses combine into reactions:

| Combination | Reaction | Effect |
| --- | --- | --- |
| Chill ×3 stacks | Frozen | Rooted for 2 s; the next blunt hit causes **Shatter** (bonus damage, ends the freeze) |
| Burning + Frost | Thermal Shock | Burst damage, removes both statuses |
| Soaked + Shock | Conduct | Shock chains to 3 nearby soaked targets |
| Arcane mark + any element | Resonate | That element's effect is doubled once |
| Void + low health (<25%) | Unravel | Healing on the target halved for 5 s |
| Temporal Drift | Slowed cooldowns | The target's ability cooldowns run 30% slower |
| Sonic hit on a staggered target | Shatterpoint | Posture break extended by 1 s |

### Posture, parry and combos

- **Posture:** bosses and elite mobs have a posture bar beside health. Breaking it opens a 3-second vulnerable window (the boss's main damage window), which replaces endless invulnerability phases.
- **Parry:** raising a shield or blocking weapon within 5 ticks (8 for the Duelist) before a hit negates it and deals posture damage.
- **Combo Resonance:** three hits of different damage types within 4 seconds grant a short damage buff. This rewards mixing weapons, spells and gadgets.

### Aerial combat and elytra combos

| Combo | How | Counter |
| --- | --- | --- |
| Mace dive | Wind charge up, glide, dive with a Density mace | Gravity Snare grounds a flyer for 3 s; Kinetic Ward halves the fall bonus of one smash |
| Riptide strike | Riptide trident in rain into a mace smash | Riptide is disabled in arenas without weather |
| Skyknight dash-chain | Hit, refresh the dash, re-engage in the air | Dash refresh has a 3 s lockout |
| Glide volley | Ranger fires during a glide | Steering penalty while drawing |
| Aether mount lancing | Moa or flying mount charge | Mounts take posture damage and can be dismounted |
| Aeronautics gunship (Create) | Turrets on a flying contraption | Claim protection; contraption hit points |

### Gadget Belt

Gadgets sit on the accessory (Curios) page. The **Gadget Belt** has four slots (five for the Artificer), and at most three of them may hold defence gadgets. The Lifeline sits in its own charm slot, outside the belt. Gadgets draw FE from a worn battery or a belt cell, recharged at Powah or Mekanism chargers or wirelessly through Flux Networks. Every activation adds **Heat** to a shared 100-point meter, which vents 5 points per second. At 100 the belt shuts down for 8 seconds. Heat limits how often gadgets fire; FE, recharge times and damage budgets limit how much they can do. Two gadgets of the same kind never stack: the strongest works, and the next takes over only while it is recharging or out of FE.

| Gadget | Kind | Effect | FE | Heat | Counterplay |
| --- | --- | --- | --- | --- | --- |
| Aegis Nullifier I / II / III | Defence | Cancels whole hits, before armour, up to 1,000 / 10,000 / 100,000 damage per minute | 1 MFE per point cancelled | 10 per hit cancelled | Bait it with light hits; EMP; axe hits drain its battery |
| Kinetic Dampener I / II / III | Defence | Cancels 20% / 40% / 60% of every hit, before armour | 50 kFE per heart cancelled | 2 per hit | EMP; axes; sustained damage |
| Kinetic Ward | Defence | Halves the fall bonus of one mace smash; the base hit still lands | 5 MFE | 15 | 30 s recharge |
| Purifier Coil | Defence | Cancels a harmful effect as it lands | 250 kFE per effect | 10 per effect | 2 s lockout per effect type |
| Thermal Veil | Defence | Cancels fire and freezing damage | 20 kFE/s | 1/s | Other elements still hurt |
| Cleanse Injector | Utility | Removes all harmful effects | 40k | 35 | Three charges, 30 s recharge |
| Stim Projector | Utility | Allies within 8 blocks gain Speed I and Haste I for 10 s | 30k | 25 | Disruptor ends it |
| Medi-Beam | Utility | Heals a targeted ally 1 heart/s (within the healing cap) | 5k/s | 4/s | Line of sight required |
| Disruptor | Utility | Strips one beneficial effect or shield from a target | 30k | 30 | Short range |
| EMP Charge | Utility (thrown) | Drains 25% of every gadget battery within 6 blocks | 100k | 40 | Slow throw; can be dodged |
| Grav Anchor | Utility | Immune to knockback while active | 2k/s | 3/s | Cannot jump or glide while active |
| Gravity Snare | Utility | Pulls a flying target to the ground | 35k | 40 | Slow projectile; can be dodged |
| Blink Module | Utility | Teleports 8 blocks along your view | 20k | 30 | Shares the 3 s mobility cooldown; blocked by Grav Anchor fields and arena walls |
| Grapple Coil | Utility | Pulls you to a block or pulls a light mob to you | 10k | 15 | Line can be cut by damage |
| Repulsor Pulse | Utility | Knocks back all mobs within 5 blocks | 25k | 35 | Bosses take posture damage instead |
| Thermal Regulator | Utility | Neutralises heat and cold hazard meters | 1k/s | 1/s | Hazards only, not elemental damage |
| Pressure Seal | Utility | Breathing and pressure protection underwater | 1k/s | 1/s | Hull breach under heavy hits |
| Echo Damper | Utility | Footsteps and actions make no vibrations | 2k/s | 2/s | Attacking breaks it for 3 s |
| Void Tether | Utility | Falling into the void, or dropping below 15% health, returns you to your last safe spot | 100k | 60 | 5-minute cooldown; it counts as a teleport, so the low-health trigger does nothing within 15 s of combat damage (void falls always work) |
| Survey Scanner | Utility | Reveals biome, structure and survey objectives | 5k | 5 | None needed |

**Renamed in December.** Aegis Emitter and Phase Buffer are replaced by the Aegis Nullifier. The gadget that halves the mace fall bonus is now the **Kinetic Ward**; the name **Kinetic Dampener** now means the partial nullifier. FE and Heat values are starting proposals to tune in playtests; the defence numbers match the structure doc (Artifact gadgets).

### Alloy cores and Primordial gear

After the first Dragon, each alloy can be made into a core. Primordial weapons and armour (Primordial Forge) have three core sockets, so a build is a choice of 3 out of 16 cores. Each item also has one Heart socket for a Primordial Heart, crafted from a realm's Aspects (see Boss ladder).

| Core | Effect |
| --- | --- |
| Cinder | Fire damage; immune to heat hazards |
| Zephyr | Double jump; glide efficiency |
| Verdant | Regeneration out of combat |
| Umbral | Darkvision; corrosion immunity |
| Dusk | +1 enchantment capacity on the item |
| Rime | Chill on hit; immune to cold hazards |
| Comb | Slow self-repair; bee swarm on low health |
| Horologe | Rewind: return to your position 3 s ago (60 s cooldown) |
| Hush | Silent movement; Sonic resistance |
| Glyph | Spells cost 15% less; Arcane damage |
| Aural | Light damage vs undead and void creatures |
| Bathic | Pressure immunity; swim speed |
| Astral | Charged laser shot from stored FE |
| Vacuum | Void damage; void-fall immunity |
| Somnial | Brief invisibility after a dodge |
| Nexus | Cannot be displaced by teleport or pull effects |

### PvP ruleset

PvP uses the same rules as PvE: the same protection caps, gadget limits and damage rules (structure doc: No infinites, PvP balance, Artifact gadgets). Nothing is scaled down for PvP.

- PvP is opt-in per player through PvP Flag, set so a hit only lands when both players have PvP on. Teammates never hurt each other. Claimed land is safe. Arenas switch PvP on for everyone inside.
- A full mace smash can kill outright. The answers are positioning, archers, Gravity Snare, the Kinetic Ward and the Nullifier's budget.
- Healing and life steal are capped at 20% of max health per second.
- Logging out within 15 s of PvP damage leaves the player's body in the world for 15 s, where it can be killed (pack code).
- Replicated and synthetic items carry a provenance tag, so tournaments can ban them.

## Mob modifications

Every vanilla 1.21.1 mob is listed below. Hostile mobs get one tactical change each, passive mobs mostly keep vanilla behaviour, and no mob gets a bare health increase. Modded mobs keep their native design and only receive the pack-wide tags.

### Pack-wide rules

1. **Regional tiers:** difficulty comes from where you are, never from your progress. The Overworld is the baseline; each realm sets its tier's stats.
2. **Elites:** about 3% of hostile spawns in a region roll one affix (Shielded, Frost Aura, Blinking, Berserk, Summoner). They have a coloured name *and* a text label, a posture bar, and extra loot.
3. **Telegraphs:** every special attack has a visual and sound tell of at least 10 ticks.
4. **Resistances:** every mob family gets element resistances and weaknesses, shown in Jade.
5. **Posture bars:** only elites, minibosses and bosses have them.
6. **Loot:** every drop must have at least one sink in the usage index.
7. **Synthetic flag:** mobs from the Bio-Spawner carry a flag that removes advancement, first-kill and raid credit. Rare Perfect generations carry no flag (see New game mechanics).

### Overworld hostiles

| Mob | Change | Purpose / counter |
| --- | --- | --- |
| Zombie | Groups of 4+ become a horde that targets colony walls during Rift Incursions | Walls, Repulsor Pulse, guards |
| Husk | Every third hit turns its Hunger effect into Weakness | Cleanse Injector, food |
| Drowned | Raises its trident for 15 ticks before throwing; deep-ocean packs drop extra copper | Readable ranged threat; early Create copper |
| Zombie Villager | When cured, it can be hired at a colony Tavern with a skill bonus | Links curing to colonies |
| Skeleton | In cold biomes its arrows apply Chill | Ties into Frozen reactions; shields |
| Stray | Its Slowness arrows count as Chill stacks | Frozen reaction setup |
| Bogged | Poison counts as a Toxin for cleanses; retreats into water at low health | Cleanse Injector |
| Creeper | Creeper Overhaul biome variants; explosions never break claimed blocks | Builder-safe bases |
| Spider | Elite variant fires a web shot (15 s cooldown) | Fire clears webs |
| Cave Spider | No change | Already a clear threat |
| Enderman | Enderman Overhaul variants; cannot take claimed blocks; Grav Anchor fields and Nexus cores block its teleports | Counterplay to teleport kiting |
| Endermite | No change | — |
| Silverfish | No change | — |
| Slime | No change; slimeballs feed adhesives and biomass | — |
| Witch | In Tier II+ regions throws a Hex potion that blocks cleansing for 5 s | Kill it first or fight from range |
| Phantom | Prefers gliding players as targets; membranes repair elytra and Zephyr gear | Aerial threat for Skyknights |
| Breeze | Wind charges and Breeze rods feed the Zephyr alloy chain | Aerial progression hook |
| Guardian | No change | — |
| Elder Guardian | Posture bar; Mining Fatigue only inside the monument; part of the Abyss realm | Fair boss-like fight |
| Warden | Sonic boom deals Sonic damage; the Echo Damper hides you from it | Stealth gameplay; Stalker discipline |
| Giant (unused in vanilla) | Stays disabled | — |

### Illagers and raids

| Mob | Change | Purpose / counter |
| --- | --- | --- |
| Pillager | Raids near a colony scale with colony level, and guards defend | Colony defence content |
| Vindicator | Axe swing gets a 12-tick wind-up | Parry window |
| Evoker | At most 3 Vexes alive per Evoker; fangs telegraph with ground particles | Fairer fights |
| Vex | Vulnerable to Aural (light) damage | Divine Twilight gear payoff |
| Ravager | Posture bar; a parried roar staggers it | Vanguard showcase |
| Illusioner | Enabled as a woodland mansion miniboss in Tier II+ regions | Uses an unused vanilla mob |

### Nether

| Mob | Change | Purpose / counter |
| --- | --- | --- |
| Blaze | Fireballs apply Burning stacks; rods feed the Cinder chain | Thermal Shock reaction setup |
| Ghast | Deflecting a fireball counts as a parry and builds Combo Resonance | Rewards the vanilla deflect |
| Magma Cube | No change | — |
| Piglin | No change; bartering untouched | — |
| Piglin Brute | Posture bar; elite-level loot | Bastion challenge |
| Zombified Piglin | No change | — |
| Hoglin | Charge has a 10-tick telegraph | Dodge-roll timing |
| Zoglin | No change | — |
| Strider | No change | Lava transport |
| Wither Skeleton | Withering counts as a Toxin for cleanses | Cleanse Injector |

### End

| Mob | Change | Purpose / counter |
| --- | --- | --- |
| Shulker | No change; shells keep their storage role | — |
| Endermite | No change | — |

### Water

| Mob | Change | Purpose / counter |
| --- | --- | --- |
| Squid, Glow Squid | No change; ink supplies dyes and book crafting | — |
| Dolphin | No change | Dolphin's Grace still speeds ocean surveys |
| Axolotl | No change | Ally against aquatic mobs |
| Turtle | No change | Scutes still make helmets |
| Cod, Salmon, Pufferfish, Tropical Fish | No change; Aquaculture adds the fishing depth | — |
| Frog, Tadpole | No change | Froglights stay a lighting source |

### Neutral

| Mob | Change | Purpose / counter |
| --- | --- | --- |
| Wolf | Tamed wolves count as Summoner summons | Discipline synergy |
| Bee | No change; Productive Bees adds depth | — |
| Iron Golem | Can be stationed as a colony guard | Colony defence |
| Llama, Trader Llama | Llama caravans can carry supplies on Survey expeditions | Expedition logistics |
| Panda, Polar Bear, Goat | No change | — |

### Passive and utility

| Mob | Change | Purpose / counter |
| --- | --- | --- |
| Cow, Mooshroom, Pig, Sheep, Chicken, Rabbit | No change; colony herders and Farmer's Delight use them | — |
| Horse, Donkey, Mule, Camel | No change; the camel's two seats suit expeditions | — |
| Skeleton Horse, Zombie Horse | No change | — |
| Cat, Ocelot, Parrot, Fox | No change | — |
| Allay | No change | — |
| Armadillo | No change; scutes make wolf armour | — |
| Bat | No change | — |
| Sniffer | No change | — |
| Snow Golem | No change | — |
| Villager | Can be hired into colonies at the Tavern; trades untouched | Colony growth |
| Wandering Trader | Sometimes sells a Survey map to an unexplored structure | Exploration hook |

### Bosses

| Mob | Change | Purpose / counter |
| --- | --- | --- |
| Wither | Posture bar; its arena is protected from synthetic copies; telegraphed skull volleys | Tier I Conquest Eye |
| Ender Dragon | Rebalanced for Tier IV gear: telegraphed breath, a crystal phase with a posture break, and End-grade extraction unlocked on authentic victory | Campaign milestone |

### Modded mobs

Realm and boss mods keep their own designs. The pack only adds element resistances, posture bars for elites and bosses, telegraph checks, loot-sink audits, and the synthetic flag.

## New blocks and variants

The pack adds about 170 new block IDs plus 594 compressed tiers, about 765 in total. The 170 are around 24 ores, 32 crystal blocks, 6 deposits, 32 alloy blocks and platings, 16 mineral storage blocks, 18 Terminite and Fused Alloy blocks, and about 40 machine and system blocks. Every one has a job. Shapes come from FramedBlocks and Copycats+, which can turn any block (including these) into slabs, stairs, walls and more without new registry entries. That gives builders every shape without padding the item count.

### Variant rules

| Block kind | Allowed | Not allowed |
| --- | --- | --- |
| Ores | One ore per real host rock where the mineral generates | Deepslate/stone copies in rocks where it never generates |
| Alloy storage | One full block per alloy, plus compressed tiers x1–x9 | Slabs, stairs, bricks, chiselled copies |
| Alloy plating | One full block per alloy, each with a function | Shape families (use FramedBlocks / Copycats+) |
| Machines and multiblock parts | One block per real part | Slabs, walls or colour variants |
| Glass | Full block where a chamber needs it; panes only where a window is functional | Glass slabs, stained copies |
| Existing mods' blocks | Untouched, original textures | Re-textures, recolours |

### Realm minerals

Each realm has three minerals, 48 in total. They differ in *role* and in *how you get them*, so they never feel like 48 copies of one ore:

- **Structural (ore vein):** mined from the realm's host rock. Used for tools and armour as a Silent Gear material (traits, no extra item IDs), for multiblock casings, and as the alloy base.
- **Functional (grown crystal):** grows on a budding block found only in that realm, like amethyst. Growth needs random ticks, so a crystal farm needs a player nearby or a Full or Ecology loader. Budding blocks cannot be moved, so farms become realm outposts. Each crystal powers one gadget family and the matching alloy core.
- **Catalytic (harvested):** collected from a natural source in the realm with a Field Extractor (vents, resin, dew, meteor dust). Catalysts are consumed slowly in advanced processing recipes and are part of the alloy recipe.

An alloy needs all three, and every mineral has uses outside the alloy. Growth stages are blockstates, not extra blocks.

| Realm | Structural (ore, host rocks) | Functional (crystal → gadget) | Catalytic (source) | Alloy |
| --- | --- | --- | --- | --- |
| Nether | Cinderite (blackstone, basalt) | Emberglass → Repulsor Pulse | Sulfurine (fumaroles in basalt deltas) | Cinder |
| Aether | Zephyrite (holystone) | Skyshard → Blink Module, Grapple Coil | Cirrus Salt (scraped from cold aerclouds) | Zephyr |
| Tropics | Verdalite (native stone, *audit*) | Lumen Coral (grows underwater) → Medi-Beam | Tidal Salt (tide pools) | Verdant |
| Undergarden | Umbracite (depthrock, dreadrock) | Gloomshard → Cleanse Injector | Spore Ash (mature native fungi) | Umbral |
| Twilight Forest | Duskite (native stone, *audit*) | Twilight Prism → Stim Projector | Canopy Resin (tapped from Twilight trees) | Dusk |
| Iceika | Rimeite (frozen stone, *audit*) | Frostprism → Thermal Regulator | Glacial Brine (ice-cave pools) | Rime |
| Bumblezone | Melliferite (honeycomb walls) | Royal Amber → Aegis Emitter | Nectar Distillate (Bumblezone flowers) | Comb |
| Chrono Dawn | Horolite (native stone, *audit*) | Stillglass → Phase Buffer | Sandglass Dust (temporal sand around clock towers) | Horologe |
| Otherside | Silencite (sculk stone, *audit*) | Murmur Crystal → Echo Damper | Vibration Silt (settles near triggered shriekers) | Hush |
| Arcana | Glyphite (dungeon stone, *audit*) | Runeglass → Disruptor | Mana Lees (arcane fountain residue) | Glyph |
| Divine Twilight | Auralite (layer stones, *audit*) | Halo Crystal → Survey Scanner | Dawn Dew (Eden plants at sunrise) | Aural |
| Abyss | Bathyte (deep seabed stone) | Trench Pearl → Pressure Seal | Vent Sulfide (hydrothermal vents) | Bathic |
| Eternal Starlight | Astrelite (native stone, *audit*) | Aurora Crystal → belt cells, Astral laser | Meteor Dust (meteor-shower impacts) | Astral |
| Voidscape | Vacuite (void stone, *audit*) | Null Prism → Void Tether | Hollow Ash (void fissures) | Vacuum |
| Vethea | Somnite (dream stone, *audit*) | Reverie Crystal → Kinetic Ward | Dreamsalt (dream pools) | Somnial |
| Astral | Nexite (native stone, *audit*) | Tether Crystal → Grav Anchor, Gravity Snare | Ether Silt (electric swamp mud) | Nexus |

**New blocks for minerals:** about 24 ore blocks; 16 budding blocks plus 16 crystal clusters (32); and 6 Deposit blocks (Fumarole, Tide Pool, Brine Pool, Hydrothermal Vent, Void Fissure, Dream Pool) where the realm has no native source.

### Alloy blocks and functional plating

Each alloy has a storage block (beacon base, compact storage) and one plating block whose function makes it worth building with.

| Alloy | Storage block | Plating function |
| --- | --- | --- |
| Cinder | ✓ | Heat-proof; counts as a heat source for heated recipes where the host mod's API allows it |
| Zephyr | ✓ | No fall damage when landing on it |
| Verdant | ✓ | Speeds growth of adjacent crops |
| Umbral | ✓ | Blast-resistant; mobs cannot spawn on it |
| Dusk | ✓ | Counts as an enchanting power source (Apotheosis stats) |
| Rime | ✓ | Coolant surface for pack reactors |
| Comb | ✓ | Slowly heals players resting on it out of combat (infirmary floors) |
| Horologe | ✓ | A clock block: emits a redstone pulse at a configurable period |
| Hush | ✓ | Blocks vibrations and sound through it |
| Glyph | ✓ | Reflects spell projectiles (arena walls) |
| Aural | ✓ | Light level 15; prevents undead spawning nearby |
| Bathic | ✓ | Pressure hull: sealed rooms stop oxygen and pressure drain |
| Astral | ✓ | Trickle FE under open sky |
| Vacuum | ✓ | Teleports (pearls, chorus, blinks) cannot land on or pass through it |
| Somnial | ✓ | One-way window: solid from one side, see-through from the other |
| Nexus | ✓ | Waystone-compatible landing pad |

### Terminite and Fused Alloys

**Terminite** is the End mineral. It forms ore in End stone on the outer islands and can only be mined with End-grade tools after the first Dragon. A Terminite ingot alloyed with a realm's alloy (in any qualifying alloy machine) makes that realm's **Fused Alloy**. Fused Alloy blocks, one from each tier, go into the Primordial fusion that makes the dragon-summoning crystals (see Boss ladder).

New blocks: Terminite ore, Terminite block, and 16 Fused Alloy blocks.

### Compressed blocks (x1–x9)

Each tier is crafted from 9 of the tier below, and crafts back into 9. The chain starts at the ordinary storage block (9 ingots).

| Tier | Crafted from | Equals (ingots or base items) |
| --- | --- | --- |
| Storage block | 9 ingots | 9 |
| x1 | 9 storage blocks | 81 |
| x2 | 9 × x1 | 729 |
| x3 | 9 × x2 | 6,561 |
| x4 | 9 × x3 | 59,049 |
| x5 | 9 × x4 | 531,441 |
| x6 | 9 × x5 | 4,782,969 |
| x7 | 9 × x6 | 43,046,721 |
| x8 | 9 × x7 | 387,420,489 |
| x9 | 9 × x8 | 3,486,784,401 |

**Bases (66):** the 16 alloys, the 16 Fused Alloys, Terminite, the 16 structural mineral blocks, and 17 vanilla blocks: iron, gold, copper, diamond, emerald, netherite, coal, redstone, lapis, cobblestone, cobbled deepslate, dirt, sand, gravel, netherrack, end stone and obsidian. That makes 594 compressed blocks.

**Implementation:** AllTheCompressed already adds x1–x9 tiers for vanilla blocks; the pack registers its own bases the same way. Each tier uses the base texture with a tier overlay (deepening tint and a numeral), so 594 blocks do not need 594 new textures.

**Uses, so no tier is padding:**

- **x1–x3:** dense storage and bulk recipe inputs, such as Stellar Tokamak casings from x1 Terminite.
- **x4–x6:** Genesis-era mega-structure parts and colony monuments.
- **x7–x9:** Codex milestones of a mature civilisation and trophy displays.

**Rules:**

- Compression and decompression are lossless both ways, so they never create or destroy value.
- The Replicator prices a compressed block at exactly its ingot equivalent: no discount, no premium.
- All value arithmetic uses 64-bit or larger integers. An x9 block equals 3,486,784,401 ingots, which is more than the 32-bit limit of 2,147,483,647.

### Machine and system blocks

| System | Blocks |
| --- | --- |
| Campaign | Eye Reliquary (shows Eyes, re-attunes lost ones from the ledger), Discipline Altar. The End portal frame is the vanilla block with tier sockets: no new block |
| Convergence ritual | Convergence Altar, Alloy Pedestal |
| Primordial Forge (multiblock) | Forge Core, Primordial Casing, Forge Vent |
| Genesis power | Genesis Assembler, High-Range Bus Cable, Bus Junction, Bus–FE Bridge |
| Stellar Tokamak (multiblock) | First Wall, Breeding Blanket, Vacuum Vessel, Field Coil, Central Solenoid, Cryostat Shell, Reactor Port |
| Matter Replicator (multiblock) | Replicator Controller, Template Bay (holds the real template item), Materialization Casing, Chamber Glass, Energy Port, Output Port |
| Bio-Spawner (multiblock) | Synthesis Controller, Model Socket, Chamber Frame, Containment Glass, Containment Emitter, Nutrient Port, Neural Imprinter. No item output, by design |
| Chunk loading | Lazy Anchor (Redstone & Machines), Simulation Anchor (Full), Ecology Anchor (Player-like) |
| Gadgets | Gadget Workbench (assembly and tuning) |
| Arenas and PvP | Arena Core, Arena Boundary, Spawn Pad |
| Rift Incursions | Rift Ward (protects a colony area) |
| Logic | Ledger Reader (read-only computer peripheral) |

### New items (non-block), for completeness

- 48 mineral items (16 raw ores, 16 crystal shards, 16 catalysts), 16 mineral ingots, raw Terminite and Terminite ingots, 16 alloy ingots, 16 Fused Alloy ingots, 16 alloy cores, 16 Eyes, and a Field Extractor.
- Primordial Crystal (one item; the combination is stored on it), Concordium ingots and nuggets, Colony Seal, Evolved Ghast Tear, Primordial Dragon Core, 16 Aspects, 16 Hearts, Primordial Scales, Primordial Data Model, Genesis Core.
- 8 Discipline Sigils, 17 gadgets, a belt cell.
- 10 ordinary and 3 boss-grade scrap classes, plus mutation samples.
- Primordial weapon and armour frames.
- Expedition Kit (colony-made) and Return Kit (Chrono Dawn).

That is roughly 265 new non-block items, each with a use.

## New game mechanics

The pack adds 76 mechanics in 12 areas. Each one is either built on an existing mod system or is one of the custom modules; none is a recipe-count filler.

### Progression and campaign

- **Realm Ledger:** a per-player record of authentic milestones. Gates read the ledger, never the inventory.
- **Dual-track Eyes:** each realm's Eye comes from Conquest (bosses) or Survey (expedition, research, repair).
- **Tier gate:** three distinct Eyes of tier N open tier N+1 portals.
- **12-Eye End portal:** each side of the stronghold frame holds one tier's three Eyes.
- **Dragon access:** each mastered realm adds its alloy to the ritual pool; 12 masteries allow 81 dragons, all 16 allow 256.
- **Capability milestones:** for example "high-temperature metallurgy demonstrated", met by any qualifying machine from any mod.
- **Proven Process:** one manual demonstration unlocks automation for that process; no repeat proofs.
- **Return Chapters:** post-Dragon objectives in each realm that need End-grade tools: mining veins, starting crystal outposts and harvesting catalysts.
- **Re-attunement:** a lost Eye is restored at the Eye Reliquary from the ledger, without replaying the realm.
- **Codex:** an in-game journal of discoveries, hazards and Eye progress, with text labels for every rarity colour.

### Combat

- **Disciplines:** 8 swappable class sigils, plus a hybrid slot after the first Tier III Eye.
- **Posture and stagger:** posture breaks open boss damage windows.
- **Parry window:** a well-timed block negates the hit and deals posture damage.
- **Seven elements plus physical,** with per-mob resistances.
- **Elemental reactions:** Frozen/Shatter, Thermal Shock, Conduct, Resonate, Unravel, Drift, Shatterpoint.
- **Combo Resonance:** three damage types in 4 seconds grant a damage buff.
- **Aerial kit:** dive stagger, dash chains, Gravity Snare and Kinetic Ward counters.
- **Gadget Belt and Heat:** a shared overheat meter limits stacked defences.
- **Energy shields, cleanses, stims, heals and disruptors,** each with a counter.
- **Alloy cores:** 16 cores, 3 sockets per Primordial item.
- **Elite affixes:** rare affixed mobs in every region.
- **Telegraph standard:** every special attack is readable.

### Exploration

- **Hazard meters:** Heat, Cold, Pressure, Darkness, Corruption, Sound, Temporal drift, Void. Each has at least two countermeasures.
- **Survey Scanner:** reveals survey objectives, biomes and structures.
- **Expedition Kits:** colony-made supply packs that cut travel chores.
- **Discovery-unlocked Waystones:** waystones link up only after the realm has been entered on foot, and every jump pays XP, FE and a cooldown (structure doc, Travel network).
- **Realm relics:** archaeology finds in each realm feed research.
- **Chrono Dawn one-way entry,** preserved, with a portal-stabilisation objective.
- **Llama and camel caravans** for carrying supplies.
- **Wandering Trader survey maps.**

### Building

- **Shapes from any block** through FramedBlocks and Copycats+; compressed tiers x1–x9 store bulk materials and feed mega-builds.
- **Functional alloy plating:** 16 blocks with building-relevant behaviour (clock, one-way window, pressure hull, anti-teleport, and more).
- **Blueprint workflow:** Structurize scans become colony builds or Create schematicannon jobs.
- **Colony styles:** MineColonies style packs set the look of a whole town.
- **Builder-safe world:** creeper and Enderman damage never touches claimed builds.

### Logic and computing

- **Peripherals everywhere:** every pack machine exposes a CC: Tweaked peripheral and Integrated Dynamics readers.
- **Ledger Reader:** read-only campaign data for dashboards and automation.
- **Comparator standard:** every pack machine outputs progress, fill level and status in consistent comparator signals.
- **Horologe clock plating:** a configurable redstone clock as a single block.

### Mechanical and industrial

- **One conversion rule:** Create stress, FE, steam, mana and source convert through lossy bridges, never loss-free.
- **Process alternatives:** each milestone can be met by Create, IE, Mekanism, Modern Industrialization or GregTech routes, all in FE.
- **Salvage:** obsolete gear breaks down into part of its alloy and materials.
- **Bio scrap processing** in existing machines (crushers, centrifuges, digesters).
- **Waste loops:** reactor waste and scrap byproducts each have a use.

### Power

- **FE as the shared currency,** with native energies kept.
- **High-Range Power Bus:** carries Genesis-scale power with bounded transfers and exact integer accounting.
- **Stellar** Tokamak: a 40–120-block fusion ring from Genesis onward that needs fuel logistics, liquid-helium cooling and magnet power. It disrupts with a 5-second warning rather than melting down.
- **Fusion parks** built on Mekanism fusion.

### Matter and life

- **Energy-only Replicator:** a real template item stays in its slot; each copy costs FE alone.
- **Value-graph pricing:** each copy costs more than the item gives back by any route, checked automatically for exploit loops.
- **State adapters:** enchantments, damage, fluids, FE and nested inventories are supported; unknown states are refused with a reason.
- **Bio-Spawner two-stage roll:** hardware decides whether something appears, the Data Model decides how faithful it is.
- **Mutation samples and trait research** come from imperfect creatures.
- **Synthetic flag:** synthesised creatures give no milestone or first-kill credit. Perfect generations drop the flag for loot and training only (below).
- **Bound companions:** a Summoner can bond one synthesised creature.

**Perfect generations.** When the Bio-Spawner produces a faithful creature, it makes one more persisted roll. A rare success makes a *Perfect* creature: identical to a natural one and **without the synthetic flag**. Its drops are ordinary, untagged loot, and its death is real training data for the model. The chance depends on the Data Model's tier:

| Model tier | P(perfect, given faithful) | Example: ordinary mob, MK III (all attempts) |
| --- | --- | --- |
| Basic | 1 in 400 | 0.995 × 0.35 × 1/400 ≈ 0.9 per 1,000 attempts |
| Advanced | 1 in 250 | 0.995 × 0.65 × 1/250 ≈ 2.6 per 1,000 |
| Superior | 1 in 150 | 0.995 × 0.88 × 1/150 ≈ 5.8 per 1,000 |
| Self Aware | 1 in 100 | 0.995 × 0.985 × 1/100 ≈ 9.8 per 1,000 |

The roll order is: hardware (does anything appear?) → fidelity (how faithful?) → perfect (faithful only). Each roll is made once and saved, so reloading cannot reroll it. A Perfect creature has a faint shimmer and a "Perfect generation" label in Jade, so players know what they made.

**Improving the model with a Neural Imprinter.** The Neural Imprinter is a block placed against the synthesis chamber, holding the matching Data Model and drawing FE. When a Perfect creature dies inside the chamber, the Imprinter writes a *Perfect Sample* to the model:

- **HNN data:** each sample counts as 10 kills' worth of training data (proposal), so models climb toward Self Aware faster.
- **Calibration (levels 0–5):** each level cuts the model's partial, scrap-only and anomalous chances by 10% (relative) and moves that share to faithful. Example: an Advanced model at level 5 goes from 65% to 82.5% faithful. This bonus applies only in the Bio-Spawner, not to HNN's virtual simulations.

**Why this cannot snowball or break progression:**

- The perfect chance depends only on the model's tier, never on calibration, and both are capped (Self Aware; level 5). The loop speeds up but always levels off.
- A Data Model can only exist for a creature the player has already met for real (and, for bosses, beaten). A Perfect creature therefore never unlocks anything new: no ledger milestone, no first-clear and no Eye.
- Arena and world flags of original encounters stay protected by *where* the creature spawns, not by the tag. A Perfect Primordial, once supported, still gives no Core or bestiary entry.

### Simulation and performance

- **Three loader modes:** Redstone & Machines (level 32), Full simulation, Player-like ecology.
- **Ecology caps:** each chunk belongs to exactly one anchor, so caps never double-count.
- **Owner budgets:** loaders show their cost, region and effective mode.
- **Fast-forward:** the pack's own machines catch up exactly between events.
- **Background job queue:** budgeted per owner, fair, and it never delays required ticks.

### Civilization and economy

- **Colony services:** research speed, expedition kits, guards for anchors, colony-only crafts.
- **Colony demand:** citizens consume pack-made goods, giving factories customers.
- **Tavern hiring** of cured zombie villagers and villagers.
- **Colony-scaled raids** defended by guards and Iron Golems.
- **Markets:** Trade Post and Lightman's Currency shops.
- **Rift Incursions (opt-in):** periodic tiered rifts near colonies; Rift Wards protect chosen areas.

### Multiplayer and PvP

- **Team ledger:** a milestone is shared only with players who took part.
- **Provenance tags** on replicated and synthetic items.
- **PvP ruleset:** one ruleset for PvE and PvP, with the same protection caps, gadget limits and damage rules; PvP is opt-in per player (PvP Flag).
- **Arenas:** opt-in duels and tournaments with item-loss off by default.
- **Claims:** FTB Chunks protects bases; claimed land is safe from griefing and explosions.

### Endgame

- **Primordial ritual:** four identical Primordial Crystals (fused in Draconic Evolution from four tier alloys, four Concordium nuggets and an Evolved Ghast Tear) on the four sides of the exit portal; 256 combinations.
- **Primordial Dragon:** a five-phase fight with a persistent session, retries and an idempotent reward; each of the 256 combinations mixes four modules into its own fight and drops its own four Aspects.
- **Genesis Core:** a one-time research unlock for replication, life synthesis, the power bus and the reactor.
- **Apex re-fights:** optional harder realm-boss versions in protected arenas; Primordial predictions through Hostile Neural Networks once all 16 Aspects are collected.
- **Orbital branch:** Ad Astra planets for solar and logistics projects.

## Boss ladder

There are about 45–55 principal encounters from the first raid to the Primordial Dragon, plus optional structure bosses that remain challenges after the campaign. Required fights are the native bosses on the Conquest track of the realms a player chooses. Everything marked optional is a side challenge with good loot. Cataclysm and BOMD boss names should be checked against the pinned builds.

| Stage | Required (Conquest track) | Optional |
| --- | --- | --- |
| Early Overworld | None | Raids with Ravagers, the Illusioner mansion miniboss, Elder Guardian, BOMD and Cataclysm Overworld bosses |
| Tier I | Wither; Slider, Valkyrie Queen, Sun Spirit; Forgotten Guardian | Cataclysm's Netherite Monstrosity and Ignis (Nether) |
| Tier II | Twilight Forest's eight (Naga → Snow Queen); Chronos Warden, Clockwork Colossus, Temporal Phantom; Iceika's boss; Bumblezone Essence trials | Warden; Castle Keeper (Twilight addon); further BOMD bosses |
| Tier III | Otherside apex; Arcana bosses; Divine Twilight chain; Leviathan with Elder Guardians | Further Cataclysm structure bosses |
| Tier IV | Starlight Golem, Lunar Monstrosity, Permafrost (after the Gatekeeper); Voidscape bosses; Vethea layer bosses; Void Giant | Bosses'Rise souls-like encounters |
| End | Reworked Ender Dragon | Cataclysm's End bosses |
| Convergence | Primordial Dragon | — |
| After the campaign | — | Apex re-fights, Rift Incursion captains, tournament arenas |

### Primordial ritual

The Primordial Dragon is summoned with **four identical Primordial Crystals**, placed where vanilla puts End Crystals to respawn the Dragon: one on each side of the exit portal. Each crystal holds one alloy from every tier, so the crystal itself defines the dragon. With 4 realms per tier there are 4 × 4 × 4 × 4 = **256 different crystals, and 256 different dragons**. The ritual starts only when all four crystals match, and these crystals never trigger the vanilla respawn.

**Crafting a Primordial Crystal takes three steps:**

1. **Evolved Ghast Tear** (Mystical Agriculture Infusion Altar): a Ghast Tear on the altar, and two catalysts from each tier on the eight pedestals (any of that tier's four catalysts, by tag). The tear becomes the crystal's catalyst.
2. **Concordium nuggets:** Concordium is the material that proves you have come far. One ingot (9 nuggets) is fused from three things: an Awakened Draconium ingot (it needs the Dragon Heart from the first Ender Dragon); an apex energy material (a Mekanism antimatter pellet by default, with other mods' equivalents through a tag); and a Colony Seal that only a level-5 colony crafter can make. It stands for the pack's three pillars: the Dragon, top-tier industry and a grown colony.
3. **Primordial fusion** (Draconic Evolution Fusion Crafting): the Evolved Ghast Tear goes in the Fusion Crafting Core. Eight injectors hold one Fused Alloy block from each tier (I, II, III and IV) and four Concordium nuggets. The fusion draws its energy through the injectors (proposal: 1 billion FE per crystal, to tune), so it needs a Draconic Energy Core or a Mekanism Induction Matrix behind it.

**Cost per dragon:** 16 Fused Alloy blocks (4 from each chosen realm), 16 Concordium nuggets, 4 Evolved Ghast Tears (32 catalysts), about 4 GFE for the crystals, and 1 TFE drawn from a Draconic energy core by the summoning itself. Repeat fights are expensive on purpose; the Hostile Neural Networks prediction is the cheaper repeat route.

**One item, 256 combinations:** the crystal is a single item ID that stores its combination and shows it in its name, for example *Primordial Crystal: Infernal · Glacial · Abyssal · Stellar*. A build script generates the 256 fusion recipes.

You can only craft crystals for realms you mastered. A player with the minimum 12 masteries (3 per tier) can summon 3 × 3 × 3 × 3 = 81 dragons; mastering all 16 opens all 256. Completion therefore means more dragons, not an easier one; this replaces attunements.

### How 256 dragons stay unique

The crystal's alloy from each tier fills one *module* of the fight:

- **Tier I → body and arena:** how it moves and what the arena does.
- **Tier II → breath:** its ranged and breath attacks.
- **Tier III → bulwark:** its shield and minions.
- **Tier IV → cataclysm:** its ultimate and enrage.

Its attacks use the pack's elemental reactions, so modules combine into mechanics that no single module has. Some examples:

- Celestial lightning over an Abyssal flood: Conduct chains through the water.
- Infernal lava under Glacial breath: Thermal Shock steam blocks sight.
- Chrono time zones with Nexus teleports: players get teleported into slowed time.
- Silent sound-hunting in a Gloom darkness arena: a pure stealth fight.

The name comes from its crystals, for example *Stellar Primordial, Infernal-born, Glacial-breathed, Abyssal-guarded*.

| Tier | Aspect (realm) | Module in the fight | Element | Heart effect |
| --- | --- | --- | --- | --- |
| I | Infernal (Nether) | Arena cracks into lava channels; fire trails | Fire | Hits ignite; burning targets take +25% damage from you |
| I | Celestial (Aether) | Fight over cloud platforms high in the sky; dives through clouds | Shock | Your dash leaves a lightning trail |
| I | Verdant (Tropics) | Jungle canopy arena; heals in sunlight unless shaded | Nature | 30% of healing you receive also heals nearby allies |
| I | Gloom (Undergarden) | Darkness; visible only by its glow; corruption pools | Corruption | See in darkness; hits apply Unravel |
| II | Ancient (Twilight Forest) | Breath summons shadow copies of Twilight bosses' attacks | Arcane | +1 enchantment level cap on the item |
| II | Glacial (Iceika) | Frost breath stacks Chill; ice pillars | Frost | Frozen lasts 1 s longer; Shatter hits an area |
| II | Hive (Bumblezone) | Honey spit slows; swarm clouds | Biological | Blocking summons three bee guardians |
| II | Chrono (Chrono Dawn) | Breath leaves time-slowed zones; it replays its last breath | Temporal | Once per 10 minutes, lethal damage triggers a free Rewind |
| III | Silent (Otherside) | Goes blind and hunts by sound; sculk minions alert it | Sonic | A parry releases a sonic burst |
| III | Arcane (Arcana) | Rune shield that only one damage type breaks; rune circles | Arcane | 15% chance a spell skips its cooldown |
| III | Radiant (Divine Twilight) | Light beams; guardians heal it from the shadows | Light | +30% damage to undead and void creatures; you emit light |
| III | Abyssal (Abyss) | Arena floods in waves; deep-sea minions | Water | Full underwater mobility; hits apply Soaked |
| IV | Stellar (Eternal Starlight) | Ultimate: laser grid and meteor fall | Photonic | Astral laser charges twice as fast |
| IV | Void (Voidscape) | Ultimate: arena shatters into islands with a void pull | Void | Every fifth hit applies Unravel |
| IV | Nightmare (Vethea) | Ultimate: illusory copies; only the real one casts a shadow | Illusion | A dodge leaves a decoy that draws aggro |
| IV | Nexus (Astral) | Ultimate: teleports and swaps players | Displacement | Immune to displacement; once per 2 minutes, recall allies to you |

### Phases

1. **Awakening:** the Tier I module alone, so players learn the arena first.
2. **Breath:** the Tier II module joins.
3. **Bulwark:** the Tier III shield and minions. A posture break drops the shield.
4. **Cataclysm:** the Tier IV ultimate, with a clear warning and safe spots.
5. **Convergence:** all four modules at reduced strength, reacting with each other. The final damage window comes from timed parries on its claw swipes.

Every attack is telegraphed and has a posture window. Group scaling adds health per player and splits minions and shields across targets, so solo play stays viable. Deaths keep the session and the crystals; a reset restores the arena. The build cost is 16 modules, not 256 bosses. Still, all 256 combinations must pass an automated spawn-and-fight smoke test, because reactions between modules can stack into unfair overlaps.

### Drops

There is one **Aspect** per realm, so 16 drops in total. A dragon drops the four Aspects of its crystals, so different combinations drop different things.

- **Every victory:** 1–3 of each of its four Aspects, plus Primordial Scales.
- **First victory of any dragon:** the Primordial Dragon Core (once per player; unlocks the Forge and Genesis) and the milestone.
- **First victory of each combination:** an entry in the Codex bestiary (256 entries), with milestones at 16, 81 and 256 dragons.
- **Hearts:** nine Aspects of one realm craft that realm's Heart (effects in the table above). Scales level a Heart from I to III. Every Primordial weapon and armour piece has one Heart socket.
- **Integrity:** the Replicator refuses Aspects, Hearts and the Core. Simulated and synthetic dragons never give the Core or bestiary entries.

### Predicting dragons with Hostile Neural Networks

HNN binds one data model to one entity type, so all 256 dragons share a single **Primordial Data Model**. A small pack integration stores the chosen combination on the model item.

- **Coverage from Aspects:** inserting an Aspect into the model adds that realm. The model can simulate any dragon whose four Aspects it covers. With all 16, it predicts any of the 256.
- **Accuracy from training:** the model's tier (Basic up to Self Aware) rises through normal HNN training, as for any mob.
- **Simulation:** set the combination on the model in the Simulation Chamber. The Loot Fabricator then produces that dragon's Aspects and Scales, at a very high FE cost per run.
- **Limits:** simulations never give the Core or bestiary entries. A physical Bio-Spawner dragon stays unsupported until a multipart adapter exists.

## Open items and verification

The design is complete on paper. Five things must be checked in game before it is locked, and none of them changes the structure.

- [ ] **Version check:** confirm a 1.21.1 NeoForge file for every K and ? mod, and co-install them on one pinned NeoForge build.
- [ ] **Realm audit:** fill every *audit* cell (zones, native boss names) for Otherside, Arcana, Divine Twilight, Iceika, Voidscape and Vethea, and decide the Abyss slot.
- [ ] **Name check:** the 16 mineral names and the alloy and gadget names must not collide with existing items in the final manifest.
- [ ] **Loader test:** confirm level-32 behaviour, and whether NeoForge's `ticking` flag drives natural spawning with no player nearby.
- [ ] **Balance pass:** FE, Heat and budget values for gadgets, core effects, the defence caps and Primordial phase numbers, tuned from playtest data.
- [ ] **Primordial recipe check:** confirm that Draconic Evolution's fusion recipe format accepts a result with stored data, and that MineColonies datapack crafter recipes can make the Colony Seal level-5-only.

* Whether to ship all 16 modules (256 dragons) at 1.0, or start with fewer modules per tier.
* Settled: GregTech Modern stays, running on FE at 1 EU = 1 FE. Its 1.21.1 build is a beta last updated in July 2025, so it is tested first and dropped if it fails.
* Settled: Rift Incursions are opt-in per colony and run on The Hordes.
* Settled: Ad Astra ships in 1.0 as a branch with no Eyes.

### Sources

Release status (✓) was taken from release pages and 1.21.1 NeoForge modpack listings checked in December 2026. The design review doc carries the full source list. Additional pages used here:

- [Chunk load levels (Minecraft Wiki mirror)](https://wiki.ronlab.site/content/minecraftwiki_en_all_maxi_2025-11/Chunk) · [Load levels overview](https://gist.github.com/Drovolon/24bfaae00d57e7a8ca64b792e14fa7c6)
- [Under the Twilight Trees (1.21.1 pack listing)](https://www.curseforge.com/minecraft/modpacks/under-the-twilight-trees) · [CNLG Colonies (1.21.1 pack listing)](https://www.curseforge.com/minecraft/modpacks/cnlg-colonies/files/7198173) · [Create: Colony Craft (1.21.1 pack listing)](https://www.curseforge.com/minecraft/modpacks/create-colony-craft/files/8041209) · [RareLabs Colonies (1.21.1 pack listing)](https://www.curseforge.com/minecraft/modpacks/rarelabs-colonies/files/6933206)
- [Bosses of Mass Destruction 1.21.1](https://www.curseforge.com/minecraft/mc-mods/bosses-of-mass-destruction-forge/files/8448640) · [Bosses'Rise 1.21.1](https://www.curseforge.com/minecraft/mc-mods/bossesrise/files/6823054) · [Luminous: Nether 1.21.1](https://www.curseforge.com/minecraft/mc-mods/luminous-nether/files/8415739)
- [Eternal Starlight](https://moddex.gg/mod/eternal-starlight) · [Astral Dimension](https://www.curseforge.com/minecraft/mc-mods/astral-dimension/files/8499805) · [Chrono Dawn](https://modrinth.com/mod/chrono-dawn) · [DivineRPG overview](https://www.9minecraft.net/divine-rpg-mod/wiki/)
