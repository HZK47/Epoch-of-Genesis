## Development checkpoint (2026-12-20): fake-player checks on the full set

HEAD ad01fad on `task/mod-research-index` (pushed). New since 0815ed3: GameTests for the whistle gate, FE upkeep and boss arena heal (107/107 on three consecutive runs; the flaky lifeline and phoenix death tests were caused by the test arena catching other tests' mock players, now scoped to one UUID); `/cdg selftest` (permission 4, `SelfTestCommand`) drives a NeoForge FakePlayer through Project MMO and FTB Quests on the full 1,117-jar set over RCON: Smithing read 0 then 37 after setLevel, gold-coin reward claim 0 -> 2 coins, 16 real `dmr:dragon_whistle.<colour>` ids refused at Era 1 (evidence 60-63). Boss ingot recipes confirmed registered. Method: `.tmp/rcon_full.sh` with `rcon_boot.py "list" "cdg selftest"`, rebuild the jar with `gradlew jar` and copy it into `.tmp/prod-server/mods` first; RCON answers ~10 min after `Done`. KubeJS probe pitfalls: no `const` redeclaration, no `getClass`, `java.lang.Class` filtered. Still needs a real player or client: quest completion and claim UI, real bosses in arenas, client checks. Open: PERF-001, DH-002, DRA-002 (Anti-Xray), BOS-003, BOS-005 market and expedition, QST-003, TRV-007 sources, release.json promotable:false. One boot hit a registry-init crash once (not repeated).

## Development checkpoint (2026-12-18): whistle gate, teleport commands, FE upkeep

- 2026-12-19 end of day: GRD-002 reads Project MMO smithing (reflection, 071931f); AD-088 removed Eternal Starlight's Delight (recipe hook stalled startup); the rebuilt full set (1,117 jars) now boots to Done in about 170 s and answers RCON (evidence 53-57; post-Done start-up work in WorldEdit and MEGA Cells delays commands by minutes, unresolved); quests load on the full set (42 chapters, 97 quests); BOS-004 has a passing GameTest (104/104). Held-out jars for the test server: MineColonies Tweaks, Quality API, silver_lib, Eternal Starlight's Delight (`.tmp/held-out/`). Next: reward parsing check, post-Done delay options, BOS-003/005 design, client checks.


- 2026-12-19 later: item tasks for all era lanes and gold coin rewards (AD-086), BOS-004 config-driven arena death return (AD-087, unit suite 222/0, no arenas configured), TRV-007 ledger note. BOS-003 needs no code until boss arenas exist (guards fight hostile mobs already); BOS-005 needs a boss-material list and Lightman's trader data, not yet designed. Next: BOS-005 design, full-set boot when memory allows, remaining TRV-007 sources via runtime test.


- 2026-12-19 verification: GameTests re-run on HEAD 7aad0f4 code, 103/103 passed (log .cache/agent/logs/da2fe5e38f6144499f732b5ec0241b57.log); context handoff refreshed (.cache/agent/context-handoffs/20261219T183929Z-f358994471dc4695a35e1d06e5fd1d6a.json). Lite KEEP review (AD-076) and evidence 52 (full-set boot not reached) are recorded in their own files.


HEAD 1fc12bf on `task/mod-research-index` (pushed). AD-083 Dragon Whistle gated to Era V (`WhistleGateEvents`); AD-084 FTB Essentials /home /warp /spawn /back /tpa /rtp disabled (`pack/config/ftbessentials.snbt`, confirmed rewritten in a five-jar boot); AD-085 powered tools pay `[upkeep] fePerUse` (50) per block broken (`FeUpkeepEvents`). Unit tests 218/0; pack validation 1407/0; GameTests not re-run (103/103 earlier).
Not verified in game: whistle gate (Dragon Mounts absent from the GameTest runtime), FE upkeep, quest items, Codex, FTB Essentials refusals. The rebuilt 1,120-jar full set has not been booted (host memory protection killed earlier full boots; ask before retrying, 14 GB was free at the last check).
Next: full-set boot when allowed; TRV-007 remaining sources (Tempad, Mekanism teleporters, Iron's Spells, Ars Nouveau, Ad Astra, Compact Machines); BOS-003/004/005 need a boss system; QST-003 EMI plugin; quest lanes and rewards; client checks; release.json stays promotable:false.

## Development checkpoint (2026-12-18): quest tasks and rewards

Branch `task/mod-research-index`. Quests (AD-077, AD-080..082): 42 chapters, 97 quests; item tasks on the content quests of Eras I-V, VI Adventurer and VIII Engineer (ids checked against jar item models, not resolved in game); every quest pays placeholder XP (100; 300 realm Conquest; 500 exit milestones). Generator `tools/pack/gen_quest_chapters.py` (`ITEM_TASKS`, `XP_REWARD`); verify with `.tmp/rcon_ftbq.sh` (five-jar boot, expect "Loaded 3 chapter groups, 42 chapters, 97 quests"), `packwiz refresh` in `pack/`, validation (Node on PATH), `tests/pack`.
Checks this stretch: validation 1406/0, pack tests 16/16, boot loaded 97 quests. Unit/GameTests unchanged (214/0, 103/103).
Next: item/currency rewards after balance; remaining lanes' tasks; CAP-009 FE drain; Dragon Whistle range check; BOS-003/004/005 need a boss system; QST-003 needs an EMI plugin; client and Curios checks; release.json stays promotable:false.

## Development checkpoint (2026-12-18): Codex, quests, presets

HEAD 0dfce88 on `task/mod-research-index` (pushed). Since the previous checkpoint: Apothic Breach/Unbreaking config confirmed read by Apothic in a five-jar boot (evidence 51); 42 FTB Quests chapters with 97 checkmark quests generated from the structure doc (AD-077, AD-080) and loaded by FTB Quests in a boot; a Patchouli Codex with 141 entries (custom content, era milestones, 16 dragon modules, 16 realms; AD-078) given when a Town Hall is placed (AD-079); performance preset table (AD-075). The disposable server's mods folder was emptied by a script bug and rebuilt (evidence 50).
Method that works for small boots: `.tmp/rcon_ftbq.sh` style scripts (set -e, restore trap, run from /c/EoG, small jar set, 5 GB heap). Generators: `tools/pack/gen_quest_chapters.py`, `tools/pack/gen_codex.py`; both are compared with the committed output by `tests/pack`. After editing `pack/`, run `.tools/bin/packwiz.exe refresh` inside `pack/`; validate with Node on PATH.
Checks: unit 214/0, GameTests 103/103, pack validation 1406/0, pack tests 16/16.
Open: real quest tasks and rewards, QST-003 recipe labels, CAP-009 FE drain, PERF-001 buttons and Lite ZIP, DH-002, BOS-003/004/005, Dragon Whistle details, client and Curios checks, release.json promotable:false.

## Development checkpoint (2026-12-18): configs, loot, spawners, Lite selector

HEAD d08f6fd on `task/mod-research-index` (pushed). Since the CAP-009 checkpoint: creative-item recipes removed by a KubeJS script, 102 ids, loaded in a full-set boot (AD-068); creative-only loot stripped by a global loot modifier and the `cdg:creative_only` tag (AD-069); pack configs for Modern Industrialization and Mekanism energy (AD-070), Apothic Breach and Unbreaking caps (AD-071), Just Dire Things Time Wand 4x (AD-073), Distant Horizons threads and rate (AD-074); spawner blocks pay FE from a nearby energy block (AD-072); JVM flag table per preset (AD-075); Lite profile selector (AD-076).
Checks: unit 214/0, headless GameTests 103/103, static pack validation 1363/0 (needs Node on PATH: `C:\Program Files\nodejs`), pack tests 10/10. `packwiz refresh` run from `pack/` regenerates `index.toml` and `pack.toml` (`.tools/bin/packwiz.exe`). A full-set boot to check the Apothic config was killed by the host low-memory protection; no retry.
Open: CAP-009 Unbreaking per-use FE drain, other accelerators and mob farms (CAP-011/012), PERF-001 buttons and a Lite ZIP, DH-002, QST-001 quest chapters (FTB Quests SNBT format unverified), Dragon Whistle details, client and Curios checks, release.json promotable:false.

## Development checkpoint (2026-12-18): Creative items removed

First pack-level KubeJS script (AD-068): `pack/kubejs/server_scripts/creative_items_removed.js` removes recipes for 112 creative or infinite items; index and pack hashes updated and reproduced by `packwiz refresh`. Static validation 1359/0 (needs Node on PATH: `C:\Program Files\nodejs`). Not run in KubeJS.
Open: LootJS loot removal (CAP-010), registry check of the ids in a booted server, Dragon Whistle details, client and Curios checks, release.json promotable:false.

## Development checkpoint (2026-12-18): CAP-009 first slice

Unbreakable gear carried by survival players is stripped of the flag once a second (AD-067). Unit 211/0, headless GameTests 101/101. Latest handoff `20261218T204312Z-cf95279badaa466aba82d6395f0b8090.json`.
Open: Unbreaking cap and FE drain per use (CAP-009), CAP-014 replicated items ceiling, Dragon Whistle details, client and Curios checks, release.json promotable:false.

## Development checkpoint (2026-12-18): Blueprint Table

Blueprint Table built (AD-066): Era III block that hands out Structurize's Scan Tool and Build Tool, looked up by registry id (no compile dependency). Unit 210/0, headless GameTests 100/100. Hand-out untested (Structurize absent from the GameTest runtime).
Open: Dragon Bond Whistle details (AD-061), client and Curios checks, Colony Ledger against a real colony, release.json promotable:false.

## Development checkpoint (2026-12-18): Codex Lens

Codex Lens built server-side (AD-065): block name, id (click-to-copy), source mod and tags; recipe, model, icon, lang, `CodexLensLinesTest`. Unit 209/0, headless GameTests 100/100. Opening Codex/EMI screens (client) not built.
Open: Blueprint Table (deferred, AD-063), client and Curios checks, Colony Ledger against a real colony, release.json promotable:false.

## Development checkpoint (2026-12-18): Field Lab

HEAD cdd7387 on `task/mod-research-index` (pushed). Since the Colony Ledger checkpoint: Survey Drone scan GameTest (AD-060), Blueprint Table deferred (AD-063), Field Lab built as a provenance and realm-gem analyser (AD-064), ITM-001 ledger row updated, Botany Pots finding corrected to log noise (evidence 44), reduced MineColonies boot at 5 GB reached Done with cdg_core (evidence 45). Verification: headless GameTests 100/100, unit suite 207/0 (last full run before the Field Lab; Field Lab has no pure-logic test). Owner limit: every test must fit in 8 GB; the 9 GB full-set boot needs a check first.

Open: Codex Lens (client side, unverified by design), Blueprint Table (deferred), client and Curios checks, Colony Ledger against a real colony, release.json promotable:false.

## Development checkpoint (2026-12-18): Colony Ledger

HEAD c7927e6 on `task/mod-research-index` (pushed). New owner instruction: full autonomy on tests and implementation; every test must fit in 8 GB or less (anything higher needs a check first); never stop processes I did not start (saved to memory). Added the Colony Ledger (AD-062) with a compile-only MineColonies dependency from the LDTeam Maven (needs one online Gradle resolve on a fresh machine), the Survey Drone (AD-060) and the Dragon Whistle mapping (AD-061). Verification: unit suite 207/0, headless GameTests 98/98, static pack validation 1358/0. The ledger was not run against a real colony.

Open: Blueprint Table (Structurize API, same compile-only approach possible), Codex Lens (client side), Field Lab (no data model), full-set `cdg` command boot (9 GB heap exceeds the 8 GB limit; use reduced sets), client checks, Botany Pots/H&H data, release.json promotable:false.

## Development checkpoint (2026-12-18): Survey Drone

HEAD 44d9c17 on `task/mod-research-index` (pushed). Added the Survey Drone (AD-060): Era VI, reports the top 12 ores in the loaded chunks of a 512-block area via chunk-section palette counts, 5-minute cooldown. Verification: unit suite 206/0, headless GameTests 98/98, static pack validation 1358/0. No GameTest for the drone; in-game output and icon unverified.

Open: Codex Lens, Blueprint Table, Field Lab, Dragon Bond Whistle, Colony Ledger (each needs another mod's API: Codex/EMI, Structurize/MineColonies, dragon mod); full-set `cdg` command boot (three attempts failed, evidence 43; rerun only when asked); client checks (not authorized); Botany Pots/H&H data; release.json promotable:false. Latest handoff 20261218T035011Z.

## Development checkpoint (2026-12-18): Temporal drift counters

HEAD 63656bf on `task/mod-research-index` (pushed). Added the Horologe Circlet (50% rise cut, `HazardMeter.next` rise-reduction overload) and the Return Kit (clears Temporal drift, teleports to respawn) with the Stillglass Vial, so all Temporal counters in the hazard table exist (AD-057, AD-059). Verification: unit suite 204/0, headless GameTests 98/98. Placeholders: recipes and icons; worn rendering and cross-dimension return unverified.

Open: command-driven full-set boot (host memory protection killed it once; rerun only when asked); in-game and client checks (need an authorized client test); Botany Pots/Herbs and Harvest data (evidence 42, per-crop work, low priority); release.json promotable:false. Latest handoff 20261218T025344Z predates the suits and the Temporal gear, open items otherwise unchanged.

## Development checkpoint (2026-12-17): Hazard Suits

HEAD d7b3186 on `task/mod-research-index` (pushed). Eight FE-powered Hazard Suits, one per hazard meter (AD-058; amends AD-051: an unpowered suit does nothing), reusing the leather armour layer tinted per hazard, placeholder recipes and icons, GameTest-covered. Verification: unit suite 203/0, headless GameTests 97/97. Not seen in game: worn rendering, icons, recipes.

Open: Horologe gear, Return Kit and 50%-cut gear (spec gives no numbers); command-driven full-set boot (killed once by host low-memory protection, rerun only when asked); Botany Pots/Herbs and Harvest data mismatch; client and real Curios behaviour; release.json promotable:false. The latest context handoff (20261218T025344Z) predates the suits but its open items are otherwise current.

## Development checkpoint (2026-12-17): GregTech dropped, DivineRPG boots, Stillglass Vial

HEAD f86d23e on `task/mod-research-index` (pushed). GregTech, GregLink and LDLib2 removed (AD-056; no build boots on a dedicated server; UNIT-001/002 notes updated). DivineRPG and its Boss Checklist add-on boot in the full set with Supplementaries absent (AD-029). BrandonsCore multiblock errors are foreign-format noise (evidence 41). Stillglass Vial counters Temporal drift (AD-057). Verification: unit suite 203/0, headless GameTests 96/96; disposable server (1,118-1,120 jars) reaches Done with 0 FATAL, server load only.

A command-driven full-set boot (`cdg era` commands) was killed by host low-memory protection and has NOT been rerun; rerun only when asked. Open: Hazard Suits (AD-051, not built), Horologe gear and Return Kit, Botany Pots/Herbs and Harvest data mismatch, client and real Curios behaviour, release.json promotable:false.

## Development checkpoint (2026-12-17): full server set boots; GregTech blocked

HEAD 17607ff on `task/mod-research-index` (pushed). Since the previous checkpoint: Void meter and End-edge rule (AD-050, AD-052), Hazard Suit design plan (AD-051, not built). Manifest changes from full-pack boots (evidence updates 31-39): removed NERB, Bits 'n Bobs, Kaleidoscope End (AD-053), MineColonies Tweaks and Compatibility (AD-054), Malfu Combat Animation pinned to 3.0 (its 3.1 declares an invalid version), added SilverLib for Quality API, moved Structory: Towers to a Paxi datapack path (AD-055). Disposable server (1,118 jars, direct `java` launch with a fresh world) reaches `Done` in about 220-300 s with Apotheosis, Quality API, Alshanex Familiars and ModernFix, 0 FATAL; `cdg_core` was loaded but no commands run in the full set. Verification: unit suite 203/0, headless GameTests 95/95.

BLOCKER (owner decision): GregTech CEu Modern does not boot on a dedicated server (7.0.2 with three LDLib versions; 1.4.6 needs a Create class the pinned Create lacks); GregLink depends on it; the structure doc names GregTech in 14 places. Drop it (Modern Industrialization, Mekanism and Create: The Factory Must Grow cover the tiers) or wait for a fixed build.

Open: Hazard Suits and Temporal-drift counters (spec gives no numbers, recipes or art); DivineRPG (AD-029); Botany Pots/Herbs and Harvest data mismatch and loot-table noise (evidence 34-35); real Curios and client behaviour; release.json stays promotable:false.

## Development checkpoint (2026-12-17): all eight hazard meters

HEAD 6ccc395 on `task/mod-research-index` (pushed). Corruption (Voidscape; Cleanse Injector clears), Temporal drift (Chrono Dawn; no counter yet), Void (Voidscape; Void Tether counters) and the Night Vision counter for Darkness were added (AD-049, AD-050, agent defaults). GregTech: GTCEu 1.4.6 boots on a server in a reduced test but GregLink needs 7.x, so the manifest is unchanged (evidence update 30). Verification: unit suite 202/0, headless GameTests 95/95. The context handoff 20261217T234338Z predates the last three commits but its open items are unchanged.

Open: Hazard Suits (design says one FE-powered suit per hazard, no numbers; needs armour models/textures, so a design pass first), End-edge realm for Void, Horologe/Stillglass/Return Kit counters, full-pack boot, GregTech decision.

## Development checkpoint (2026-12-17): Arcane Dynamo, mod triage

HEAD cccb277 on `task/mod-research-index` (pushed). Since the previous checkpoint: ENG-003 Arcane Dynamo (Source to FE, reflective Ars bridge) verified in a reduced Ars Nouveau 5.14.0 boot (Source Jar drained, energy reached the 360000 cap); Botania mana is receive-only so it is unsupported. Textures reviewed enlarged (Dynamo redrawn, Grapple Coil stray pixels removed). Mod triage: Twilight Spellbooks removed (AD-047, client class on server), Reliquified Twilight Forest removed (AD-048, missing Relics class), Alshanex Familiars boots with Familiars Lib 2.0 (kept), GregTech 7.0.2 fails on a dedicated server with LDLib2 2.2.50, 1.0.35.a and 1.0.41 (evidence update 29; kept in manifest because UNIT-001 names it, owner-level decision to drop). Verification: unit suite 202/0, headless GameTests 94/94.

Unverified: real Curios belt and keybinds, client rendering, recipes crafted in game, Flux Networks charging Curios, full-pack boot with Apotheosis and parked mods. release.json stays promotable:false.

Next: GregTech decision (try GTCEu 1.4.x or drop with an AD entry); Corruption/Temporal/Void hazard meters and Hazard Suits (agent defaults, log as AD); full-pack boot when memory allows; remaining ITM-001 items needing external mods.

## Development checkpoint (2026-12-17): hazards, powered gadget tests, realm ids

HEAD 4a5fd64 on `task/mod-research-index` (pushed). Since "utility gadget set": Thermal Regulator and five hazard meters (Heat, Cold, Sound, Pressure, Darkness; AD-043..045 agent defaults), powered GameTests for every utility gadget except real Curios/keybind use (cell override seam), toggle drain and Heat damage tests, waystone menu realm filter test (TRV-008), and a realm-detection fix found by reading dimension ids from the pinned jars (the_bumblezone and astral_dimension were never detected; DivineRPG dimensions mapped to Divine Twilight). Verification: unit suite 200/0, headless GameTests 93/93.

Unverified: real Curios belt slots and the Z/X/C/V keybinds, client rendering, recipes crafted in game, Balm registration of the waystone filter, realm detection against live dimensions. Unbuilt: Corruption, Temporal drift and Void meters, Hazard Suits, remaining ITM-001 items (all need external mods), ENG-003 (needs Ars/Botania API lookup), CAP-009 (needs a design number). The mod conflicts and the full Apotheosis boot are unchanged.

Next: Hazard Suits and the three remaining meters (agent defaults, log as AD); ENG-003 after an API lookup; ITM-001 items with external deps; full-pack boot when memory allows.

## Development checkpoint (2026-12-17): utility gadget set complete except Thermal Regulator

HEAD 7197ed2 on `task/mod-research-index` (pushed). Since "utility gadgets": belt hotkeys (BeltGadgetPayload, Z/X/C/V, client keybinds), BeltGadget interface, Grapple Coil, Survey Scanner, Gravity Snare, Void Tether (VoidTetherRules, worn flag via GadgetSync), toggle infrastructure (ToggleGadgetItem, ToggleGadgets, ToggleBits) with Grav Anchor, Pressure Seal, Echo Damper, Medi-Beam, plus placeholder vanilla-item recipes for all 13 built utility gadgets. Verification: unit suite 194/0, headless GameTests 81/81 (recipe log: only the five known mod-dependent cdg recipes fail to parse in the GameTest env).

Unverified: all powered gadget use, belt keybinds and slot lookup (need client and Curios), toggle per-second drain, void tether teleport, real recipes crafted, client rendering. Thermal Regulator not built (needs hazard meters / Hazard Suits). The 5 mod-conflict items and full Apotheosis boot are unchanged.

Next: Hazard Suits and meters then Thermal Regulator; Codex Lens, Blueprint Table, Field Lab, Dragon Bond Whistle, Survey Drone, Colony Ledger (ITM-001); CAP-009/CAP-014; ENG-003 Arcane Dynamo needs Ars Nouveau/Botania API lookup; full-pack boot when memory allows.

## Development checkpoint (2026-12-17): utility gadgets

HEAD 20da0bf on `task/mod-research-index` (pushed). Added since "pack items and gems": Resonance Tuner and gem strength rule, AD-041 (Thai's Delight removed) and AD-042 (Productive Trees removed), then GAD-006 utility gadgets: pure `UtilityGadget` FE/Heat table (14 gadgets), `GadgetState.useUtility`, `ChargePool`, `CdgGameplayEvents.fireUtility`, and held items Cleanse Injector, Repulsor Pulse, Stim Projector, Disruptor, Blink Module with placeholder vanilla recipes. Verification: unit suite 181/0, headless GameTests 73/73.

Unverified: powered use of every gadget (GameTests cover refusals and the pure effect helpers only), client rendering, recipes crafted in game, the BrandonsCore/DE multiblock ERROR text (full-pack boots killed by host low-memory protection; not restarted), a full boot with Apotheosis, GregTech/GregLink/Twilight Spellbooks/Reliquified TF.

Next: belt activation input (keybind or Curios use) for utility gadgets; remaining 9 gadgets (Medi-Beam, Grav Anchor, Gravity Snare, Grapple Coil, Thermal Regulator, Pressure Seal, Echo Damper, Void Tether, Survey Scanner); remaining ITM-001 items (Codex Lens, Hazard Suits, Blueprint Table, Field Lab, Whistle, Drone, Ledger); full-pack boot when memory allows.

## Development checkpoint (2026-12-17): pack items and gems

HEAD a3f8f76 on `task/mod-research-index` (pushed). Added since the previous checkpoint: Draconic anvil recipe (AD-038), placeholder textures, assisted-boss damage test, 16 realm gems (GEM-002 partial), Chrono Anchor (AD-039), Expedition Beacon, Seismic Charge (ITM-001 partial). Verification: unit suite 165/0, headless GameTests 67/67. A repeat full-pack boot to read the BrandonsCore/Draconic Evolution multiblock ERROR text was killed by host low-memory protection and has not been rerun; cause unresolved (evidence update 21).

Unverified: all client rendering, real deaths for the beacon, hour-long Chrono expiry, ore scan contents, recipes for new blocks and items (Chrono Anchor, Beacon, Seismic Charge have none).

Next: recipes for the new items; Codex Lens / Resonance Tuner / Field Lab; gem elements (Physical-family realms need an owner or default mapping); era gating of the Draconic recipe; rerun the full-pack boot when memory allows.

## Development checkpoint (2026-12-17): anvils, charter, provenance, boss loot

HEAD a23dfc5 on `task/mod-research-index` (pushed). Added: Binding Charter + Occultism ritual (ANV-002, AD-037), anvil binding gate, Reinforced/Arcane/Primordial anvil blocks with tier menus and recipes (ANV-001), Primordial Alloy placeholder, provenance stamping/tooltip (PVP-010), assisted-boss loot halving with empty progression/trophy tags (BOS-001), waystone-menu realm hiding (TRV-008, untested). Verification: unit suite 156/0 (before anvil blocks), headless GameTests 62/62, reduced-server boots for ritual and anvil recipes parse. Unverified: client rendering (anvils use vanilla model, no textures for new items), real Enhanced Anvil block, waystone menu filter, boss trophy/progression tags.

Next: Draconic anvil recipe gating; realm gems (unblocks the charter ritual); Custom Machinery Replicator tagging; BOS-001 summon-point/warnings; textures for new items; BrandonsCore/early-config ERROR follow-ups.

## Development checkpoint (2026-12-17): full pack boots and answers commands

Without Distant Horizons on the server (AD-035, manifest side=client) the ~1,114-jar pack reaches `Done` in ~220 s (about 22 min wall time including mod loading), `cdg era` commands work, and the server stops gracefully (9G heap, 24 GB host). Remaining: triage the ~1,230 non-fatal ERROR lines (loot/recipe parse for absent items, Sable 131, BrandonsCore multiblock 51), then the adapters (PVP-007/010, BOS-001/002, DRA-001, TRV-008) and ANV-002/ENC-003 (now unblocked: they need data from this boot).

## Development checkpoint (2026-12-17): full pack reaches Done

The ~1,114-jar pack booted to `Done (231.397s)` on the disposable server after AD-032 (IDAS), AD-033 (Vertical Slabs Compat, duplicate `minecraft:empty` loot table) and AD-034 (Delightful Creators, invalid generated Create recipes). Found with a loopback JDWP debugger on the idle/stopped server. Still open: confirm `cdg era get` in the full pack (reply not captured; graceful stop timed out), triage ~1,200 non-fatal ERROR lines (mostly loot tables for absent mods), then the adapters (PVP-007/010, BOS-001/002, DRA-001, TRV-008) and ANV-002/ENC-003, which needed this boot.

## Development checkpoint (2026-12-17): first full-pack boots

Owner-requested. IDAS removed (AD-032; it hard-requires Supplementaries). Full pack now loads all mods and no longer shows the Create sequenced-assembly crash, but fails at datapack reload with a duplicate `minecraft:empty` loot table registry key (source unidentified; see `docs/evidence/boot-triage-20261216.md` update 15). Full pack has still not printed `Done`. Next: find the duplicate-key injector, then re-boot.

## Development checkpoint (2026-12-17): pure domain models batch

Added tested pure-Java models, none wired to game events yet: `PhysicsScale` (UNIT-003), `BossScaling` (BOS-002, AD-030), `AssistedMode` (BOS-001, AD-031), `ProspectorDraught` (DRA-001), `RealmDiscovery` (TRV-008), `JetpackHeat` (PVP-007, AD-026), `ItemProvenance` (PVP-010). Verified: `gradlew --offline test`, 150 tests, 0 failures. Wired and GameTest-verified: combat-log body (PVP-002, 52/52 GameTests). Boot work: Create crash culprit Abnormals Delight (AD-027), Small Ships removed (AD-028), Supplementaries removed for DivineRPG (AD-029); full-pack boot still unverified (needs 7G/900 s, blocked by the memory reaper unless the owner asks). Next: adapters for the models above (each needs a GameTest), full-pack boot, ANV-002 and ENC-003 after generated configs exist.

## Finding (2026-12-17): jetpack adapter hooks (PVP-007)

Inspected `IronJetpacks-1.21.1-8.0.12.jar` and `create_jetpack-forge-5.2.1.jar`: neither exposes an event or API for thrust or fuel (each has only a `JetpackItem` class; thrust is driven client-side by key packets). A server adapter for `JetpackHeat` would have to infer flight from armor-slot item ids plus airborne upward motion, and cancel it by damping motion. That is a heuristic that cannot be verified without a real client, so it is not built; `JetpackHeat` stays a tested model. PVP-010 (provenance tags) likewise needs the replication/synthesis recipe sources, which are not identified in the pack yet.

## Development checkpoint (2026-12-17): combat-log body entity (PVP-002)

Added `entity/CombatLogBody` (non-moving humanoid stand-in holding a copy of the owner's 41 slots, self-expiring), `CombatLogEntities`, `CombatLogPunished` (SavedData: owners whose body was killed, inventory cleared on next login), client-only `CombatLogClient` renderer, and wiring in `CdgGameplayEvents.onLogout/onLogin` using `CombatLogBodies`. Verified: `runGameTestServer` via `run_headless.py`, exit 0, 41 s, **52 of 52 GameTests passed** (3 new: killed body drops items and flags owner; locked logout leaves one body and login removes it; unlocked logout leaves none). NOT verified: client rendering, restart persistence of a standing body, bodies in unloaded chunks (they only expire when loaded), real multiplayer.

## Development checkpoint (2026-12-16): jetpack heat and provenance models (PVP-007, PVP-010, partial)

Added pure-Java `JetpackHeat` (AD-026) and `ItemProvenance` in `combat/` with unit tests. Verified: `gradlew --offline test`, BUILD SUCCESSFUL, 135 tests, 0 failures. Adapters (jetpack thrust hook, item tagging on replication/synthesis recipes) not built; runtime unverified. Next: PVP-002 body entity adapter + GameTest, ANV-002, ENC-003, then the Create sequenced-assembly crash (needs a full 7G boot).

## Development checkpoint (2026-12-16): combat-log body model (PVP-002, partial)

Added pure-Java `CombatLogBodies` (`combat/`) with 8 tests: a combat-locked logout leaves a body for 15 s, a kill drops items, expiry and re-login outcomes. Verified: `gradlew --offline test`, BUILD SUCCESSFUL, 126 tests, 0 failures. NOT built: the in-world body entity, item transfer and event wiring (needs a GameTest); runtime unverified. Boot work: see `docs/evidence/boot-triage-20261216.md` (full pack still does not reach `Done`; Create sequenced-assembly crash OPEN).

## Development checkpoint (2026-12-16): travel cost model

Added pure-Java `WaystoneTravelRules` (TRV-002/003) in `companion/src/main/java/org/epochsofgenesis/travel/` with `WaystoneTravelRulesTest` (6 tests). Verified: `gradlew --offline test` from the activated toolchain, BUILD SUCCESSFUL, 7 tests, 0 failures. Static/unit only; no Minecraft runtime. XP per block (0.05) is an unspecified agent default, not owner-approved; pending a balance decision. Not yet wired to a NeoForge adapter or `cdg-server.toml` (PKG-011). Always run Gradle after `. .\tools\toolchain\activate.ps1 -PythonTag eog-py31317`; otherwise it writes to the global `~/.gradle`. Also added pure `CombatLock` (TRV-006: 15 s lock, >64-block and dimension-change teleports blocked, 8-block mobility blinks with 3 s shared cooldown) with 6 tests; `gradlew --offline test` now 13 tests, 0 failures. Added `CdgServerConfig` (ModConfigSpec, `config/cdg-server.toml`, defaults taken from the domain records) registered in `CdgCore`; compile-verified only (unit-test classpath has no NeoForge by design, so loading it is unverified until runtime is authorized; the PKG-011 reload acceptance check is not run). Added pure `CombatCaps` (CAP-002..007: 10M damage clamp, 50% Protection, Armour Ceiling tiers 60/75/90%, 96% block without Nullifier, 200 max health, 20%/s heal budget) with 7 tests; full suite 20 tests, 0 failures. Caps are now in `CdgServerConfig` (`[caps]`, compile-verified) and `CdgGameplayEvents` now wires damage clamp (CAP-002), the combat lock (TRV-006: player/boss damage, teleport and dimension-travel cancel) and logout cleanup; compile-verified only, event timing/config-load order and cancel behavior unverified. Heal budget (CAP-007) added as pure `HealBudget` (4 tests; suite now 24 tests, 0 failures) and hooked to `LivingHealEvent` (compile-only). API finding (javap on neoforge-21.1.268-universal.jar): armour/Protection caps hook via `LivingDamageEvent.Pre.getContainer().addModifier(DamageContainer.Reduction.ARMOR|ENCHANTMENTS, IReductionFunction.modify(container, float))`; whether the float is a damage amount or a fraction, and the order of reductions, must be read from the NeoForge patch source or confirmed at runtime before implementing, so CAP-003/004/005 were deliberately not guessed. CAP-004 also needs per-player ceiling storage (attribute or saved data). Still not wired: CAP-003..006 clamps (Protection, armour ceiling, block limit, max health) (CAP-001 single PvE/PvP ruleset and partial-nullification stacking are unimplemented). Next: Waystones/teleport-event adapters (TRV-007), then pack index assembly (PKG-003).

## PKG-003 pinning tool (2026-12-16)

`tools/pack/pin_modrinth.py` pins manifest records to exact Modrinth files (API check: NeoForge, MC 1.21.1, size and SHA-512 equal the local JAR) and writes packwiz .pw.toml to .tmp/pins (staging, not pack/). 6 unit tests pass (	ests/agent/test_pin_modrinth.py). Trial on manifest:000001-000005: 4 pinned, 1 failed (CurseForge source, manifest:000004, needs a separate path). Pins identity/hashes only; rights, dependencies and compatibility are not established. Next: batch the Modrinth-sourced records, review failures, then move vetted pins into pack/mods and run packwiz refresh.

## Travel blocks, recipes, art (2026-12-16)

Relay Gate (AD-016, config `relay_gate`), Rift Anchor with `/cdg rift` (AD-017, config `rift_anchor`), era gate routes (`/cdg era route`, AD-015), `TravelTiers`, 15 placeholder recipes (AD-018), original item and block textures with generators in `tools/pack/` (AD-019). HEAD b325fa1 pushed; GameTests 48/48 at 320c930 (later commits are asset-only), unit tests 114 at last full run. Open: real boot (EULA), destination choice for Relay Gates, quests/scripts calling era routes, higher anvils, ENC-003 config, proficiency abilities, grade cooldown/Smithing.

## Gear: ceilings, grades, proficiency (2026-12-16)

Commits 2dd5159..: villager trades and loot clamped to era ceilings (ENC-002, `AnvilEvents`, `LootEnchantCeiling`), pure `GradeRules` and applied grades (`GradeEvents`, `cdg:grade` component: durability, weapon damage/speed, tooltip), pure `ProficiencyRules` plus `ProficiencyEvents` (hit XP, damage and attack speed; AD-014). GameTests 45/45, unit tests 110 at last full run. Open: grade cooldown modifier and Smithing level, proficiency abilities, real crafting/loot/villager runs (EULA).

## Enchanting table era ceiling (2026-12-16)

`AnvilEvents.onTableEnchant` clamps table results to `AnvilTiers.tableTier(era)`; unit 99, GameTests 41/41 (event fired directly, real table unverified). ENC-002.

## Anvil Tier I enforcement (2026-12-16)

`combat/AnvilTiers` (pure) + `events/AnvilEvents` cancel anvil results above vanilla maximums; GameTests 40/40, unit tests 98. Higher-tier anvils unbuilt.

## World era foundation (2026-12-16)

`progression/EraRules` (3 unit tests, 93 total), `EraData` (SavedData `cdg_era`), `EraCommand` (`/cdg era get|set`), Waystones adapter refuses cross-dimension jumps before Era III; GameTests 39/39. AD-013. The gates that advance the era (RTE-001) are unbuilt.

## Waystone Capacitor (2026-12-16)

`block/CapacitorBlocks`, `WaystoneCapacitorBlock`, `WaystoneCapacitorBlockEntity` (1 MFE, block energy capability), `WaystoneTravelRequirement` now draws FE; resources: blockstate, block/item model (placeholder texture), loot table, pickaxe tag, lang. GameTests 38/38. AD-012.

## Waystones adapter (2026-12-16)

`travel/WaystonesAdapter` (registered at common setup when Waystones is loaded) and `travel/WaystoneTravelRequirement` price jumps with `WaystoneTravelRules`; Waystones and Balm are now `compileOnly` too. GameTest `waystoneJumpsCostXpAndStartACooldown` fires a real Balm `Pre` event on `java.lang.reflect.Proxy` stubs (36/36). Open: real waystone blocks and teleports, FE capacitor (TRV-003), Era III gate, the XP rate decision.

## Anchored enchantment (2026-12-16)

`anchoredTick` (called once a second with the speed cap) plus `UniqueEnchantRules.anchoredResistance`; 90 unit tests, 35/35 GameTests. Realmbound, Cartographer's and Oathkeeper remain (realm, ore-marking and claim systems).

## Unique enchantments Resonant and Phoenix Bond (2026-12-16)

`data/cdg/enchantment/{resonant,phoenix_bond}.json`, `combat/UniqueEnchantRules` (2 unit tests, 89 total), hooks in `CdgGameplayEvents` (Resonant in `onIncomingDamage`, Phoenix Bond in `onLethal`), `EnergyDraw.fill`; GameTests 34/34. Remaining unique enchantments need realm, claim and ore-marking systems.

## Enchantment level caps (2026-12-16)

33 vanilla enchantment overrides under `data/minecraft/enchantment/` per AD-009; GameTest `enchantmentLevelCapsFollowTheTable` (32/32). Handoff refreshed at `.cache/agent/context-handoffs/20261216T060802Z-21efa23e5f78444387eedb5409358d10.json`.

## Speed ceilings (2026-12-16)

`combat/SpeedCaps` (3 unit tests, 87 total) plus `CdgGameplayEvents.capSpeed` and config `[speed]`; GameTest `movementAndFlightSpeedAreCapped` (31/31). Gliding and velocity-based speed are open.

## Gadget firing penalty (2026-12-16)

GAD-008: `cdg_gadget_penalty_until` set when a gadget spends FE; outgoing player damage x0.85 for 3 s in `onIncomingDamage`; GameTest 30/30. GameTest lesson: a naturally spawned zombie can carry random armour, so compare relative damage or use an unarmoured mock player as the target.

## Wind charges share the mobility cooldown in combat (2026-12-16)

`onWindChargeLaunch` (EntityJoinLevelEvent) for PVP-005; GameTest `windChargesShareTheMobilityCooldownOnlyInCombat` (29/29). Mod dashes are an open integration point; the refused charge item is not refunded.

## Mace smash vs full netherite (2026-12-16)

GameTest `aFullMaceSmashKillsAnEquallyGearedPlayerWithoutGadgets` (28/28) is partial PVP-003 evidence only; Protection-enchanted armour under the 60% ceiling is the likely hard case and is untested.

## EMP Charge and axe drain (2026-12-16)

`events/GadgetCounters` and `item/EmpChargeItem` implement GAD-007 minus the Disruptor; 27/27 GameTests. GameTest lesson: tests run side by side in one world with test areas a few blocks apart, so radius-based tests must move their players to an unused height (the first EMP run hit another test's player).

## Lifeline cooldown survives respawn (2026-12-16)

`onClone` copies `cdg_lifeline_ready_at` and `cdg_immune_until`; GameTest `lifelineCooldownSurvivesRespawn` (25/25) fires the clone handler directly. A real death-and-respawn through the server is still untested. The earlier note that respawn persistence was open for these keys is now closed for the handler only.

## Phoenix Coil and Continuity Anchor (2026-12-16)

`onLethal` now enforces all three Lifelines: FE draw from worn cells, cooldown stamp `cdg_lifeline_ready_at`, Continuity immunity window `cdg_immune_until` checked in the damage handler. 24/24 GameTests. Open: cooldown/immunity keys across respawn (player data is copied only for the PvP key today), Resistance level default V.

## Gadget FE draw (2026-12-16)

`item/GadgetCells` (Gadget Cell, 2 GFE, `cdg:energy` component, item EnergyStorage capability), `events/EnergyDraw`, and `GadgetState.onHit(..., availableFe)` implement AD-007 (all or nothing). 84 unit tests, 21/21 GameTests. GameTests stand in for the Curios belt with `CdgGameplayEvents.setCellsForTests`.

## Evoker loot and a lang-file repair (2026-12-16)

`data/minecraft/loot_table/entities/evoker.json` (vanilla table from the 1.21.1 server jar, Totem swapped for `cdg:cracked_lifeline`); GameTest `evokerDropsCrackedLifelineNotTotem`: 19/19 pass. **Repair:** commit `4b56020` shipped an empty `assets/cdg/lang/en_us.json` because an earlier script opened the file for writing before reading it (truncating it); the file is rewritten with all 9 entries. Lesson: read first, then write, and check committed file sizes.

## Lifeline Charm (2026-12-16)

`combat/LifelineRules` (5 unit tests, 82 total) models LIF-002 tiers; `onLethal` in `CdgGameplayEvents` cancels one lethal hit for a worn Charm (GameTest `lifelineCharmPreventsExactlyOneDeath`, 18/18). LIF-001 (remove the Totem of Undying; Cracked Lifeline from Evokers) is KubeJS/LootJS work, not started.

## Curios belt wiring (2026-12-16)

Slots `cdg:gadget_belt` (4) and `cdg:lifeline` (1) defined as datapack JSON, item tag `curios:gadget_belt`, `CuriosBelt` reads them, `GadgetSync.apply` is the testable tier logic. Curios is compile-only and declared as an optional dependency (the pack pins it); a required dependency or runtime Curios breaks the GameTest server because mock players cannot receive `curios:sync_data`. **Runtime-unverified:** slot sizes, validators and belt reading wait for a real pack boot (EULA). The Gradle cache needed one online resolve for `maven.modrinth:curios:8lywiRts`.

## Defence gadget items (2026-12-16)

`item/GadgetItems` registers 7 items in namespace `cdg` (via the `cdg_core` mod bus); `events/GadgetSync` derives the tier keys once per second from the inventory (strongest per kind). `lang/en_us.json` added. GameTest `carriedGadgetsSetTiersAndOnlyTheStrongestCounts`: 17/17 pass. Pending: item models/textures (texture workflow), recipes, Era gating, Curios belt slots (GAD-001), FE battery draw and Heat.

## Ward trigger (2026-12-16)

`maceFallBonus` in `CdgGameplayEvents` computes the vanilla mace fall bonus for player attackers and feeds `GadgetState`; GameTest `wardHalvesOnlyTheMaceFallBonus` passes (16/16). A Python edit once truncated `CdgRuntimeGameTests.java` (invalid newline argument); restored from HEAD, no work lost.

## Gadget layers hooked into the damage event (2026-12-16)

`CdgGameplayEvents.applyGadgetLayers` runs `GadgetState` (Nullifier, Dampener, Ward) from player persistent data before the reduction modifiers. New GameTest `gadgetLayersRunBeforeArmour`: 15/15 headless pass. The first draft assumed a flat 60% armour result; the vanilla formula gave 16% at that damage, so the expectation was corrected to 201.6 (code was right). Not built: gadget items that set the tiers, FE draw, Ward trigger (mace fall bonus), Heat display.

## Relay Gate and Rift Anchor rules (2026-12-16)

`travel/RelayGateRules.java` and `travel/RiftAnchorRules.java` (pure, 5 unit tests, 77 total pass) model TRV-004 and TRV-005. The Relay Gate FE per block (default 2) is a proposed value because the spec delegates it to Mekanism's config. Gate blocks, the Federation Relay, the Rift Anchor item, Flux Networks draw and era gating are unbuilt.

## Production-style start reached the EULA gate (2026-12-16)

NeoForge 21.1.268 server (`tools/toolchain/lock.json` now pins the installer) with the pack minus 6 set-aside jars started to Mojang's EULA prompt with 0 FATAL (stopped by the agent, `eula=false` untouched). Owner decisions listed in `docs/evidence/pack-load-2026-12-16.md`: two missing libraries (Kaleidoscope End, Quality API), Biomancy vs NERB, Bits 'n' Bobs vs TFMG 1.2.0, Malfu Combat Animation invalid version, Structory: Towers file. Beyond this point only the owner accepting the EULA unlocks further evidence (mod construction, registries, world load, mixins like Lithium's).

## Loader check down to 2 libraries (2026-12-16)

AD-006: Create: Chemistry 1.2.0 (1.3.0 needs NeoForge at most 21.1.248; 248 breaks 57 other mods, measured) and War 'n Nobility 1.1.5 (1.2.1 needs fyrdnfealty). The loader now reports only kaleidoscope_lib (Kaleidoscope End) and silver_lib (Quality API) missing, plus the Structory: Towers file with no mod descriptor. Next: source those two libraries (CurseForge) or pick alternatives for Kaleidoscope End and Quality API; decide Structory: Towers placement (datapack variant exists); then rerun the loop and, once the loader passes, let the GameTest server initialise the mods.

## Full-pack loader check (2026-12-16)

First whole-pack runtime evidence: the GameTest server loaded the installed set and the NeoForge loader refused it (pre-loading only). Fixed by AD-005 (MineColonies 1.1.1445, FTB Teams 2101.1.12, FTB Quests 2101.1.41, 8 library pins via `tools/pack/pin_dependency.py`). Four unmet dependencies and one invalid file remain: fyrdnfealty (War 'n Nobility 1.2.1), kaleidoscope_lib, silver_lib (sources unknown, not on Modrinth), Create Chemistry's NeoForge cap 21.1.248 vs pack 21.1.268 (owner decision), and Structory: Towers 1.0.17 (no mod descriptor; datapack variant exists). Earlier 'dependency audit clean' claims are corrected in the evidence. The 25 s loop to repeat: `EOG_HEADLESS_STAGE=full1 EOG_HEADLESS_HEAP=8g` GameTest server plus `tools/pack/load_report.py <log>`; the full1 mods folder is a disposable copy of the installed server mods.

## Arrival shield model (2026-12-16)

`combat/ArrivalShield.java` (pure, 8 unit tests, 72 total pass) models SHD-001 state. Agent interpretation: login is always shielded; the 15 s combat exception applies only to respawn and dimension change, as the spec words it. The physical effects (immunity, no hitbox, no physics, mob ignore, pickup block) and the player-input hooks are not built.

## Control effect fading (2026-12-16)

`combat/ControlFade.java` (pure, 7 unit tests, 64 total pass) models PVP-008: first control effect full, next half, then 4 s immunity. Agent interpretations: immunity starts when the halved effect ends; a chain is forgotten when no effect has been active for 4 s; one chain per entity across root, freeze and stun. Not built: the MobEffect hook and the list of which pack effects count as control (mod effect ids are not catalogued).

## Gliding exposure (2026-12-16)

`combat/ExposureRules.java` with the `[exposure] glidingProjectileBonus` config (default 0.25) is applied in `onIncomingDamage` before the clamp (PVP-006). 57 unit tests and 14 GameTests pass. Next pure-logic candidates: PVP-008 control-effect fading, PVP-005 wind-charge sharing of the mobility cooldown, PVP-007 jetpack overheat (needs the jetpack mod).

## PvP opt-in (2026-12-16)

`combat/PvpPolicy.java` plus a hook in `CdgGameplayEvents.onIncomingDamage` cancel player-versus-player damage unless both players have PvP on (`cdg_pvp_opt_in` in persistent data, copied on respawn). 54 unit tests and 13 GameTests pass. Priority order chosen by the agent: team protection, then arena (PvP on), then claimed-land safety, then flags. Not built: the PvP Flag item/toggle, FTB Teams/Chunks and Arena Core facts, PVP-002 combat-log body.

## Gadget loadout rules (2026-12-16)

`combat/GadgetLoadout.java` (pure, 8 unit tests, 49 total pass) enforces the belt limits (4 slots, 5 Artificer, max 3 defence gadgets) and the no-stacking selection (GAD-001, GAD-003). Remaining for the gadget system: Curios slot types and items, FE draw, per-gadget readiness feeding `GadgetLoadout.active`, persistence, the NeoForge hook calling `GadgetState` before armour, Purifier Coil and Thermal Veil.

## Gadget state model (2026-12-16)

`combat/GadgetState.java` (pure, 6 unit tests, 41 total pass) holds per-player Heat (limit 100, vents 5/s, 8 s shutdown), the Nullifier per-minute budget window and the Ward's 30 s recharge around `DamageLayers`, tick-based and deterministic. Interpretations (agent, not owner-approved): Heat keeps venting during shutdown; the hit that fills the meter is still defended; the budget window starts at the first spend and lasts 60 s. GAD-003 (no stacking), GAD-001 slots, FE draw, items, persistence and the NeoForge hook remain unbuilt.

## Damage layers model (2026-12-16)

`combat/DamageLayers.java` (pure, 8 unit tests, 35 total pass) models Kinetic Ward, Aegis Nullifier and Kinetic Dampener with FE and Heat costs, and reproduces the DMG-002 worked example including the 24/96 endings via `CombatCaps`. Interpretation recorded: the Nullifier cancels up to its remaining per-minute budget of points (partial, as the example needs); costs use the spec numbers as code constants that must move to validated config with the gadget content. Not built: the NeoForge hook that runs these layers before armour, per-player budgets/recharge/Heat state, mace fall-bonus detection, the gadget items.

## Non-Modrinth licence pass (2026-12-16)

`tools/pack/rights_jar_license.py` recorded self-declared JAR licences for 92 CurseForge/direct pins; 35 are All Rights Reserved (installer-only delivery, no grant). See `docs/evidence/rights-nonmodrinth-2026-12-16.md`. Owner/legal decision on ARR mods remains open.

## War 'n Nobility pinned (2026-12-16)

AD-004 pinned MineColonies: War 'n Nobility 1.2.1 (newest upload; manifest 1.1.0 has no candidate). 1,375 of 1,378 pinned. Remaining unpinned: Decorative Blocks (only a 1.20.4 original; the 1.21.1 candidate is the Reborn fork), Insignis Nouveau (1.20.1 Forge only), Ranged Pumps (not 1.21.1).

## Real mods in GameTests (2026-12-16)

`companion/build.gradle` now adds Balm 21.0.68 and Waystones 21.1.48 as `runtimeOnly` from Modrinth Maven (same files as the pack pins), so GameTests run with the real mods; the 12 tests still pass. Waystones' native `warpRequirements` DSL is recorded in `docs/evidence/waystones-config-schema-2026-12-16.md`; no pack config was written because its cooldown syntax is unverified. TRV-003 needs a Capacitor block and an Era III state that do not exist.

## CAP-001 parity (2026-12-16)

Reduction ceilings now cover all living entities (12 headless GameTests pass; evidence file, fifth run). Mob defences are therefore capped at the base 60%; revisit if boss design needs higher mob armour. Next: Waystones adapter (TRV-002/003), then the owner gates (EULA, four unpinned mods).

## Pins 1,374 of 1,378 (2026-12-16)

AD-003 pinned MineColonies 1.1.1269-1.21.1 (the exact manifest release; 77 MB, hash verified with a 128 MiB cap via `pin_direct.fetch_sha256(limit=...)`) and FTB Library 2101.1.41 (newest in the recorded 2101.1.x line, an agent default). Four manifest mods stay unpinned because every candidate would be a substitution: Decorative Blocks (original has only a 1.20.4 file; the 1.21.1 candidate is the separate Reborn fork), Insignis Nouveau (only a 1.20.1 Forge file), Ranged Pumps (the Modrinth file is not 1.21.1), MineColonies: War 'n Nobility (manifest 1.1.0; candidates 1.1.5 and 1.2.1). These need an owner choice or a sourced 1.21.1 file. The pins from before the installer runs are unchanged: the two installer runs used 1,372 pins; these two are not yet installed. The dragon-victory hook cannot be built yet: realm dragons, summon altars and the victory ledger are Era IV design items (DI-0068 and others) that are not implemented.

## Server installer verified (2026-12-16)

The staged server ZIP's installer ran in a disposable folder: 148 s, 1,140 mods downloaded and hash-verified by packwiz-installer, 232 client-only mods skipped, 0 failures, `cdg_core` included (evidence: `docs/evidence/installer-server-2026-12-16.md`). This also confirms the installer flags (`--bootstrap-no-update --bootstrap-main-jar -g -s server`). `build_release.py` pending/blocker lists updated. The client path also ran: 1,372 downloaded, 0 skipped or failed, 288 s. The next step is a dedicated-server boot with `.tmp/install-server`, which needs `eula.txt` accepted by the owner (not done), then a client install and boot. Also possible without the EULA: a bounded server start that stops at the EULA prompt proves nothing beyond that, so skip it.

## 10 headless GameTests pass (2026-12-16)

Added teleport/dimension lock, mobility cooldown, max-health cap and Protection cap tests (evidence file, third run). Ledger rows TRV-006, CAP-003, CAP-006 updated with their exact limits. Lesson: when writing ledger text through Python, always use `csv.writer` (commas in status text broke two rows earlier and were fixed in 845e436). Next: lock expiry after 15 s with a ticked world, real pearl/portal sources, the installer in a disposable folder (needs network, bounded), then ask about the EULA for a dedicated-server boot with the installed pack.

## Gameplay GameTests pass (2026-12-16)

6 headless GameTests pass (`CdgRuntimeGameTests`, evidence in `docs/evidence/gametest-2026-12-16.md`): config defaults, handlers active, 1.0E7 damage clamp, 60% armour ceiling (4.0 vs vanilla 2.8), heal budget, combat lock start. Ledger rows CAP-002/003(004)/007, TRV-006 updated honestly. Test-environment facts learned: 60-tick spawn invulnerability, `generic` bypasses armour, GameTest server PvP off, `makeMockServerPlayerInLevel` is deprecated-for-removal. Next runtime targets: teleport and dimension cancellation under lock, mobility cooldown, max-health cap with a ticked player, Protection enchantment cap, then the installer in a disposable folder.

## First runtime evidence (2026-12-16)

Under OD-013 a headless GameTest server ran (see `docs/evidence/gametest-2026-12-16.md`): `cdg_core` loaded, `config/cdg-server.toml` was generated with defaults, and 2 GameTests passed (config defaults match the domain records; gameplay handlers active after server start). 24 s, exit 0, no cdg errors. New files: `CdgRuntimeGameTests`, `data/cdg/structure/empty.nbt`, `CdgGameplayEvents.isActive()`. Run recipe: activate the toolchain, set `EOG_HEADLESS_STAGE`, call `tools/agent/run_headless.py` WITHOUT `-I` and with an absolute gradlew path; first run needs one online dependency resolution. The dedicated server boot was NOT run because it requires accepting the Mojang EULA, which is the owner's act; ask before writing `eula.txt`. Not yet verified at runtime: damage clamp, armour/Protection caps, combat lock cancellation, heal budget, max health cap, installer, full-pack boot, client. Next: GameTests that drive a mock player through those handlers, then the installer in a disposable folder (needs network, bounded), then ask about the EULA for a server boot.

## Owner decisions received (2026-12-16)

Answers to four questions, recorded as OD-010..OD-013 in `docs/decisions/OWNER_DECISIONS.md`: (010) CurseForge-pinned mods may be fetched via the public endpoint, review later; (011) the 5 rights-held mods may ship installer-only, research-read hold stays; (012) same-day ties use the newest upload (AD-002; 3 more pins, `pack/mods` now 1,372, 6 unpinned: Decorative Blocks, Insignis Nouveau, MineColonies, FTB Library, MineColonies: War 'n Nobility, Ranged Pumps); (013) runtime testing is AUTHORIZED for a headless dedicated server and a client boot, in disposable root-local worlds with finite timeouts, bounded heap and process-tree cleanup. AGENTS.md item 3 still says runtime is prohibited; OD-013 is the later explicit owner instruction it requires. Nothing has been run yet under OD-013. Next: inspect `tools/agent/run_headless.py` and the Gradle `runServer`/`runGameTestServer` tasks, then a bounded server boot of the companion alone, then the installer on a disposable folder.

## PKG-004 side audit (2026-12-16)

`tools/pack/side_audit.py` (+1 test) compares each Modrinth pin's side with Modrinth's project client/server support and dependency graph. Result on the Modrinth pins: 0 mods pinned client-only that the project marks server-required; 111 info rows (project says client unsupported but installed on the client, consistent with PKG-004 mapping Server only to both); 10 leads where a mod installed on both sides requires a library installed client-only, so a dedicated server could fail to load unless the dependency is client-scoped in that mod's own `neoforge.mods.toml`: Chipped and Oritech need Athena; Connected Glass, Dawn of Time and Rechiseled need Fusion (Connected Textures); Create Deep Seas [BETA] needs Sodium; FancyMenu needs Melody; Simply Bows and Simply Swords need Simply Tooltips; WATERMEDIA: Binaries needs WATERMeDIA: Multimedia API. Resolve each by reading the dependent's mods.toml side field or by making the library `both`; do not change sides blindly (owner manifest sides are preserved). Not covered: CurseForge and direct pins, and any dependency absent from Modrinth metadata. Boot-level confirmation still needs runtime authorization.

**Resolved statically (same day):** read each dependent's `META-INF/neoforge.mods.toml` from the local candidate JAR (tomllib only): all 10 leads declare the library with `side = "CLIENT"` (Chipped, Oritech: athena; Connected Glass, Rechiseled: fusion required, Dawn of Time: fusion optional; Create Deep Seas: sodium; FancyMenu: melody; Simply Bows, Simply Swords: simplytooltips; WATERMEDIA: Binaries: watermedia), so a dedicated server does not need them and the manifest sides stay unchanged. This reads the local candidate's metadata, which may differ from the pinned version for the few BUILD-matched pins. Boot confirmation is still pending.

## CAP-006 implemented (2026-12-16)

`CombatCaps.maxHealthExcess` (+1 test; 27 companion tests pass) and `CdgGameplayEvents.onPlayerTick`: once per second per server player (tickCount % 20), remove the `cdg:max_health_cap` modifier, read the uncapped MAX_HEALTH, and add a transient ADD_VALUE modifier of minus the excess over the configured limit (200). Limits: a value above 200 can persist up to one second after a change; current health above the cap relies on vanilla clamping when the attribute drops (unverified); only players are covered. Runtime unverified.

## CAP-003/004 implemented (2026-12-16)

Resolved the earlier API question from the NeoForge 21.1.268 sources jar (`companion/build/moddev/artifacts/neoforge-21.1.268-sources.jar`, patched `LivingEntity.actuallyHurt`): `DamageContainer.setReduction(type, amount)` runs each registered `IReductionFunction.modify(container, reductionIn)` where `reductionIn` is damage points, then subtracts the result; order is ARMOR, MOB_EFFECTS (inside getDamageAfterMagicAbsorb), ENCHANTMENTS, then ABSORPTION; `container.getNewDamage()` at call time is the damage entering that stage. Added `CombatCaps.capArmourReduction` and `capEnchantmentReduction` (+2 tests; 26 companion tests pass) and `addReductionCaps` in `CdgGameplayEvents`, registered from `LivingIncomingDamageEvent` for server players only (mobs are not capped). Ceiling is relative to the damage after the 10M clamp. Armour Ceiling tier is read from the player's persistent data key `cdg_armour_ceiling` (0 base 60%, 1 realm dragon 75%, 2 Primordial 90%) and copied in `PlayerEvent.Clone`; nothing raises it yet (needs the dragon-victory detection) and whether persistent data survives death as expected is unverified. CAP-005 (96% without Nullifier) holds structurally while ceilings are at most 90% and no Nullifier exists; CAP-006 (max health 200) and CAP-001 remain open. Runtime unverified; compile and unit only.

## Companion jar in release ZIPs (2026-12-16)

`companion/build.gradle` now builds byte-reproducible jars (identical SHA-256 across two clean builds: `119ea135...ba0e`); `neoforge.mods.toml` description updated (was 'no gameplay content'). `build_release.py --companion-jar companion/build/libs/<jar>` embeds it as `mods/<jar>` in both ZIPs and records its hash in release.json; staged build: client.zip and server.zip about 21.9 KB each. The README inside the ZIPs states that only the project's own MIT-licensed cdg_core is bundled. Unit tests: 24 companion tests and 5 build_release tests pass. Still unverified: whether the jar loads in NeoForge (runtime prohibited), the installer, and that mods/ merging with the installer's output behaves as expected.

## PKG-007/008 staged release builder (2026-12-16)

`tools/pack/build_release.py` (+4 tests) writes `.tmp/release/{client.zip,server.zip,release.json}` (never `releases/latest`; refuses it). Each ZIP (~1.7 KB) holds install.sh, install.ps1 and README.txt: the scripts download the pinned packwiz bootstrap and installer from `tools/toolchain/lock.json`, verify SHA-256, then run `java -jar bootstrap --bootstrap-no-update --bootstrap-main-jar installer -g -s <client|server> <raw.githubusercontent.com/HZK47/Epoch-of-Genesis/<commit>/pack/pack.toml>`, so mods are fetched and hash-checked at install time and none are bundled. Builds are byte-reproducible for a commit (verified by building twice and comparing). The repository uses SHA-256 git object ids (64 hex); raw.githubusercontent.com serves pack.toml at such a commit id (HTTP 200 for a pushed commit), so the build must run on a pushed commit. release.json marks `promotable: false` with blockers: runtime validation not run, rights decisions open, 9 unpinned mods. Unverified: the installer flags (`--bootstrap-no-update`, `--bootstrap-main-jar`, `-g`, `-s`) are from packwiz documentation memory and the scripts have never been executed; companion `cdg_core` jar and configs are not yet part of the pack; no `releases/latest` content, no tag. Ledger: PKG-007/008 rows updated.

## PKG-003 direct upstream pins (2026-12-16)

`tools/pack/pin_direct.py` (+4 tests) pins records hosted on allowlisted upstream hosts (maven.ftb.dev, ldtteam.jfrog.io, maven.blamejared.com, maven.tamaized.com, maven.commoble.net, GitHub releases/raw, and others in `SOURCE_HOSTS`): downloads the URL (64 MiB cap; redirects only to allowlisted hosts, GitHub asset hosts, forgecdn, jfrog and storage.googleapis.com) and pins only if SHA-256 equals the local candidate; several candidates are resolved by version equal to the manifest build, else reported. 25 pinned with direct URLs and sha256 and no `[update]` section, so packwiz cannot auto-update them: FTB Chunks/Teams/Quests/Ultimine/Essentials/Ranks/XMod Compat/Filter System, BlockUI, Domum Ornamentum, Multi-Piston, Structurize, Trade Post, Voyager, Ars Elemental, Catalogue, Configured, Twilight Forest, MrCrayfish Furniture Refurbished, Framework, More Red, StarbuncleMania, Pocket Storage, Mining Gadgets, GregLink. Some MineColonies-family files are `snapshot` builds as recorded in the manifest. `pack/mods` has 1,369 pins; all URLs live; matrix 1,369 rows (790 ok, 574 review, 5 hold; direct pins are review because no provider API reports their licence). Nine manifest records remain unpinned: Decorative Blocks and Insignis Nouveau (the owner-flagged originals; no allowed candidate), MineColonies and FTB Library (several candidates, none equal to the manifest build), MineColonies: War 'n Nobility, Trail&Tales Delight, Deeper and Darker: Spellbooks, LNE Wizards Add-On (same-day pairs) and Ranged Pumps (not 1.21.1).

## Requirements ledger update (2026-12-16)

`docs/spec/csv/requirements.csv` status for 15 rows changed from `Not started` to `In progress - <evidence and limits>` (PKG-003/005/006/007/010/011, TRV-002/003/006, CAP-002..007). None is marked Done: everything is static or unit-level, with no runtime verification. Rows not listed (including PKG-001, PKG-002, PKG-004, PKG-008, PKG-009, UNIT-*, ENG-*, MOD-*, STO-*, CAP-001) are unchanged.

## PKG-003/006 CurseForge pins (2026-12-16)

`tools/pack/pin_curseforge.py` (+4 tests): for unpinned records whose receipt source is the public CurseForge download endpoint, downloads the file (64 MiB cap, redirects only to forgecdn.net) and pins it only if its SHA-256 equals the local candidate. 64 pinned (direct URL, sha256, CurseForge project-id/file-id in `[update.curseforge]`); 1 skipped for multiple candidates. `pack/mods` has 1,344 pins; index refreshed. `verify_downloads.py` now accepts both providers and sha256/sha512: 1,344 URLs live (HTTP 200), 10-file sample hashes match. `rights_matrix.py` includes the CurseForge rows as review-required: licence and the third-party-distribution flag are NOT visible without a CurseForge API key (blocked on credentials), so whether these may be fetched by an installer through the public endpoint needs an owner decision; the pins exist but must not ship until that is settled. Matrix now 1,344 rows: 790 ok, 549 review, 5 hold. `dep_audit.py` still covers Modrinth only (CurseForge dependencies unknown; PKG-006 requires the CurseForge toolchain/first launch). Remaining unpinned manifest records (34): the 3 same-day Modrinth ties, Ranged Pumps (not 1.21.1), 1 CurseForge multi-candidate, and others without a usable receipt source.

## PKG-007 rights matrix first pass (2026-12-16)

`tools/pack/rights_matrix.py` (+2 tests) writes `docs/evidence/rights-matrix-modrinth.csv`: one row per pin with the Modrinth-reported licence, project page, side, delivery mode (direct download from cdn.modrinth.com at install time, no JAR bundled) and a review flag. Result on 1,280 pins: 790 ok (MIT, LGPL, GPL, MPL, Apache, CC0 etc.), 485 review, 5 hold. Review reasons: 308 all-rights-reserved (installer-direct download only, never bundle or redistribute), 28 custom, 11 Abnormals licence, 16+10 CC-BY-NC variants (non-commercial: confirm), others unrecognised or missing. Hold rows (Incendium Legacy, Nullscape, Structory, Structory: Towers, Terralith) come from `docs/research/artifact-rights-hold.json`, which records a precautionary pending review of creator AI-use terms for research reading of those artifacts; it is not a finding about install-time download, but needs an owner/legal decision before those mods ship. Licence strings are provider-reported, not verified against upstream repositories or JARs. CurseForge mods are not covered. Next: owner decision list from the review rows, CurseForge path, the three same-day ambiguities and Ranged Pumps.

## PKG-003/007 download check (2026-12-16)

`tools/pack/verify_downloads.py` (+2 tests): HEAD-checks every pin URL and downloads a sample, comparing SHA-512. Result on 1,280 pins: 0 rejected (all https://cdn.modrinth.com/, sha512), 0 dead URLs (all HTTP 200), 10 smallest files downloaded with 0 hash mismatches (sample is the 10 smallest, so large-file behavior is untested). This shows the pins are fetchable and exact, not that the pack boots or that rights allow redistribution: the PKG-007 rights/delivery matrix is still open (the lists keep rights holds under `.cache/mod-research`). Next: rights matrix from the existing receipts and holds, CurseForge path, the three same-day ambiguities and Ranged Pumps.

## PKG-003 fourth pass (2026-12-16)

`pin_by_build.py` now breaks same-version ties using the manifest's recorded publish date (exact-match ties only; +1 test). 8 more pinned from Modrinth metadata (Modular Routers 13.2.7, Artifacts crafting 1.1.0 [the RPG file, date 2026-03-22], Enhanced Celestials, Bad Wither No Cookie - Reloaded, Better F1 Reborn, Twilight Forest - Dungeons & Villages, It Takes a Pillage Continuation, LightLoad); `pack/mods` has 1,280 pins, 0 declared incompatibilities, same 2 acceptable-exception dependency gaps. Still ambiguous (two files published the same day, owner/engineering choice needed): Deeper and Darker: Spellbooks (ver.a vs ver.b), Trail&Tales Delight (1.2support vs 1.3support), LNE Wizards Add-On (two identical filenames). Then Ranged Pumps (not 1.21.1) and the CurseForge-sourced set.

## PKG-003/005 third pass (2026-12-16)

Added `tools/pack/pin_by_build.py` (+4 tests): for Modrinth-listed records not pinned by file identity, resolves the project from the manifest link slug and pins the single NeoForge/1.21.1 Modrinth version whose version_number equals the manifest's recorded build. Hashes come from Modrinth (provider-trusted, NOT compared to a local JAR). 15 pinned (Create 6.0.10+mc1.21.1, AE2 19.2.20, KubeJS 2101.7.2-build.381, Architectury 13.0.12, Sodium 0.8.15, Patchouli 93, Kotlin for Forge 5.13.0, CC: Tweaked 1.122.0, Advanced Peripherals 1.21.1-0.8.2a, Create: Chemistry 1.3.0, Glodium, Ars Energistique, NetherPortalFix, JEI 19.76.1.484, MezzConfig); these may differ in bytes from the local candidate JARs, so compare versions when a candidate is reconciled. `pack/mods` has 1,272 pins and the index was refreshed. Dependency audit: 0 declared incompatibilities; 2 missing required projects, both listed as acceptable exceptions in PKG-005 (Modrinth id cC0JkO8i for Ars Creo and Not Enough Glyphs; Extended Crafting for Applied Extended Crafting, same mod id as the pinned manifest entry under another page). Remaining unpinned: 11 records with ambiguous same-version files (Modular Routers, Artifacts crafting, Enhanced Celestials, Trail&Tales Delight, Deeper and Darker: Spellbooks, Bad Wither No Cookie - Reloaded, Better F1 Reborn, Twilight Forest - Dungeons & Villages, It Takes a Pillage Continuation, LNE Wizards Add-On, LightLoad), Ranged Pumps (not 1.21.1), and the CurseForge-sourced set. Not done: download test, PKG-007 rights/delivery matrix, side-flag boot checks, CurseForge dependency visibility, runtime.

## PKG-003/005 second pass (2026-12-16)

Fixed a pin-tool bug: non-BMP characters in names (emoji) were written as invalid TOML surrogate escapes in 4 files (Companion, Jade, Kiwi, Passable Foliage); now raw UTF-8 with a regression test, files regenerated and all pins parse. Added a SHA-512 fallback: records downloaded from upstream Maven are pinned only if Modrinth hosts byte-identical files. `pack/mods` now has 1,257 pins (29 added by hash). Added `tools/pack/dep_audit.py` (+2 tests): against Modrinth version metadata it reports 0 declared incompatibilities and 11 missing required projects, all of which are manifest mods that are not yet pinned: Create (62 dependents), Architectury API (48), Kotlin for Forge (13), AE2 (11), Sodium (9), Patchouli (7), KubeJS (6), Glodium, CC: Tweaked, Extended Crafting, and one project absent from the manifest by name (Modrinth id cC0JkO8i, required by Ars Creo and Not Enough Glyphs; PKG-005 lists these as known acceptable exceptions). Unpinned remainder: 96 not on Modrinth by hash (mostly the 99 CurseForge-only), 22 records with several candidate JARs needing a version decision, Ranged Pumps (not a 1.21.1 build). Version ranges are not checked; only the Modrinth side is audited, so dependencies of CurseForge-only mods are unknown. Still unverified: downloads, rights, side flags, boot.

## PKG-003 batch pin result (2026-12-16)

`pin_modrinth.py --all` over 1,235 manifest records with a Modrinth maven receipt: 1,228 pinned (API: NeoForge, MC 1.21.1, size and SHA-512 equal the local JAR); 7 failed: multiple receipt candidates for manifest:000060 Advanced Peripherals, 000061 CC: Tweaked, 000139 Modular Routers, 000326 Create: Chemistry, 000571 Ars Energistique, 001306 Kotlin for Forge (version choice needs a decision), and 001037 Ranged Pumps (not a 1.21.1 build). 143 manifest records were not attempted: 99 CurseForge-only, 44 Modrinth-listed records whose receipt source is not the Modrinth maven. The 1,228 `.pw.toml` files are in `pack/mods` and `packwiz refresh` rewrote `pack/index.toml` and `pack/pack.toml` (index refresh done offline; no download test). This is an identity pin list only: PKG-005 dependency audit, PKG-007 rights/delivery matrix, side-flag boot checks and gameplay compatibility are NOT done, and the pack is not a validated release. Dependencies are not added automatically, so required libraries not in the manifest may be missing. Next: resolve the 7 failures and the 44 non-maven Modrinth records, design the CurseForge path (99), then run a dependency audit against Modrinth version metadata.

## Earlier cleanup checkpoint (2026-12-15)

Project `C:\EoG`, branch `task/mod-research-index`, cleanup parent `88fa4ea`; run `git rev-parse HEAD` for the current checkpoint. The original CSV lists, specifications, license, 12 project skills, development tools, download receipts and 2,119 local JAR candidates remain. Generated mod-analysis indexes, reports, discovery caches and 40 historical research checkpoints were removed; mixed historical handoffs and download/rights provenance remain. Local NVIDIA credentials and the NVIDIA/OpenCode integrations were removed. Non-NVIDIA tools deleted in earlier cleanup were restored where identified.

Guidance review: read only this current checkpoint by default, use the retained local skills and targeted search, and do not resume removed NVIDIA or research workflows. Use only Haiku low/medium, Sonnet medium, or Opus medium/high; the fresh-shell development preflight and 17 engineering configuration tests passed after this routing change. Minecraft runtime testing remains prohibited until the owner explicitly authorizes it. Historical material below is not current instruction.

From PowerShell, start Claude with `Set-Location C:\EoG` then `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\toolchain\start-claude.ps1`. This runs scoped development preflight first. To check without launching Claude: `powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -File .\tools\toolchain\preflight.ps1 -Development`.

The fresh-shell development preflight passed again before the cleanup commit: Python 3.13.17 and SQLite FTS5, Java 21, Node, Git, Claude CLI, Go, Packwiz, pinned wrapper/installer hashes, 12 skill copies, JDT language server, focused tool tests, and cached offline NeoForge `compileJava test`. Full historical preflight, Claude authentication/model access, mod versions/compatibility, and game behavior were not verified. Separate process timeout and shard tests passed.

Use `python tools/agent/mod_downloads.py search NAME` or `detail manifest:000001`. Filename/receipt/catalog inventory found a local candidate for all 1,378 manifest rows, but versions, hashes, rights, and loader compatibility have not been fully validated; the pack index has not been assembled. Resolve the desired 1.21.1 NeoForge files, especially original Decorative Blocks and Insignis Nouveau, without silently replacing or deleting owner-selected mods. Read `docs/research/DOWNLOADS.md` for download and provenance details. Do not assume a local candidate is a compatible selected release.

---

> **Current cleanup notice (2026-12-16):** The owner requested removal of mod analysis and the NVIDIA/OpenCode integrations. The index and several generated reports have been removed; original mod lists, downloaded JARs, download receipts and rights holds are retained. The owner subsequently authorized removal of the local NVIDIA credentials, which were deleted. The historical content below may refer to deleted tools or files and must not be treated as current instructions. Some remaining analysis and historical guidance were not removed because automatic approval review blocked broader deletion.

# Successor notebook

Checkpoint: 2026-12-15 13:59 -03:00. Project `C:\EoG`, branch `task/mod-research-index`,
HEAD `1485a19`. Recheck Git status, process identities, and checkpoints before acting.
This is not a readiness declaration. The full preserved prior notebook is
[journal/NOTEBOOK-archive-2026-12-15-a11b3b27f606.md](journal/NOTEBOOK-archive-2026-12-15-a11b3b27f606.md)
(SHA-256 `a11b3b27f60660d37f4b4700e1e42e687fd2f4b6c180e25023f287f21e1aee9e`).

## Scope and guardrails

- Complete environment preparation, source research, compatibility analysis and evidence-based index;
  do not implement gameplay, launch Minecraft, or start an interactive Claude session during setup.
- Follow `AGENTS.md`, owner decisions and license notices. Keep files, tools and caches under `C:\EoG`.
  Preserve all mod lists, identities, exclusions, Git history, rights holds, claims and receipts.
- Ten distinct genuine leads are required before registering a mod research failure. A provider error,
  rights hold, source ambiguity, static scan, or missing result does not establish incompatibility.
- Use bounded process-tree commands and retries. Never clear unknown locks, stop markers, journals,
  leases, circuit breakers, attempts or receipts. Investigate recorded process identity before action.

## Environment and entry points

- Target Minecraft 1.21.1, NeoForge 21.1.268, Java 21; pins in `tools/toolchain/lock.json`.
  Setup and repair: `docs/agent/TOOLCHAIN.md` and `docs/agent/PYTHON_LOCAL.md`.
- Fresh PowerShell activation uses the project-local tagged Python and Packwiz wrapper:

```powershell
Set-Location C:\EoG
$p='.\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
# If Packwiz wrapper is missing or needs repair, run this before activation:
& $p -I -B .\tools\agent\run_bounded.py --seconds 150 -- $p -I -B .\tools\toolchain\repair_packwiz_wrapper.py
. .\tools\toolchain\activate.ps1 -PythonTag eog-py31317
```

The repair command is only needed if the wrapper requires repair; it builds offline using pinned Go.
Activated Packwiz defaults to project-local cache and configuration. Explicit caller flags can override.
The current Minecraft-like texture workflow is in `skills/eog-textures/STYLE_GUIDE.md`.

## Research checkpoints

At 2026-12-15 13:59 -03:00 the saved progress files reported the following, not proof of liveness:

- Modrinth source queue: 1,690 of 1,694 eligible attempted; 1,444 captured, 208 index-only,
  38 deferred; 522 predeferred of 2,216 total. Source bytes are evidence, not completed analysis.
- Candidate queue: 139 attempted, 131 candidate-only and eight deferred; 1,444 source captures
  and 214 index-partial reported. Candidates remain unmerged and are not compatibility proof.
- Non-Modrinth bulk queue: 34 of 127 processed or explicitly deferred. `manifest:000004` and
  canary `excluded:000426` have interrupted claims requiring reconciliation. Preserve their receipts.
- Static JAR queue: 17 of 1,803 candidates audited, plus three predeferrals; observations are
  historical static evidence, not executed JARs, target-version selection, or compatibility proof.
  Preserve rights holds and verify identity, permitted acquisition and published hashes before analysis.

The coordinator journal recorded research round 1 with no blocked reason. The initial automatic
switch to static had not yet been verified. Inspect its journal and process identities, not old PIDs.
`docs/agent/RESEARCH_SLICES.md` explains safe status, stops, recovery and ownership. It cannot
prove each worker advances from aggregate freshness; other shared phases can delay static indefinitely.
Do not prepare over its existing journal. Other research phases are independently managed.

Read small bounded status outputs and inspect the returned project-local logs:

```powershell
& $p -I -B .\tools\agent\run_bounded.py --seconds 60 -- $p -I -B .\tools\agent\research_slice_coordinator.py --status
& $p -I -B .\tools\agent\run_bounded.py --seconds 60 -- $p -I -B .\tools\agent\modrinth_capture_queue.py --status
& $p -I -B .\tools\agent\run_bounded.py --seconds 60 -- $p -I -B .\tools\agent\modrinth_candidate_queue.py --status
& $p -I -B .\tools\agent\run_bounded.py --seconds 45 -- $p -I -B .\tools\agent\mod_context.py search 'Create' --limit 5
```

Queue checkpoints are in `.cache/agent/` under the respective queue names; compact lookup and
pagination are documented in `docs/agent/MOD_CONTEXT.md`. Unknown means unknown, not absence.

## Agents and verification

- NVIDIA model: `nvidia/nemotron-3-ultra-550b-a55b`. Cooperative project limits are 16 agent
  slots, 80 locally measured request starts per rolling minute and 40 per key. External clients and
  provider arrival times are outside that guarantee. Keys are private; never print or commit them.
- Prefer NVIDIA for suitable independent routine analysis; use Claude Sonnet/Opus for harder work,
  and Haiku only when Claude Code integration is crucial. See `docs/agent/NVIDIA_BUG_REVIEW.md`.
- The review team and batch produce hypotheses requiring independent checks. All 101 planned file
  windows returned responses, but collection does not prove cross-file review or current coverage;
  some source files changed afterward. Check `docs/agent/PREPARATION_REVIEW_BATCH.md`.
- Fresh-shell full preflight passed 214 modules plus reported setup/build/packaging checks at the
  earlier checkpoint: `.cache/agent/logs/dff6dfa6c4e44a6d894e3f36ba16e006.log`. The coordinator
  and compact lookup changes postdate it; their targeted installed suites passed separately:
  logs `54f82cb8e350451a849092e8b956dfca`, `da74f59190a5429894b48258a69db8ec`,
  `2c24842541da4dce9a62b4b8f8d211cd`, `9fbd51be981048ecaf55c6065542f35e`,
  `26aadacfc650449e99e40b07702705c4`, `8cdeee503f9c4f8784e241f336e65dcd` and
  `395a352e7de54e98a477eca002a3eba0` under `.cache/agent/logs/` with `.log` extension.
- Claude entitlement, interactive discovery/hooks, end-to-end autonomous operation, actual game
  compatibility and client acceptance remain unverified. Static tests do not establish these.

## Next actions

1. Verify coordinator and each queue independently, including the first safe static switch; reconcile
   interrupted claims from saved evidence without guessing or resetting budgets.
2. Complete research for every preserved mod, including non-Modrinth leads and rights-permitted,
   hash-verified JAR analysis; record sources, uncertainty, dependencies, interactions and risks.
3. Review and merge supported findings into the canonical index; assess cascading effects and
   independently verify reported bugs and current-source preparation-review claims.
4. Run a fresh bounded full preflight after later changes, when phase coordination permits:
   `& $p -I -B .\tools\agent\run_bounded.py --seconds 2400 -- pwsh -NoProfile -File .\tools\toolchain\preflight.ps1 -Full -PythonTag eog-py31317`
5. Resolve remaining blockers, update this notebook with measured results, then commit and push the
   authorized setup branch. Declare readiness only after all required checks and scope are complete.


2026-12-15 current research checkpoint: A guarded static import for manifest:000001 succeeded (log 7ca143a38ae54ab181721738bf9841f7). Independent comparison found 2,216 records in the same order, exactly one added attempt and finding on that record, and 2,215 other rows byte-identical. Baseline overlay SHA-256 was 23932184bf37612b855a800ff28dc636f60c27c5b71778fb670af4127f31dbdc; new overlay SHA-256 was 923d7c43f28fe54b0444814fdf3aa74113805d0dd1783343e33f087cf243aea8. Baseline backup and immutable batch/provenance are preserved. Candidate-only static evidence is not runtime compatibility. Derived index is stale and the refresh prototype is NO-GO: tests proved an external-edit overwrite race and mixed-generation reader window. Do not force a rebuild.

The import adapter/queue and optional supervisor are installed and tested. An earlier Windows access denial and a later preparation deferral are documented by logs d904234b086c4a8691fff52b859ec52c and 3df86768a4374a4981c8a7a10fd668dd; the exact holder and cause were not established. Prior immutable artifacts must be preserved. Static-import supervisor stopped in reconciliation_required on manifest:000005, diagnostic TimeoutError at import_prepare_locked. The queue and supervisor pending claims, adapter lease, and our queue stop marker remain; no process should retry or clear them until exact reconciliation. The saved overlay still matched the pending baseline 923d7c43f28fe54b0444814fdf3aa74113805d0dd1783343e33f087cf243aea8 at independent read-only check. No immutable static batch was observed after this attempt began. Inspect .cache/agent/static-import-queue/ and actual process identities; the diagnostic stage is prepublication in the reviewed code but exact child/version binding still needs proof. The reviewed exclusive-handle static_import_reconcile.py and tests are installed but have not been applied; see STATIC_IMPORT_RECONCILIATION.md. See STATIC_IMPORT_SUPERVISOR.md.

NVIDIA checkpoint 2026-12-15T19:58Z: five bounded batches completed; their outputs are unverified source-backed drafts, not completed mod research. The supervisor was restarted as PID 5200, log tag 6ad38fd30de444d88fe17e8d683cdd82, with at most 100 batches or 24 hours for this invocation. Check .cache/agent/nvidia-driver-supervisor/journal.json and actual process identity; it can stop on errors or budget and does not autonomously research non-Modrinth mods, analyze JARs, validate compatibility, or finish the canonical index. The older waiting job stop marker remains preserved. README worker PID 19640 and source-only merger PID 32544 were resumed and are waiting for source phase/producers; verify actual status.

Coordinator remains stopped after candidate_checkpoint_unverified (stderr .cache/agent/research-slice-coordinator/335fbd4fb12f47bca5c4399cbff5e9e9.stderr.log). The candidate worker exited on a resource-wait timeout, its stale running checkpoint is not proof of a clean stop, and old child launches had no durable lease. Preserve the coordinator stop, slice markers, candidate claims and journal; do not invent a stopped checkpoint or reset budgets. A future child Job/lease guard and conditional recovery are staged but not installed. The conditional recovery and a quarantine-aware static-continuation change are staged only. Their isolated coordinator, fairness and recovery tests passed (logs d2f4170fff5d41ea975de59d0cc9f221, 8414b189430d4d698fa8c877db7f1def, d291eeae56224db6bfe68eb43bf26e04 and 4a01b9d068554fd285e6f2580eb41d93). The installed coordinator still does not accept the quarantined final-scan status. Two NVIDIA review requests failed with timeout or empty-response categories (sanitized log 9d74c0ce964d449a9adb4549e467ece6); neither verified the staged diff. Current staged coordinator SHA-256 e895e1a2741209df2b4521def1fbdf7b35c6a8b1916f4e9331d433c657b80dcc and candidate queue SHA-256 8d2909a9515f8309cf66dda69136e49eb612f82263992068b0a96035dfc91206. Independent verification and a safe legacy-child handoff remain required before deployment. The independent JAR scan and full unattended index pipeline are not currently running. The non-Modrinth canary has an old interrupted_requires_reconciliation checkpoint; do not reset it.

Fresh-shell full preflight passed 228 isolated shards and all listed build, packaging, tooling and pixel-workflow checks at the then-current checkpoint (log 18c8070a8dc44ea29848cc2ccddc52c1; summary .cache/toolchain/preflight-test-runs/5b662fa5e9794ce6b54b5d74a8c23433/summary.json). Later import diagnostic changes passed five installed focused suites but postdate that full run. Claude live discovery, authentication, actual gameplay compatibility and complete mod research remain unverified.

Failure-label safeguard: mod_index.py rejects new failed transitions through its canonical merge until a receipt-backed verifier of ten genuinely distinct leads is implemented. Historical failures are preserved, not certified. Old processes need coordinated restart before the guard applies; external edits remain outside it. See FAILURE_GUARD.md. For current canonical overlay findings while the derived index is stale, use mod_context.py detail <record-id> --section current-findings; installed live verification log 6981b9b58eb241f7a0c1b47905e6e30c and summary aaa83a0f6d714bd19abc2fbe610430a3.

2026-12-15 additional staged integration checkpoint: The staged quarantine status would previously make the source-only merger, legacy source merger and README phase fail as an unknown state. Staged copies under .tmp/candidate-conditional-recovery-stage/ now recognize it as waiting, never as completed research. These changes are not installed. Isolated tests passed: source-only regression 6b0c87e463a7471ea5e2a8e36dc1647e and quarantine tests 6f28fd1d98f540fdac7b913992332c57; README and legacy quarantine tests 388a83d5e42746ed97c100b9360e524f; existing README regression f93ada800c574730816680742eb569ca. All log names are under .cache/agent/logs/ with .log extension. The two NVIDIA review requests failed, so these changes still need independent verification and a safe quiescent handoff; do not deploy or reset uncertain claims automatically. The NVIDIA batch driver last reported seven completed bounded batches and a further active batch; confirm current state and process identity. These batches remain unverified drafts and cannot finish the full index on their own.
2026-12-15 staged recovery correction: With a conditional quarantine marker, a rights-held candidate can be omitted from snapshot_jobs; the old staged scanner could then return scanned and report final completion despite the unresolved quarantine. A simulated hidden-record regression reproduced the issue (10ff3b30dcf944489a671fcfddd0513b; that run also used the wrong coordinator fixture). The staged scanner now keeps the final state quarantined whenever the marker exists, including when records are hidden. All six correctly configured isolated recovery tests passed (3d31de6e084742e6844dd2d011cd0ee1), as did the 29 candidate queue regression tests (3e078b1eb3464095a2cc5f69bf96b958). The earlier candidate staged SHA in this notebook is superseded: 2434bb4a32adb1872ada2a98dc7fd3291d7d50fa6e802458e223215c64a0f08a. This remains staged and uninstalled; the historical-child limitation remains unresolved. A bounded focused NVIDIA review was started as PID 16820 at 2026-12-15 17:28:45 local, output under .cache/agent/candidate-recovery-review/focused-launch.stdout.log and the same directory; verify its process identity and result. It may have read the staged diff before this correction; do not interpret its response as review of the current bytes.
The focused NVIDIA recovery review ended without a review: both tasks reported NVIDIA_ALL_KEYS_FAILED (empty responses and/or connection timeout), as recorded in .cache/agent/candidate-recovery-review/focused-99c4290f8c384194a5515e3d5aaa24c2.json. It did not approve any staged code. At the subsequent observation the separate NVIDIA research supervisor and its current child were alive; the prior batch recorded 14 candidate_unverified and two deferred, while the active batch reported eight candidate_unverified, one pending and seven started. These are drafts, not validated mod research. Recheck live processes and checkpoints before acting.
2026-12-15 controlled import handoff: The saved supervisor PID 6976 was reused by IdleScheduleEventAction.exe; Windows denied OpenProcess, so the first read-only preview safely stopped at process_live_or_unknown and no import state changed (diagnostic 2348124c438c4fb4b8b064bd702e09ed, identity test 9424f453489e4333a9498ce4afbc5d54). All three workers were restarted. CIM reports the new process creation at 2026-12-15T19:59:37.666946Z, later than the transcript-attested old supervisor creation at 18:58:21.9370016Z. The installed reconciliation tool now accepts an unambiguously newer CIM PID creation time as supplemental proof, never a failed/empty/same/older query; it still requires all original process, baseline, code and quiescence guards. Installed tests passed: PID proof ae2bc6eb18154302bf709295462dc4bd; full reconciliation suite 29bc62cd8c5548658be24c4cc7161957; live PID check 7b956132ff3747b19d028f268de12b39. Code and baseline precheck passed de63b2ebe9f44da6bdbc391caa474119; preview with workers active correctly stopped at related_process_live_or_unknown b245fcae6002435b82c292559e6092ed. A second cooperative pause was requested so reconciliation can be previewed and applied only after workers actually stop; then restart the NVIDIA supervisor and both waiting workers. Do not probe shared locks while workers are live. Original historical-child uncertainty and the separate candidate coordinator blockage remain.
2026-12-15 17:50 -03:00 import reconciliation: After the recorded workers stopped, the reviewed guarded procedure quarantined manifest:000005 without retrying it (operation a1573a276b5c234cf052ea0a3df34d2dfb297ebf26aaed0c8cc793c6db4d6435; apply log 9df6dcc35e78465e9cbd98239c2c6ce2). The receipt preserves its one attempt and explicitly does not establish the historical outcome. The research-findings overlay remained SHA-256 923d7c43f28fe54b0444814fdf3aa74113805d0dd1783343e33f087cf243aea8 at verification. A bounded one-record queue run completed (a53d02c5f8b44ba1a40238d883919a46); manifest:000003 was recorded retryable after a lookup timeout, and no overlay change was observed. Static importer supervisor started PID 23844 at 17:53:05 local with up to 16 bounded cycles, log tag 8e48cfb863e7488689d64da7558cb757 under .cache/agent/restart-20261215/; its first checkpoint reported snapshot_retryable/rights_gate_busy. Inspect current process identity, journal and circuit status; do not assume it will finish. The NVIDIA supervisor restarted PID 24244 and its resumed child PID 23572; nine batches were complete at restart. The source-only and README waiting workers were restarted through 7200-second bounded wrappers PIDs 19304 and 11896, respectively, log tag 6dd70d5fb167496f9a01bb0304a459aa. These PIDs are historical; verify current identity before acting.

The documented reconcile CLI originally caused its process census to count its own command line because an archive argument contained static_import_queue.py. The installed tool now accepts a bounded project-local JSON argument array via --arguments-json, with --apply separately explicit; all original guards remain. Tests ff303634d34a4367acc80a90952e53b7 and f3406813be8447728f929c4c43973761 passed. Full fresh-shell preflight postdates neither this change nor the current workers and must be repeated under appropriate quiescence. The candidate research-slice coordinator and separate JAR scan remain blocked; the complete index and actual gameplay compatibility are not verified.
2026-12-15 later static-import checkpoint: The importer encountered repeated rights-gate contention while the NVIDIA research job was active. A read-only rights-guarded diagnostic itself timed out (0e967c4c106f456ca90d079e2b63e3d3); this shows contention at that observation, not the exact cause of every prior child failure. A cooperative stop was requested to avoid consuming more saved retries. Before it stopped, the supervisor entered reconciliation_required on manifest:000012, diagnostic TimeoutError/import_prepare_initial; pending fingerprint ac3699b5ba1b837cebdd6b54708cd41fbe69efc6e2e3a7aecf1c082f9731a355 and baseline 923d7c43f28fe54b0444814fdf3aa74113805d0dd1783343e33f087cf243aea8. The queue stop marker remains. The mutable diagnostic label and unchanged overlay do not prove historical non-publication or that no immutable output was created or removed. Preserve the pending ledger entry, supervisor journal, child lease and evidence. The old manifest:000005 quarantine and its receipt remain intact. Static importer must not be restarted until this new claim is safely reconciled; NVIDIA was still running independently with ten completed bounded batches at the last check.

For future cases, .tmp/initial-prepublication-stage/ contains staged importer, adapter and queue changes that return a distinct in-memory sentinel only when the initial prepare raises an exact TimeoutError before publication. The queue accepts only the matching diagnostic and retains the existing two-attempt bound; later-stage failures remain ambiguous. All 41 isolated focused and regression tests passed (1c2b42a0865746d3b9a05e552617bb44). This fix is not installed and does not establish the historical outcome of manifest:000012. Staged SHA-256 values: importer 55d27ecca7d1b0199fc260d68e8635b154d748d63de6e86880487d91b617d968; adapter 8efa0ed6662208e02798b276a059a6f45408e7af1fab152e34bd2038751f4e6d; queue b9c216cefdd418939e89d78820184b347addb8011c77173ba39d3166c7b9fc2c. A separate staged supervisor change handles exhausted rights-snapshot retries with bounded cooldown only after confirming no pending claim or child; focused tests b5567388b9b34792afc58affb2ac66b4 and regression 2484d558bdbf49e28a6c376c90adfb2d passed. It is also not installed and does not fix the existing pending claim. Review all pinned-code and historical-attestation effects, and use a safe quiescent handoff before deployment. Existing exact-case reconciliation tooling is scoped to manifest:000005 and must not be reused for another record by merely relabeling it.
2026-12-15 18:21 -03:00 static importer recovery: manifest:000012 was quarantined with its attempt preserved (operation 5eba50a3e48f5c736691f74737d8bb85116e39f92638cead14d7115a84180bd6; preview 0664d002c9214e4b95dcefa2c122a2eb, apply b8203a693f80411fa144a7972aad2dc2). Its supervisor PID 23844 was required to be absent; the recorded start time is a one-second lower bound, not an exact identity. Historical loaded bytes, removed output and actual failure point remain unproven. The older manifest:000005 quarantine remains. Installed importer/adapter/queue now distinguish an exact initial pre-publication timeout using an in-memory token; later or subclass timeouts remain ambiguous. The supervisor treats exhausted rights-snapshot retries as a cooldown only after checking no pending claim and a dead previous adapter, within its finite cycle budget. Earlier source files and their timestamps are preserved in .tmp/static-import-prior-installed-20261215/. Both historical code-pin checks passed da43d0c065e14da590f782afe17854d8; installed focused test logs d0617510cb904757b70113953f7074ae, d8d154945bfb467b84de61e0709fa1f4, 38caff10ecb8488c9487abcbf8baa4f9, ee7a35e5e87d452d8f04eddfb2bc6d37. Full preflight still needs rerunning when worker coordination permits.

A quiet-window one-record run completed with no pending claim and imported source-linked static evidence for manifest:000006 (24ebc90b723343d8849a594dcc3bb8ed); overlay SHA-256 immediately afterward was bce189efc1d4ee853afe5d72bcaffef38258a9c4cff4b42577d4347cdfa7d670. Static evidence is not runtime compatibility, and the derived index remains stale. At restart the NVIDIA supervisor PID 19304, its child PID 20080 and eleven completed batches were observed; the static importer supervisor PID 2012 and its queue child PID 32684 were running. Source-only and README workers were started via bounded wrappers PIDs 15272 and 18164. All four were started 2026-12-15 18:21:19 local with log tag 586a7021a8894e6d882c989a9e4f4864 under .cache/agent/restart-20261215/. PIDs and progress are point-in-time observations: verify process creation and current journal before acting. The importer has 16 bounded supervisor cycles and may still stop on ambiguity or contention; the other two wrappers expire after 7,200 seconds. The separate JAR scan coordinator, non-Modrinth analysis, complete validated index and readiness remain unfinished.
2026-12-15 18:36 -03:00 static audit timeout update: While the NVIDIA workload was active, a rights-guarded diagnostic timed out (34bd509096dc446bb51ec9d65cfbcb9f); this observation does not prove the cause of earlier audit child exits. The installed snapshot auditor now emits exit 75 only for an exact TimeoutError and emits no exception text in that case. The importer propagates that precise temporary condition before publication; ordinary child failures and timeout subclasses stay guarded. Existing deferred records and spent attempts were not reset. Installed timeout tests passed 5ab3d3e058ba4670a8bdee4722b601fa; snapshot regression c4706c40610d48258f0d482b7df3cdfd; historical reconciliation suites bfd555659b73464989cd810a24bc8961 and 4d716f5370254d3090cf63cdd36c864b; both historical pin checks de6f4a5163ca4c67911aed0ce43cd4f5. The old installed files remain under .tmp/before-audit-timeout-upgrade-20261215/. The files were atomically replaced with the importer stopped; NVIDIA workers were not stopped. The full preflight still needs an appropriate quiescent run.

A bounded one-record check alongside the NVIDIA workload imported static evidence for manifest:000008 and cleared its pending claim (c14fdad42f874f51bd401134aa17ffd4). Overlay SHA-256 at a subsequent point-in-time observation was a26077db7b0eb79b1f7e61fa1dab2e9d820aea508f347b1d7500c4dd7487c552; it can change while the importer runs. The static-import supervisor was restarted with 16 bounded cycles as PID 26092 and child PID 23420 at 18:36:07 local, log tag 1918879d5dfe429d821bbffb17c506dd under .cache/agent/restart-20261215/. NVIDIA supervisor PID 19304 and child PID 33500 were observed alive with twelve completed batches. These are point-in-time observations, not proof of future completion; check live identities, saved checkpoints and any new deferrals. The static scan coordinator and full validated index remain incomplete.
2026-12-15 later importer checkpoint: The static importer supervisor stopped with its queue-child claim retained after `imported_finding_unverified` for manifest:000001. The queue ledger had no pending merge; the existing finding record was `already_present` with a saved fingerprint. The recorded supervisor, queue child and prior adapter PIDs were absent when checked. A current guarded lookup returned rights_or_resource_busy (656e6e0c3bf24179be23dc949f083784); that does not establish why the historical check failed. Preserve all saved controls and the claim. NVIDIA research was still running and had completed thirteen bounded batches at the last observation.

The installed queue now treats only an exact timeout during rechecking an already-recorded finding as snapshot_retryable; changed evidence, timeout subclasses and timeouts after a new merge still require reconciliation. Focused tests d3e58883b2d14c83ac84024903bd2201 and full queue regression 5e73b5225006469c835f193ca04b882a passed; historical reconciliation pin tests 1709544bf4f24882ab631222724e0274 and aca356f5db7641cf8d972646088d0816 passed. A scoped `tools/agent/reconcile_stable_read_000001.py` and tests 1f5fd2fa222348e08339eb6c6a25b524 and 05e860784dbc48749a885bc9212604a4 are installed but have not been applied. Its preview and apply require the current finding to match under rights guard, no queue merge pending, absent or dead exact recorded processes, a quiescent related-worker census and an explicit owner stop marker. It archives the existing supervisor claim and leaves the ledger, progress, stop, lease, attempts and research overlay unchanged. Old queue bytes and timestamps are under .tmp/before-stable-check-upgrade-20261215/. Do not run apply during active related work or claim that it establishes the historical error. The separate JAR scanner and full index remain incomplete.
2026-12-15 18:54 -03:00: A bounded background handoff for the stopped manifest:000001 supervisor claim was started after cooperative stop requests. The controller recorded PID 9912 (launcher PID 19068) at 18:54:13 local; its status is `.cache/agent/stable-read-handoff/status.json`, and its launcher log tag is 016f4bf5adc940178755cd27124559c9. At launch it was waiting for the current NVIDIA batch to finish. It will wait at most 11,400 seconds, verify related processes and the current finding, preview before guarded apply, and attempt to restore NVIDIA and the two waiting workers only if their stop markers are unchanged. After a successful recovery it runs one bounded importer check before starting the 16-cycle importer supervisor. It leaves a blocked claim and reports failures instead of guessing. Controller tests passed 1b0223140fd44cb79c78b2b9b7daa7dd. This process has not yet demonstrated successful recovery; inspect its live PID and status before acting. Do not start a duplicate or infer readiness from a running controller. Full mod research, separate JAR scan and the derived index remain incomplete.
2026-12-15 latest coordinator checkpoint: A stale candidate terminal checkpoint could previously be accepted after a newer source run. Reproduction log 11c646d1c9e843c28e5cc3fe40f97d9f showed both complete and quarantined staged checks accepting it. The installed coordinator now requires a stable, terminal source checkpoint and a later candidate checkpoint; focused installed tests 98eacb782ce54c54a9b8e5a84f41ce26 and coordinator regression 8c4ad50f5b30411381bd6134a89c0798 passed. The separate conditional-recovery staging code received the same fix; its tests c0c6d5b17e3743cfa73b767799712130, ef270d96f2d740239bcc1badb53650d3 and 9209b97cc370480a8dbf677a7f034650 passed. This uses filesystem modification times and is not proof against clock changes or deliberate timestamp manipulation. The stopped coordinator has not been resumed, and the conditional recovery is still uninstalled.

The background stable-read handoff independently verified the existing manifest:000001 finding and archived the stopped supervisor claim (operation 5091bd4e21ec8c2e9e7eab88fecfc989c623666f01afa3b129d450f0c237f8f2, log 71fac0bf2a9548cf91d6c8679b41e262). Its receipt records that the historical failure cause remains unknown. NVIDIA and the two waiting workers were restarted; at the observation the handoff controller was still running its bounded importer check. Inspect `.cache/agent/stable-read-handoff/status.json` and live process identities for the final result; do not infer that the importer supervisor restarted until its status confirms it.
The stable-read background handoff subsequently finished: it verified and archived the supervisor claim, restored the NVIDIA and waiting workers, completed a one-record importer check (33dbe796cfa846739b3cbba2a64050a1), and started static-import supervisor PID 18968 with child PID 29620 at 2026-12-15 19:02:17 local. The controller's final status and log tag remain under `.cache/agent/stable-read-handoff/`. At the later observation the importer was running and had deferred manifest:000002 after an exact preparation timeout under its existing exhausted retry budget; no attempt was reset and this is not a mod-failure or compatibility conclusion. NVIDIA reported fourteen completed bounded draft batches. Verify current PIDs and journals before acting; neither supervisor is proof that the complete index will finish unattended.
Scanner admission safety update: the prior process census omitted active NVIDIA and other related workers, and preparation could check a shared phase lock while adopting an active producer. The installed coordinator now rejects active-worker adoption before phase lock checks and blocks known Modrinth, static, NVIDIA, Nemotron, non-Modrinth and GitHub worker families in its read-only census. Tests for the installed census 78d8a2b761cb423f971a6040c0d0bfd5 and coordinator 82600d30514d424dab7d09ea68c03154 passed; staged quarantine transitions 13f09c3dc5734d8c9694d2cb8a54b0d6 passed. A read-only census while NVIDIA and importer workers were active returned no_related_workers=False (ccc0d4f051c1466fbfdcc2447bc2e893). Census and stop-marker coordination are not an atomic barrier against another process starting afterward; continue to require a genuine quiescent handoff and do not inspect shared phase locks while related workers are live. The candidate conditional recovery remains staged and uninstalled, and the JAR scan has not resumed.
2026-12-15 19:19 -03:00: Started one bounded quiescent JAR handoff, launcher PID 28612, tag f5cae370c0804564957894b7176f8dff. Inspect .cache/agent/jar-handoff/status.json and the live PID before acting; no duplicate should be started. At observation it had requested cooperative stops and was waiting for the current NVIDIA and importer work, so no new scan result or restart was yet verified. It can wait at most 11,400 seconds for a clean stop, then attempt one batch of eight and restore workers; this is not a full unattended pipeline. It preserves the stopped source coordinator and legacy claims. The live process loaded SHA-256 2683f33ae0d5ac6fff1f2683c852c525ec2478f37fd730c570659aa44eaa8998, saved at .tmp/jar-handoff-running-2683f33a.py. That live version can report state finished even if a worker restart failed: inspect every restarts entry. The installed subsequent version adds a single-instance lock, marker fingerprints, and restoration_incomplete reporting; unit tests passed log 60bbd82a3ed044d68a3c8b973aa5da62. The live legacy version does not own that new lock. A crash can leave stop markers requiring careful reconciliation. Legacy candidate children had no durable lease; a process census cannot prove historical orphan absence. Full research, JAR analysis, review, index refresh, and final readiness remain incomplete.
2026-12-15 19:25 -03:00: Started finite static-candidate rotation, launcher PID 2348 and Python worker PID 25684, status .cache/agent/jar-rotation/status.json. It waits for both exact legacy-handoff process identities to exit, requires a successful scan and all four restart results, then alternates each at-most-16-item JAR batch with a newly completed NVIDIA draft batch. It stops on an unverified restart, queue binding, no progress, owner stop, or finite budget (200 cycles / seven days between slices; an active slice may finish after that deadline). It does not research missing sources, repair the old source coordinator, or complete/verify the full index. It preserves the existing coordinator stop and old claims. Tests passed log 4ff71d7c6d9446539cacb1d2f1bc4bc7; only the waiting state is verified live, not any completed rotation cycle. Request a cooperative stop with the project Python and tools/agent/jar_rotation.py --stop; the stop is honored between slices and is not automatically cleared. Do not launch duplicates or clear markers while workers are live. Check both live PIDs and journals before resuming after a crash. Legacy orphan history remains unproven.
