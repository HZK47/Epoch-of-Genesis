# Civilization, Dimensions & Genesis — master specification

> **Historical design snapshot — current project: Epochs of Genesis.** Read [owner decisions](../decisions/OWNER_DECISIONS.md) and the [development constitution](../DEVELOPMENT_CONSTITUTION.md) first. OD-001–009 override conflicting fixed-count, client-testing, performance-cut, publication, localization and approval provisions; OD-009 supersedes the second-language portion of OD-008 and requires English only in current scope. Current execution and acceptance criteria are in the updated `csv/plan.csv`, `csv/requirements.csv` and `csv/tests.csv`. Original design text below is retained for provenance.

Dec 13, 2026 · @Henry

This is the single source of truth for building the pack. It states every decision and rule in one place, with the owner's own words where they exist, and points to the detailed design for everything else. It was written for the people and AI tools that will build the pack, who will not have the conversation it came from.

## 1. How to use this handoff

**The documents.**

| Document | What it holds | Link |
| --- | --- | --- |
| Master specification (this doc) | Every decision and rule, the order of authority, open questions | — |
| Requirements and build plan (Sheet) | 111 testable requirements, 63 decisions, 464 design items and 984 table rows extracted from the docs, custom content, config changes, plan, tests, risks | [CDG requirements and build plan](https://claude.ai/artifact/6AXcyPiTzJ9Rz3w7Hk5JvZ) |
| Implementation plan | Architecture, repository layout, phases, working rules for builders | Linked from the requirements Sheet's README |
| Structure doc | The detailed design: eras, systems, realms, colonies, megaprojects, numbers | [Structure doc](https://claude.ai/artifact/3dqESChPH8KvYwWqAPgwFv) |
| Pack design doc | The design baseline: area matrix, realms, combat, gadgets, cores, PvP | [Pack design doc](https://claude.ai/artifact/126jmCmEKQzZLqijswG2e4) |
| Mod manifest (Sheet) | Every mod with its role, decision, side, build; Excluded and Reserve lists; gaps | [Mod manifest](https://claude.ai/artifact/FrADwvwtgKECNU2RjmQ1Xr) |
| Mod atlas (Sheet) | Every mod's features, dependencies and connections | [Mod atlas](https://claude.ai/artifact/NSzMaXbYMgbdxmXeV8JQYx) |
| Design review | History only: the first review and what became of it | [Design review](https://claude.ai/artifact/31gcz9GAEmdPDPkzqe9WCV) |

**Order of authority.** This specification, then the requirements Sheet, then the structure doc, then the pack design doc, then the mod manifest, then the mod atlas. The design review is history only. When two sources disagree, the higher one wins, and the conflict is reported so the lower one can be fixed.

**Words.** MUST is required. SHOULD is expected unless a reason is written down. MAY is optional. A number marked *proposal* is a starting value to tune in playtests. A decision marked **Final** came from the owner and changes only with the owner's approval. A rule marked **Claude — confirm** is Claude's reconciliation of two documents or a proposal to fill a gap; build it as written, but it stays in the open questions until the owner confirms it.

**IDs.** D-### are the owner's decisions and C-### Claude's reconciliations (Decisions tab). Requirements use area prefixes such as TRV-002 or CAP-004. Q-### are open questions, DI-#### design items, TB-### spec tables, T-### tests and R-### risks.

**Rules for anyone building the pack.**

- Never invent a rule, number or mod. If something is missing or unclear, use the proposed default in the open questions and record that you did.
- Never install a mod from the Excluded list. Never add a mod without running the dependency audit (PKG-005).
- Never change a Final value without the owner. Tune *proposal* values only in playtests, and record the result.
- When the built pack behaves differently from a document, fix the document in the same change.
- Every mod fact in these documents came from online research, not in-game checks (D-008). Treat config names and behaviour as claims to verify on first launch.

## 2. The pack in one page

- **Platform.** Minecraft Java 1.21.1, NeoForge 21.1.x, Java 21. **1,378 mods**, all on by default: 192 Core, 981 Include, 71 Include (test, kept only if they pass the benchmark), 134 libraries. Nearly all of ATM10's mods are included.
- **Three pillars.** *Civilization*: MineColonies in every dimension, trade, megaprojects built by colonies. *Dimensions*: the Overworld hub, the End and 16 Eye-bearing realms in four tiers, plus Ad Astra planets. *Genesis*: fusion power, matter replication and synthetic life.
- **Progression.** Eight eras: I Settlement, II Industrialization, III Dimensional science, IV End conquest, V Convergence, VI Genesis, VII Matter and life, VIII Mature civilization. Three career lanes run through every era: Steward (colony, building, food, trade), Engineer (industry, power, logistics) and Adventurer (realms, combat, magic). Each era has an entry gate and an exit, and every gate has at least two ways through.
- **Realms.** Tier I: Nether, Aether, Tropics, Undergarden. Tier II: Twilight Forest, Iceika, Bumblezone, Chrono Dawn. Tier III: Otherside, Arcana, Divine Twilight, Abyss (Abyssal Planet). Tier IV: Eternal Starlight, Voidscape, Vethea, Astral. Each realm gives an Eye by conquest or survey; 12 Eyes (3 per tier) light the End portal. Each realm has three minerals (48 in total) and a structural alloy (16).
- **One of each where it matters.** One energy unit (FE), one combat system (Better Combat), one currency (Lightman's Currency), one recipe viewer (EMI), one owner for time and sleep (Better Days). Everyday jobs get 2–5 mods with distinct focuses.
- **No optional tier.** Every mod that fits is on; client presets switch cosmetic mods off on weak PCs.
- **No infinites.** Every value that could grow without end has a ceiling, and the same rules apply in PvE and PvP.
- **Every player belongs.** Players who avoid tech, magic, bosses or PvP all have a route through the pack.

## 3. The owner's key decisions

The full list, with dates and the owner's words, is in the Decisions tab. These shape everything else:

| ID | The owner's words (short) | What it means for the build |
| --- | --- | --- |
| D-014, D-016 | "I really would much rather have only one unit for everything" | FE only; EU, OP and µI are FE at 1:1 and relabelled |
| D-015 | "Add all mods and remove the mods that don't fit together" | No optional tier; clashing mods removed with reasons |
| D-018, D-019 | "2 to 5 storage mods focused on different things"; "only apply for important things" | 2–5 mods per everyday job; one owner for niche systems |
| D-009 | "A must is MineColonies if possible expanded to all dimensions" | Colonies in every realm (the Federation) |
| D-010 | Megaprojects via MineColonies; accurate chemistry without being boring | Tokamak, colliders, chemistry catalogue, built by colonies |
| D-021, D-022 | Load targets 60 / 40 / 20 s; safe until the first movement; "a 1 minute timer" | Load-time budget; Arrival Shield up to 60 s |
| D-024 | Waystones should "require energy and a more sophisticated system" | Travel network with XP, FE, cooldowns and a combat lock |
| D-025 | "No infinites (no infinites damage, protection, energy etc)" | Ceilings everywhere |
| D-028 | Level 20 enchantments found by exploration, copied by the Library of Alexandria | Cap XX; top levels from loot; library copies |
| D-031 | 8 GB systems on low settings; 64 GB loads a ton of chunks; server handles Distant Horizons | Potato to Ultra presets; server LODs |
| D-032 | "Protection should be equal for PvE and PvP" | One ruleset |
| D-034 | "Mace hits can definitely insta kill a person… that is the point of it" | No cap that stops a mace one-shot |
| D-035, D-036 | Anvil levels and rituals for "illegal" enchantments; common anvils only to vanilla levels | Anvil tiers; Binding Ritual |
| D-037, D-038 | Weapon grade from the maker's experience; weapon proficiency from use | Quality grades by Smithing level; proficiency per family |
| D-041–D-044 | Nullification before armour; same-kind gadgets don't stack; full nullification within 1,000 / 10,000 / 100,000; partial up to 60%; Protection 50%; armour 60%; 90% only after the Primordial dragon; the Ward halves the fall bonus | The damage order and the ceilings in section 4 |
| D-045 | Routes for players who dislike tech, magic, bosses or PvP; easier bosses are fine | Player routes, Assisted mode |

## 4. Systems

Numbers here are the current values. Where a number is a *proposal* it is marked. The requirement IDs say where each rule is tested.

### 4.1 Units and energy

- FE is the only energy unit any player sees (UNIT-001). Modern Industrialization: forgeEnergyPerEu = 1. GregTech CEu Modern: EU→FE and FE→EU ratios 1; voltage tiers become FE/t limits per amp (LV 32, MV 128 FE/t per amp). Mekanism shows FE; its internal 2.5 J per FE stays hidden. Draconic Evolution's OP and Ender IO's µI are FE.
- The pack's own physics scale for megaprojects is **1 J = 2.5 FE**, separate from Mekanism's internal rate (UNIT-003).
- Every conversion between energy forms (rotation, steam, Source, mana, FE) loses at least 10%, so no loop makes energy (UNIT-004).
- Other units: mB (1 bucket = 1,000 mB = 1 mol; 1 item = 1 mol), K, °C (Cold Sweat set to Celsius), bar, Sv, T, GeV, t/s.
- **Shared battery.** Flux Networks with More Flux Storage: Flux Accessors connect a Draconic Evolution energy core, a Mekanism Induction Matrix or Applied Flux storage as a network's battery (ENG-001).
- **Magic power.** From Era II an Arcane Dynamo (pack block) turns Ars Nouveau Source or Botania mana into FE, losing at least 10% (ENG-003).

### 4.2 Mod rules and storage

- 2–5 mods per everyday job (storage, transport, power, processing, chemistry, crafting automation, logic), each with its own focus; the structure doc's focus map names them (MOD-001).
- One owner for niche and infrastructure systems: EMI (JEI stays only as a hidden plugin host), FTB Chunks, FTB Quests, Better Combat, Lightman's Currency, Better Days, and each megaproject (MOD-002).
- No storage holds unlimited items: creative and infinite cells, bins and upgrades are removed (STO-001).

### 4.3 Travel network

| Tier | Era | Built from | Range | Cost | Cooldown |
| --- | --- | --- | --- | --- | --- |
| Waystone | I | Waystones | Same dimension until Era III | XP by distance + 2 FE per block from a Waystone Capacitor (1 MFE buffer) | 30 s + 1 s per 10 blocks; none within 100 blocks; +60 s across dimensions |
| Relay Gate | III | Mekanism Teleporter, Federation Relay | Any dimension the team has a gate in | FE by distance, ×4 across dimensions | 60 s, +60 s across dimensions |
| Rift Anchor | VI | Pack item on Flux Networks | Any realm; one per player | 1 GFE per jump | 10 minutes |

- **Combat lock.** No teleport longer than 64 blocks and no dimension change for 15 s after damage from a player or a boss; portals are blocked too. Blinks of 8 blocks or less are mobility and share the 3 s mobility cooldown (TRV-006).
- **Every source follows the rules** (TRV-007): Waystones items (inventory warp button off; global waystones charged); FTB Essentials /home, /warp, /spawn, /back, /tpa, /rtp off for players; Tempad on FE at Relay Gate rules; Mekanism Teleporter and Portable Teleporter; Iron's Spells Teleport (mobility) and Recall (travel); Ars Nouveau blink (mobility), warp scrolls and portals (travel); ender pearls and chorus unchanged but blocked by arena walls and anti-teleport plating; Void Tether and Horologe rewind as gadget rules; portals, Ad Astra rockets and Compact Machines blocked by the combat lock.
- Realm waystones link only after the player has entered the realm on foot (TRV-008).

### 4.4 Ceilings (no infinites)

One ruleset for PvE and PvP: nothing is scaled differently against players (CAP-001).

| Value | Ceiling |
| --- | --- |
| Damage per hit | 10,000,000, a safety ceiling only (high enough for the top Nullifier budget to matter) |
| Protection enchantments, all together | 50% |
| Armour, toughness and Protection together | The player's Armour Ceiling: 60% at first, 75% after the first authentic realm-dragon victory, 90% only after a Primordial dragon victory (Assisted and party wins count) |
| Partial nullification | 60% of each hit at the top tier |
| Full nullification | 100% of a hit, within 1,000 / 10,000 / 100,000 damage per minute by tier; 1 MFE per point cancelled |
| Everything except the Nullifier | 96% at most (60% partial, then 90% armour) |
| Max health | 200 (100 hearts) |
| Healing and life steal | 20% of max health per second; Lifeline revives are exempt |
| Movement speed | 3× walking; flight 4× |
| Enchantment level | XX, lower for some enchantments (4.9), never above the anvil's tier |
| Durability | Nothing unbreakable without upkeep; Unbreaking caps at X; formerly unbreakable items drain FE per use |
| Energy and item storage | No creative or infinite stores; biggest single energy store is a Draconic tier-8 core; every drive has a cap |
| Time acceleration | 4×, paid in FE per tick |
| Spawners and mob farms | Pay FE per spawn |

Renewable sources stay normal: cobblestone generators, solar panels and mob farms produce forever, at a cost (CAP-013). Replicated items, grades and proficiency all obey the same ceilings.

### 4.5 Damage order

Every hit passes these layers in order (DMG-001):

1. **Kinetic Ward** halves the fall bonus of a mace smash (the part from fall distance, Density included); the base hit still lands.
2. **Aegis Nullifier** cancels the whole hit while its per-minute budget covers it; anything above the remaining budget passes on.
3. **Kinetic Dampener** cancels a percentage of what is left.
4. **Protection enchantments**, up to 50%.
5. **Armour and toughness** on top, up to the player's Armour Ceiling.

**Worked example (must pass as a test, DMG-002).** A full-height smash deals 3,000, of which 2,800 is fall bonus. Ward: 1,600. Nullifier I with its full 1,000 budget: 600. Dampener III (60%): 240. Armour at 90%: 24 taken. At a 60% ceiling: 96 taken. A second smash in the same minute meets an empty Nullifier budget. Breach lowers armour by 15% per level, capped at VI.

### 4.6 Gadgets

- **Slots** (GAD-001). One Lifeline charm slot. A Gadget Belt of 4 slots (5 for the Artificer), at most 3 holding defence gadgets.
- **Heat** (GAD-002). Every activation adds Heat to a shared 100-point meter that vents 5 per second; at 100 the belt shuts down for 8 seconds.
- **Energy** (GAD-004). Gadgets draw FE from a worn battery or belt cell, recharged at Powah or Mekanism chargers or wirelessly through Flux Networks. Battery capacities are a *proposal* (Q-015).
- **No stacking** (GAD-003). Two gadgets of the same kind never add up: the strongest works, and the next takes over only while it recharges or is out of FE.

| Defence gadget | Era | Effect | Cost | Heat |
| --- | --- | --- | --- | --- |
| Aegis Nullifier I / II / III | IV / VI / VIII | Cancels whole hits up to 1,000 / 10,000 / 100,000 damage per minute | 1 MFE per point cancelled (up to 1 / 10 / 100 GFE a minute) | 10 per hit |
| Kinetic Dampener I / II / III | III / V / VII | Cancels 20 / 40 / 60% of every hit | 50 kFE per heart cancelled | 2 per hit |
| Kinetic Ward | V | Halves the fall bonus of one smash | 5 MFE; 30 s recharge | 15 |
| Purifier Coil | III | Cancels a harmful effect as it lands | 250 kFE per effect; 2 s per effect type | 10 |
| Thermal Veil | IV | Cancels fire and freezing damage | 20 kFE/s | 1/s |

A Nullifier III at full use burns 100 GFE a minute, about two-thirds of a 40-block Stellar Tokamak's output, so it only runs at full strength while Flux Networks charges the player from a big shared battery. The 15 utility gadgets (Cleanse Injector, Stim Projector, Medi-Beam, Disruptor, EMP Charge, Grav Anchor, Gravity Snare, Blink Module, Grapple Coil, Repulsor Pulse, Thermal Regulator, Pressure Seal, Echo Damper, Void Tether, Survey Scanner) are specified in the pack design doc's Gadget Belt table.

**Counters** (GAD-007, GAD-008). An EMP Charge drains 25% of every gadget battery within 6 blocks; each axe hit drains 2% of the target's battery; the Disruptor strips one shield or beneficial effect; a light hit spends Nullifier budget. For 3 s after any defence gadget fires, its wearer deals 15% less damage.

**Names.** Kinetic Ward halves the mace fall bonus; Kinetic Dampener is the partial nullifier; Aegis Emitter and Phase Buffer from older drafts are replaced by the Aegis Nullifier.

### 4.7 Lifeline (replaces the Totem of Undying)

The Totem of Undying is removed from the game; Evokers drop a Cracked Lifeline; Charm of Undying is out of the pack (LIF-001). Only one Lifeline works at a time (LIF-002).

| Lifeline | Era | Effect | Cost and recharge |
| --- | --- | --- | --- |
| Lifeline Charm | I | Prevents one death, leaves 2 hearts | Single use |
| Phoenix Coil | III | Revive with 4 hearts and 2 s of Resistance | 2 MFE; 10 minutes |
| Continuity Anchor | VI | Revive with half health and 3 s of immunity; clears effects | 50 MFE; 20 minutes |

### 4.8 PvP and combat styles

- **Opt-in** (PVP-001). PvP Flag, set so a hit lands only when both players have PvP on. Teammates never hurt each other (FTB Teams); claimed land is safe (FTB Chunks); Arena Core arenas switch PvP on for everyone inside.
- **Combat logging** (PVP-002). Logging out within 15 s of PvP damage leaves the body in the world for 15 s, where it can be killed and drops as normal.
- **The mace is meant to kill** (PVP-003). A full smash with Density one-shots a player whose defences are down. Against a full defence the attacker must first spend the Nullifier's budget and drain batteries; defenders answer with archers, the Kinetic Ward, Gravity Snare and shields. A missed smash leaves the attacker grounded.
- **Weapon families** each have a job and a counter: swords (all-round, parry), axes (break shields, pierce armour, drain gadget batteries), daggers (speed, backstab), spears and polearms (reach), maces (one decisive smash), bows and crossbows (range; falloff past 40 blocks), spells (area and control), gadgets (defence, mobility, traps).
- **Targets.** Two players in equal gear on the ground need 6–10 s to trade a kill (PVP-004, *proposal* metric).
- **Fairness fixes** (C-016): dashes, blinks and in-combat wind charges share a 3 s cooldown; gliding players take +25% projectile damage (PvE too); jetpacks overheat after 30 s of combat flight; after a root, freeze or stun the next lasts half as long, then the target is immune for 4 s (mobs too); defence costs attack (4.6).
- **Combat styles**, each with a counter: elytra macing, wind pogo, riptide strike, wall-runner, shield wall, battery tank, jet archer, combo caster (structure doc, Combat styles).
- **Disciplines** (C-003, *proposal*): Ranger beats Skyknight, Skyknight beats Arcanist, Arcanist beats Vanguard, Vanguard beats Duelist, Duelist beats Stalker, Stalker beats Summoner, Summoner beats Artificer, Artificer beats Ranger.
- Replicated and synthetic items carry a provenance tag so tournaments can ban them.

### 4.9 Enchanting, anvils and the Binding Ritual

- **Cap XX** for evenly growing enchantments (Sharpness, Smite, Bane, Power, Efficiency, Impaling, Density, Piercing, Loyalty, Sweeping Edge, Fire Aspect and similar; the Protections and Feather Falling, whose total stops at 50%). Lower caps (C-004): Unbreaking X; Breach VI; Fortune, Looting, Luck of the Sea, Lure, Quick Charge, Wind Burst, Riptide, Knockback, Punch, Depth Strider, Soul Speed, Swift Sneak, Frost Walker, Respiration and Thorns V; single-level enchantments I; the pack's unique enchantments V; other mods' enchantments reviewed one by one.
- **Where levels come from** (ENC-002). Table: never above the same era's anvil tier (vanilla maximums in Era I, +2 in Era II, X from Era III; Apothic shelves gated by era materials). Library of Alexandria: up to the highest level ever inserted, at most XX; a level-n book costs 2^(n−1) level-one points (XX = 524,288). Loot: XI–XV only in Era IV–V realms and bosses; XVI–XX only in Era V–VIII realms and the Primordial line. Villagers: vanilla maximums. Replicator: never raises a level.
- **Anvil tiers** (ANV-001). Anvil (Era I): vanilla maximums, with Easy Anvils' costs. Reinforced Anvil (II): +2. Arcane Anvil (III): X. Draconic Anvil (V): XV — the Enhanced Anvil block, renamed and recipe gated. Primordial Anvil (VII): XX — a pack block. An anvil refuses a book above its tier.
- **Binding Ritual** (ANV-002). An Occultism pentacle around a Draconic or Primordial Anvil joins enchantments that normally refuse each other (Density with Breach, all four Protections, Sharpness with Smite and Bane, Mending with Infinity). Each binding costs one realm gem, 30 XP levels and a bound spirit. At most three bindings per item. Ceilings still apply.
- **Unique enchantments** (ENC-004), found only, cap V: Realmbound, Resonant, Anchored, Cartographer's, Oathkeeper, Phoenix Bond.

### 4.10 Gems

Apotheosis gems plus Apothic Compats, Apotheosis x Iron's Spellbooks Compat, Zoey's Gems and Apothic Equipment. Sixteen realm gems, one per Eye-bearing realm, each carrying its realm's element (Fire, Frost, Shock, Arcane, Void, Temporal or Sonic) and found only there; full strength in their realm, half elsewhere. Sockets cap at 3, or 4 on Mythic gear (GEM-001, GEM-002).

### 4.11 Gear grades and weapon proficiency

- **Grades** (GRD-001–003), via Quality API, permanent, shown with the maker's name:

| Grade | Damage | Attack speed | Ability cooldown | Durability | Odds at Smithing 0 / 25 / 50 |
| --- | --- | --- | --- | --- | --- |
| Crude | −10% | −5% | +10% | −25% | 30 / 5 / 0% |
| Common | 0 | 0 | 0 | 0 | 60 / 45 / 20% |
| Fine | +5% | +3% | −5% | +15% | 10 / 35 / 40% |
| Superior | +10% | +6% | −10% | +30% | 0 / 14 / 30% |
| Masterwork | +15% | +10% | −15% | +50% | 0 / 1 / 10% |

Smithing is the crafter's Project MMO skill. Machines and autocrafting make Common; colony Blacksmiths reach Superior at most; Masterwork comes only from players. Graded gear is traded through Lightman's shops.

- **Proficiency** (PRF-001, PRF-002), per player and weapon family (swords, axes, daggers, spears, maces, bows, crossbows, shields; spells use Iron's skill trees). Each level: +0.5% damage, +0.3% attack speed, −0.5% ability cooldown with that family, up to 50. Unlocks: sword riposte at 20, mace air-brake at 30, dagger vanish at 40 (others: Q-011). Only real opponents count; training dummies stop at 10; shield blocks raise proficiency faster.

### 4.12 Player routes and bosses

- **Every era gate has at least two routes** (RTE-001). Era I: a Create machine, a magic processor or a colony worker processes 64 items. Era II: the FE grid milestone from machines, magic generators or a colony power plant (a Structurize blueprint fed by colony deliveries, not a new hut). Era III Eyes: conquest, a colony expedition contract or a survey chain. Era IV–V: a boss victory, Assisted and party wins included. Era VI: the colony can build and run the Tokamak. Era VII: colony-run or bought as a service. Magic steps have tech or gadget twins and the reverse.
- **Assisted mode** (BOS-001). Story bosses can be fought at 50% health and 40% less damage with longer warnings. The progression item always drops and the victory counts as authentic, including for the Armour Ceiling; loot rolls are halved and there is no trophy or title. Chosen at the summon point, or with an Accord Sigil within 30 s of a structure boss fight starting (C-013).
- **Party scaling** (BOS-002): boss health grows with the number of players; a solo fight is never harder than a group fight. **Colony escort** (BOS-003): MineColonies guards and Occultism spirits can fight alongside. **Retry** (BOS-004): dying to a story boss returns the player to the arena entrance with their gear, and the boss resets. **Gear without the boss** (BOS-005): boss-tier materials from the market, colony expeditions or a costlier craft.

### 4.13 Ore finding, search and new items

| Prospector's Draught | Era | Shows | Radius | Duration | Key ingredient |
| --- | --- | --- | --- | --- | --- |
| Common | I | Coal, copper, iron, tin | 24 | 90 s | Glow berries |
| Uncommon | II | Gold, redstone, lapis, lead, silver | 20 | 60 s | Amethyst shard |
| Rare | III | Diamond, emerald, osmium, uranium | 16 | 45 s | A realm reagent |
| Exotic | V | Draconium, Terminite, realm minerals | 12 | 30 s | Dragon scale |

One draught locks the others out for 3 minutes. The server runs Anti-Xray, and a draught reveals real blocks only inside its radius while it lasts (DRA-001, DRA-002). Search: EMI, storage terminals, Storage Finder for loose chests, the Codex and quest search. The 16 new pack items are listed in the structure doc and the Custom content tab.

### 4.14 Performance, load time, Distant Horizons and the Arrival Shield

| Preset | For | Java memory | Render / simulation | Distant Horizons | Shaders |
| --- | --- | --- | --- | --- | --- |
| Potato | 8 GB system | 5 GB | 6 / 5 | Off | Off (Lite profile; 16× textures) |
| Low | 16 GB | 8 GB | 8 / 6 | Off | Off |
| Medium | 16–24 GB | 10 GB | 12 / 8 | 32 chunks | Off |
| High | 32 GB | 14 GB | 16 / 10 | 64–128 chunks | Light |
| Ultra | 64 GB+ | 24–32 GB | 24–32 / 12 | 256–512 chunks | Full |

- The Lite install profile leaves out client-only cosmetic mods; content mods stay because they must match the server. If Potato doesn't fit 5 GB, the gap is recorded and content cut by memory cost, never hidden (PERF-004).
- Load targets: main menu under 60 s, single player under 40 s, multiplayer join under 20 s, on reference hardware after the first launch (Q-003). Every launch logs its time; each mod's load cost is measured (LOAD-001, LOAD-002).
- Distant Horizons 3.3 runs on the server and clients; the server generates LODs from pregenerated chunks (Chunky), with its own thread budget, a per-player rate limit and a pause below 18 t/s. LOD data must not reveal ores. Clients without DH join normally. LOD Server Support is not used (DH-001, DH-002).
- **Arrival Shield** (SHD-001). On login, respawn and dimension change the player is immune, unaffected by physics, without a hitbox and unseen by mobs until the first movement key, jump, attack, item use or opened container, or 60 s, whichever comes first, with a 1 s fade (*proposal*). Turning the camera does not lift it. The player can't pick up items, keep extra chunks loaded or block others. It is not applied on respawn or dimension change within 15 s of combat damage.

### 4.15 Everything else in the design

The eras, realm content kits, hazards, elements and reactions, the Ender Dragon rework and Primordial modules, Disciplines and their upgrade trees, Practice and Mastery, magic by era, alloys and cores, the replicator and its prices, the Bio-Spawner, colonies in every realm, the Federation, megaprojects and the chemistry catalogue are specified in the structure doc and the pack design doc. The requirements Sheet extracts every labelled item (Design items tab) and every table row (Spec tables tab) from both, so each one can be tracked as a requirement.

## 5. The mod list

- The mod manifest's Manifest tab is the list: **1,378 mods** (192 Core, 981 Include, 71 Include (test), 134 Library). Excluded mods (619) must never be installed; Reserve mods (219) need the same audit before they are added.
- **Sides.** Client only: not on the dedicated server. Server only: on the dedicated server and in the client install (single player runs an internal server), not needed to join. Both: everywhere.
- **Dependency audit (13 December).** Every NeoForge 1.21.1 build's declared dependencies and incompatibilities were checked. Added for missing requirements: CB Multipart, Voltaic, Refined Storage – Quartz Arsenal, Forgified Fabric API, Framework, Bad Packets. Added for opt-in PvP: PvP Flag. Removed for declared conflicts: Monocle, TooManyRecipeViewers, Steve's Realistic Sleep, Seamless Sleep, Immersive Snow, Better Mods Button, (Sodium) Chloride, Colorwheel and Colorwheel Patcher. 24 side flags corrected. Two acceptable mismatches remain (same mod id on another page). The 100 CurseForge-only mods are checked by the CurseForge toolchain at first launch.
- **Distribution.** Mods hosted on only one platform can't simply be referenced from the other. A platform-availability and licence matrix is required before release (PKG-007, Q-007).

## 6. How it is built (summary)

The implementation plan has the details. In short: a version-controlled repository with a lockfile (packwiz recommended); a companion mod (working name cdg\_core, Java 21, NeoForge 21.1) for every mechanic that needs code — damage order and ceilings, gadgets and Heat, Lifelines, travel and the combat lock, the Arrival Shield and combat-log body, anvil tiers and bindings, grades and proficiency glue, Assisted bosses and party scaling, draughts, new items and blocks; KubeJS with LootJS and MoreJS for recipes, tags, loot and trades; datapacks for enchantments, gems and worldgen; configs for everything a mod already offers; FTB Quests and the Codex for guidance. Every number above is a config value. CI builds the companion mod, runs unit tests and GameTests, runs the dependency audit and boots a server.

## 7. Open questions

Answer these before or during the build. Each has a proposed default that builders use until the owner answers.

| ID | Question | Proposed default |
| --- | --- | --- |
| Q-001 | Thirst system? | No |
| Q-002 | Which victory gives the 75% Armour Ceiling? | First authentic realm-dragon victory |
| Q-003 | Reference hardware and timing for load targets? | 8-core 2020+ CPU, NVMe, 32 GB RAM, Medium preset, second launch; Play → title; Play Selected World on a pre-generated world → first control; Join → first control on a LAN server |
| Q-004 | Heat on defence gadgets? | Yes |
| Q-005 | Belt layout 4 (5) slots, ≤3 defence? | Yes |
| Q-006 | Discipline counter ring? | Yes, confirm in duels |
| Q-007 | CurseForge, Modrinth or both? | CurseForge first; licence check for Modrinth-only mods |
| Q-008 | JEI or TooManyRecipeViewers behind EMI? | JEI; test TMRV later |
| Q-009 | Server hardware? | 8+ cores, 16–24 GB, NVMe |
| Q-010 | Languages? | English, then Portuguese (Brazil) |
| Q-011 | Proficiency unlocks for other families? | One signature move at 20, 30, 40 each |
| Q-012 | Per-enchantment caps? | As in 4.9 |
| Q-013 | FTB Essentials teleports off for players? | Yes |
| Q-014 | Keep GregTech CEu Modern (beta on 1.21.1)? | Keep; drop if it blocks |
| Q-015 | Gadget battery capacities? | 10 MFE, 1 GFE, 50 GFE |

**Q-016 (added while planning).** LuckPerms and FTB Ranks are both in the pack, and NeoForge uses one permission handler. Proposed default: LuckPerms, with FTB Ranks removed after checking that FTB Essentials and FTB Chunks read permissions through NeoForge's permission API.

## 8. Risks

The Risks tab has twelve. The largest: nothing was verified in game (R-001); 1,378 mods in 5 GB (R-002); load targets far below what big packs manage (R-003); GregTech CEu Modern and Better Combat are beta on 1.21.1 (R-004, R-005); Forgified Fabric API's load cost (R-006); young and unofficial mods (R-007); distribution limits between platforms (R-008); LODs leaking ores (R-009); the size of the companion mod (R-010); two permission mods competing (R-012).

## 9. Glossary

The Glossary tab defines every pack term (FE prefixes, eras, lanes, realms and Eyes, authentic victory, Assisted mode, World Tier, Disciplines, Armour Ceiling, the three defence gadgets, Heat, the Gadget Belt, Lifeline, grade, proficiency, binding and god piece, combat lock, Arrival Shield, Relay Gate, Rift Anchor, Waystone Capacitor, Potato and Lite, LOD, proposal, companion mod).
