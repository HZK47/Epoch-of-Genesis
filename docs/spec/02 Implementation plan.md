# Civilization, Dimensions & Genesis — implementation plan

> **Historical design snapshot — current project: Epochs of Genesis.** Read [owner decisions](../decisions/OWNER_DECISIONS.md) and the [development constitution](../DEVELOPMENT_CONSTITUTION.md) first. OD-001–009 override conflicting fixed-count, client-testing, performance-cut, publication, localization and approval provisions; OD-009 supersedes the second-language portion of OD-008 and requires English only in current scope. Current execution and acceptance criteria are in the updated `csv/plan.csv`, `csv/requirements.csv` and `csv/tests.csv`. Original design text below is retained for provenance.

Dec 13, 2026 · @Henry

How to build the pack described in the [master specification](https://claude.ai/artifact/MPeLKEriywApYXRFZVVtMr), step by step. Every task points to requirement IDs in the [requirements and build plan](https://claude.ai/artifact/6AXcyPiTzJ9Rz3w7Hk5JvZ) Sheet, whose Plan tab holds the same steps as a tracker. Architecture choices here are recommendations: where a choice is the owner's to make, it is listed as an open question.

## Read this first (for AI coding tools)

1. Read the master specification in full before writing anything. It overrides every other document.
2. Work one Plan step at a time. Before a step, list the requirement IDs it covers; after it, mark each requirement's Status and record the test that proved it.
3. Never invent a number, rule, item or mod. Use the spec, the Sheet's Design items and Spec tables tabs, and the structure doc. If something is missing, use the open question's proposed default, say so in the change description, and add it to the owner's list.
4. Never install a mod from the Excluded list, and never add a mod without running the dependency audit. A mod added for a reason must have that reason in the manifest.
5. Every pack number lives in the companion mod's server config or a mod's config, never hard-coded.
6. Every mod fact in the docs came from online research (D-008). On first launch, check each config key and behaviour you rely on; when reality differs, fix the document in the same change.
7. Keep changes small and tested: one system per change, with its unit test or GameTest.

## Architecture

| Layer | Tool | Owns |
| --- | --- | --- |
| Mod list | packwiz (lockfile) | 1,378 pinned mods, sides, client and server exports |
| Configs | config/ and defaultconfigs/ | Every setting a mod already offers (Config changes tab) |
| Recipes, tags, loot, trades | KubeJS + LootJS + MoreJS (+ KubeJS Create, KubeJS Mekanism, KubeJS Iron's Spells) | Era gates, unification, removed items, loot gating, villager trades |
| Data | kubejs/data (loaded as a datapack) | Pack enchantments, Apotheosis realm gems and affixes, Occultism ritual recipes, worldgen tweaks, tags |
| Assets | kubejs/assets (loaded as a resource pack) | FE relabels for EU, OP and µI; names (Draconic Anvil); textures and models for pack items |
| Mechanics | Companion mod cdg\_core (Java 21, NeoForge 21.1 MDK, Mojang mappings + Parchment) | Everything that needs code (below) |
| Guidance | FTB Quests, Modonomicon or Patchouli (Codex) | 42 chapters; one Codex page per mechanic |
| First launch | FancyMenu, Default Options, Memory Settings | The five presets, Java memory |

**Why one companion mod.** The pack's own rules (damage order, ceilings, gadgets, travel, anvils, bosses) depend on each other and on exact numbers. One mod with one config file and real tests keeps them consistent; scattered scripts would not.

### Companion mod modules

| Module | Does | Main hooks (confirm names in NeoForge 21.1 and each mod's API) | Requirements |
| --- | --- | --- | --- |
| config | One server config with every pack number | ModConfigSpec | PKG-011 |
| damage | The damage order, Protection 50%, Armour Ceiling, safety cap, defence-costs-attack | LivingIncomingDamageEvent and its damage container reductions; attribute clamps | DMG-001–004, CAP-001–008 |
| ceiling | Per-player Armour Ceiling 60/75/90 and the victory ledger | Player data attachment; boss death events | CAP-004 |
| gadgets | Gadget Belt and charm slots, Heat, batteries, defence and utility gadgets, counters, no-stacking | Curios slot data and ICurioItem; item energy capability; synced Heat | GAD-001–009, ENG-002 |
| lifeline | Lifeline Charm, Phoenix Coil, Continuity Anchor; totem removal | Death event cancel and health set; loot (with LootJS) | LIF-001–002 |
| travel | Waystone Capacitor and FE requirement, Federation Relay, Rift Anchor, combat lock, teleport and portal blocking, discovery links | Waystones warp-requirement API; entity teleport and dimension-travel events | TRV-001–008 |
| arrival | Arrival Shield | Login, respawn and dimension-change events; server-side input detection | SHD-001 |
| pvp | Combat-log body; mobility cooldown; glider projectile bonus; jetpack overheat; control fading; provenance tag | Logout event plus a temporary body entity; effect events | PVP-002, PVP-005–008, PVP-010 |
| anvils | Reinforced, Arcane and Primordial Anvils; tier limits; ritual-marked items; Draconic Anvil gating | Anvil update event; Enhanced Anvil integration; item data component for bindings | ANV-001–002 |
| enchanting | Unique enchantments' effects; replicator level rule | Data-driven enchantment effects plus events | ENC-004 |
| quality | Grade roll from Smithing level; Common for machines; colony cap; maker's mark | Crafting events; Quality API; Project MMO API | GRD-001–003 |
| proficiency | Glue for weapon-family skills, unlocks, dummy cap | Project MMO configuration first; code only for unlocks | PRF-001–002 |
| bosses | Assisted mode, Accord Sigil, party scaling, escort, arena respawn | Entity join events with a #cdg:story\_bosses tag; respawn position | BOS-001–004 |
| draughts | Four Prospector's Draughts; ore sight; Anti-Xray reveal | Mob effects; client renderer; server block updates within the radius | DRA-001–002 |
| energy | Arcane Dynamo (Source or mana to FE, ≥10% loss) | Block entity with energy capability | ENG-003 |
| items | The 16 new pack items and blocks | Registries | ITM-001 |

### Repository layout (recommended)

```
cdg-pack/
  pack/              packwiz: pack.toml, index.toml, mods/*.pw.toml
  config/            client and common configs
  defaultconfigs/    server config templates copied into new worlds
  kubejs/            startup_scripts, server_scripts, client_scripts, data, assets
  config/ftbquests/  quests (SNBT)
  companion/         cdg_core Gradle project (src/main, src/test, gametests)
  tools/             dependency audit, benchmark and scan scripts
  docs/              master spec, this plan, exports of the Sheets
  .github/workflows/ CI
```

### Continuous integration

- Build the companion mod; run unit tests and GameTests.
- Run the dependency audit against the lockfile (PKG-005); fail on any new missing dependency or declared incompatibility.
- Export the pack; boot a dedicated server headless and wait for "Done" (T-001).
- Scan recipes and loot for creative or infinite items and for enchantment levels above their gates (T-010, T-018).
- Compare the installed mod IDs with the manifest (PKG-002).

## Phases

Each phase ends with its exit check. Steps match the Plan tab.

### Phase 0 — Setup

- 0.1 Repository, packwiz project, CI, issue tracker with one issue per requirement ID.
- 0.2 Companion mod skeleton with its config, unit tests and GameTests.
- 0.3 Go through the open questions with the owner. At least Q-003 (reference hardware), Q-007 (platform), Q-008 (JEI or TMRV) and Q-016 (permission handler) before Phase 2.

**Exit:** CI green on an empty pack; the companion mod loads in a dev client.

### Phase 1 — Boot

- 1.1 Add all 1,378 mods with pinned files; apply side flags (PKG-001–004).
- 1.2 Boot the client and a dedicated server; fix every crash, missing dependency and conflict; switch on the dependency audit in CI (PKG-005, PKG-006, PKG-008).
- 1.3 Platform-availability and licence matrix (PKG-007).

**Exit:** the client reaches the title screen, the server prints "Done", and a client joins.

### Phase 2 — Baseline

- 2.1 Load-time and memory benchmark on the reference hardware; per-mod load budget; decide on Include (test) mods and Forgified Fabric API (LOAD-001, LOAD-002, PERF-004, PERF-006, PERF-007).
- 2.2 Five presets, the Lite profile and the Java flags (PERF-001–003, PERF-005).
- 2.3 Distant Horizons on the server, pregeneration, and the ore-leak test (DH-001, DH-002).

**Exit:** benchmark report published; every preset applies its values; LODs stream without ores.

### Phase 3 — Rules

- 3.1 Units and energy (UNIT-001–005, ENG-001).
- 3.2 Tags and unification, era gates in recipes, the focus map, single owners, removal of creative and infinite items, tick accelerators and spawners (MOD-001, MOD-002, STO-001, CAP-010–013).
- 3.3 Enchanting caps, loot gating and villager trades (ENC-001–003).

**Exit:** no screen shows another energy unit; recipe and loot scans are clean.

### Phase 4 — Systems, wave one

- 4.1 Damage order and ceilings, with the worked example as a test (DMG, CAP).
- 4.2 Gadget Belt, Heat, batteries, defence gadgets, Lifelines and counters (GAD, LIF).
- 4.3 Travel network and every teleport source (TRV).
- 4.4 Arrival Shield and combat-log body (SHD-001, PVP-002).
- 4.5 Anvil tiers, Binding Ritual and unique enchantments (ANV, ENC-004).

**Exit:** all unit tests and GameTests for these requirements pass.

### Phase 5 — Systems, wave two

- 5.1 Grades and proficiency (GRD, PRF).
- 5.2 PvP rules (PVP).
- 5.3 Bosses: Assisted mode, party scaling, escort, arena respawn, boss materials without the boss (BOS).
- 5.4 Prospector's Draughts, search, new items, Arcane Dynamo (DRA, SRC, ITM, ENG-003).

**Exit:** duel, boss, craft and item tests pass.

### Phase 6 — Content

- 6.1 Era gates and exits with every alternative route (RTE).
- 6.2 Realms, Eyes, hazards, minerals, alloys and realm gems (GEM; Design items).
- 6.3 Colonies in every realm, megaprojects, the Primordial line, the replicator and the Bio-Spawner (Design items, Spec tables).

**Exit:** each era gate passed once by each route; each realm's checklist done.

### Phase 7 — Guidance

- 7.1 FTB Quests (42 chapters), the Codex, recipe labels and translations (QST, LOC).

### Phase 8 — Balance

- 8.1 Playtests for duels, bosses, economy, energy, load time and memory. Every *proposal* number is settled or kept with a reason.

### Phase 9 — Release

- 9.1 Release candidate: server and client packs, changelog, documents updated. A fresh install plays from Era I to a Primordial victory.

## Definition of done

A requirement is done when its behaviour is built, its numbers are in config, its test passes (named in the Tests tab or the requirement's acceptance check), the documents still match, and its Status in the Sheet is set to Done.

## Added during planning

**Q-016 — one permission handler.** LuckPerms and FTB Ranks are both in the pack, and NeoForge uses one permission handler. Proposed default: LuckPerms is the handler, and FTB Ranks is removed after confirming that FTB Essentials and FTB Chunks read permissions through NeoForge's permission API. Decide in Phase 0.
