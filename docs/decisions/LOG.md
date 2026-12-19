# Autonomous decision log

The initial policy records the owner's explicit operating instructions in root `AGENTS.md` and `docs/DEVELOPMENT_CONSTITUTION.md`. The proposed defaults are in `AUTONOMOUS_DEFAULTS.md`. Do not mark a default owner-approved without an actual owner instruction.

For each consequential new decision, append a unique AD ID and update affected ledgers/docs. Do not invent historical records.

## Entry template

- ID: AD-###
- UTC date / agent / provenance (owner decision | agent default | agent decision):
- Question or requirement IDs / affected files:
- Context and alternatives:
- Chosen solution and reason:
- Evidence / uncertainty / runtime status:
- Rollback and review trigger:
- Commit / version:

## Owner decision update — 2026-12-13

Provenance: explicit owner decision in this conversation; not agent defaults. No Git commit or runtime evidence exists for this document-only update. The exact approved choices and operational interpretations are recorded in `OWNER_DECISIONS.md`. These supersede contradictory older policies; they may be changed only by a subsequent owner decision.

| ID | Approved decision | Affected records |
|---|---|---|
| OD-001 | Epochs of Genesis | Branding, README, AGENTS, constitution; no registry migration |
| OD-002 | Headless server and GameTests only | Test boundary, plan, tests, evidence, release gates |
| OD-003 | Quality and compatibility | PKG-002/003, manifest policy; no numerical quota |
| OD-004 | Lightweight ZIPs with automatic downloads | PKG-003/007, installer/packaging policy |
| OD-005 | Custom core replacements when necessary | PKG-010, Q-014, autonomy and modularity |
| OD-006 | Content over performance | LOAD-001/002, PERF-004/007, benchmark and release policy |
| OD-007 | GitHub only | Q-007 (answered), PKG-007 |
| OD-008 | English first, Brazilian Portuguese second | Q-010 (answered), LOC-001 (decision recorded, Done) |
| OD-009 | English only for this scope; `en_us` only, externalized localization keys, `pt_br` deferred; OD-008 second-language portion superseded | Q-010 (answered), LOC-001 (decision recorded only), live governance and historical snapshot notices |

The 14 remaining original questions retain delegated defaults. No new mod is approved or removed by this update; no benchmark is marked passed. Review each implementation decision with actual evidence and record deviations separately.

## Owner visual direction — 2026-12-13

The owner requested two selectable appearances: a distinct, original EOG resource-pack look with eventual coverage of all game items, and the original installed appearance as fallback. The later warm copper ingot image governs EOG direction where it conflicts with the earlier gray example; the supplied Minecraft texture repository is a visual reference, not a redistribution license. The complete item registry, actual assets, pack priority and client acceptance remain unverified. See `skills/eog-textures/STYLE_GUIDE.md`; no gameplay assets were implemented during bootstrap.

## AD-001 — mod research index identity

2026-12-13 UTC; agent decision for research retrieval, not an owner approval of mods. Keep one record per original manifest, excluded or reserve source row rather than merging names: several identical names have different provider links, and one duplicate lacks enough identity evidence. Join the atlas within its manifest scope and other ledgers only on unique exact names; store uncertain targets in an unresolved report. Optional design-text matches are lexical leads, explicitly unverified. Preserve original fields and LF-canonical source fingerprints. Rebuild from the original CSVs if matching rules or inputs change; a later verified project identifier can support a documented reconciliation. No installation, license, compatibility or gameplay status was changed.


## Owner texture direction update — 2026-12-16 UTC

The owner directs one Minecraft-like texture guide for items, blocks, fluids and other assets. This supersedes the earlier requirement for a distinct EOG-specific visual style and the earlier ingot examples as mandatory direction. Preserve the historical entries above; use skills/eog-textures/STYLE_GUIDE.md for current direction. The existing optional-pack and installed-resource fallback plan remains; no artwork or runtime verification was performed by this documentation update.


## Owner cleanup clarification — 2026-12-16 UTC

The owner requested deletion of mod-derived analysis and content while retaining the downloaded mod JARs, project skills and useful development/linkage tools. The owner also authorized deletion of the local NVIDIA credentials. Download identities, source/checksum receipts, rights holds, original specifications and Git history remain preserved. Earlier research and integration checkpoints are historical and must not be recreated automatically.

## AD-002 — same-day Modrinth version ties

- Provenance: owner decision OD-012 (2026-12-16).
- Requirements: PKG-003. Files: pack/mods/deeper-and-darker-spellbooks.pw.toml, trail-tales-delight.pw.toml, lne-wizards-add-on.pw.toml.
- Context: each project had two Modrinth files with the manifest's recorded version and publish date.
- Chosen: newest upload by full timestamp: Deeper and Darker: Spellbooks `oBllvIgO` (ver.b), Trail&Tales Delight `t7NVzCoW` ([1.3support] build), LNE Wizards Add-On `CGYUAAJK`.
- Evidence: Modrinth API timestamps, URLs live, SHA-512 from the provider. Not compared with a local JAR and not run.
- Rollback: delete the three .pw.toml files and run `packwiz refresh`, or repin the other file.

## AD-003 — MineColonies and FTB Library pins

- Provenance: agent decision (2026-12-16); NOT owner-approved.
- Requirements: PKG-003. Files: pack/mods/minecolonies.pw.toml, pack/mods/ftb-library.pw.toml.
- MineColonies: the manifest records `1.1.1269-1.21.1`; two local candidates exist (1.1.1269 and snapshot 1.1.1445). Pinned the exact recorded release, from the official ldtteam Maven, SHA-256 equal to the local candidate (downloaded and compared).
- FTB Library: the manifest records only a `2101.1.x line (2101.1.28 seen in packs)`; candidates 2101.1.28 (catalog only), 2101.1.35, 2101.1.41. Chose the newest in the recorded line, 2101.1.41, from maven.ftb.dev, SHA-256 equal to the local candidate. Alternative: 2101.1.35 or 2101.1.28 if compatibility with the other pinned FTB mods requires it.
- Evidence: hash match by full download; URLs live. Not run in a game; FTB mod-to-mod compatibility is untested.
- Rollback: delete the two .pw.toml files and run `packwiz refresh`, or repin a different candidate.

## AD-004 — MineColonies: War 'n Nobility pin

- Provenance: agent decision (2026-12-16); NOT owner-approved. Requirement PKG-003. File: pack/mods/minecolonies-war-n-nobility.pw.toml.
- The manifest records 1.1.0 for NeoForge 1.21.1, which has no local candidate. Candidates 1.1.5 and 1.2.1 are the same mod (modId warnnobility), both declaring Minecraft [1.21.1,1.22) and NeoForge [21.1,). Chose the newest upload, 1.2.1 (AD-002 rule), CurseForge file 10062956, SHA-256 verified by download.
- Alternative: 1.1.5 (closer to the recorded version). Rollback: delete the pin and run `packwiz refresh`, or repin.
- Evidence: hash match; mods.toml read for loader and game range. Not run in a game; compatibility with the pinned MineColonies 1.1.1269 is untested (it requires minecolonies versionRange `*`).

## AD-005 — Pins changed after the full-pack loader check

- Provenance: agent decision (2026-12-16); NOT owner-approved. Requirements PKG-003, PKG-005, PKG-006. Evidence: docs/evidence/pack-load-2026-12-16.md.
- MineColonies: replaces the 1.1.1269 release (AD-003) with 1.1.1445-1.21.1-snapshot, because the loader showed mods that need 1.1.1411 or newer (Voyager, MineColonies Compatibility and others). Departs from the manifest's recorded build; alternative is dropping those mods.
- FTB Teams 2101.1.12 and FTB Quests 2101.1.41 replace 2101.1.9 and 2101.1.33 (required minimums 2101.1.10 and 2101.1.37-40).
- Eight library mods added as dependency pins (not in the manifest): dragonlib, kambrik, libx, runiclib, hellions-api, integrated-api, industrial-foregoing-souls, familiarslib. Each version was chosen to satisfy the range the loader printed; for lower-bound-only ranges a version at or just above the bound was used. Licences: GPL-3.0-or-later, MPL-2.0, Apache-2.0, LicenseRef-AZURUNE-License (custom, needs review), AGPL-3.0-only (two), MIT (two).
- Rollback: delete the pin files listed in docs/evidence/dependency-pins.csv and restore the three repinned files from Git, then `packwiz refresh`.

## AD-006 — Create: Chemistry 1.2.0 and War 'n Nobility 1.1.5

- Provenance: agent decision (2026-12-16); NOT owner-approved. Requirements PKG-003, PKG-005. Evidence: docs/evidence/pack-load-2026-12-16.md.
- Create: Chemistry: the manifest records 1.3.0, which the loader rejects (NeoForge range 21.1.200-21.1.248 vs the pack's 21.1.268). Alternatives measured: NeoForge 21.1.248 makes 57 other mods fail (they need 21.1.265+). Chose 1.2.0 (range 21.1.200+). Cost: an older Create: Chemistry. Alternative: drop the mod, or wait for a build with a wider range.
- War 'n Nobility: 1.2.1 (AD-004) needs the unavailable `fyrdnfealty`; 1.1.5 does not, and is closer to the manifest's 1.1.0. Chose 1.1.5.
- Rollback: repin the previous files from Git history (create-chemistry.pw.toml, minecolonies-war-n-nobility.pw.toml).

## AD-007 Gadget FE draw: all or nothing, 2 GFE cells (2026-12-16, agent default, not owner-approved)

- Decision: defence gadgets draw FE from worn Gadget Cells and act only if the worn cells hold the hit's whole FE cost; otherwise the hit passes through untouched with no budget, Heat or recharge used. Cell capacity is 2,000,000,000 FE (the largest an int-based IEnergyStorage holds).
- Why: the spec says gadgets draw FE and the next takes over when one is out of FE, but not what a partially funded hit does; a half-applied layer would corrupt the budget and Heat state. Capacity: the spec calls battery capacities a proposal to set in balance.
- Alternatives: partial protection up to the available FE (rejected: needs rollback of state, complex); a smaller cell (rejected: one Nullifier I hit costs 1 GFE).
- Evidence: unit tests (84) and GameTests (21): a funded Nullifier I pays exactly 1,000,000,000 FE; a 500,000 FE cell leaves a 1,000 hit untouched and unspent.
- Rollback: `GadgetState.onHit` with `availableFe = Long.MAX_VALUE` restores unmetered behaviour; owner may set capacity and rule in balance.

## AD-008 Counter percentages are of cell capacity (2026-12-16, agent default, not owner-approved)

- Decision: the EMP Charge removes 25% and an axe hit 2% of each worn cell's capacity (at most what it holds), the EMP user's own cells are exempt, and the EMP radius is 6 blocks.
- Why: GAD-007 says "25% of every gadget battery" without saying of capacity or of charge; capacity gives a predictable counter that does not shrink as cells empty. Alternative: percent of current charge (never fully drains).
- Evidence: GameTests (27 pass): EMP drains a cell 2 GFE to 1.5 GFE within 6 blocks, leaves a cell 40 blocks away and the user's own untouched; an iron-axe hit takes 2%.
- Rollback: change `GadgetCounters.drainFraction` to scale by the current charge.

## AD-009 Enchantment cap classification (2026-12-16, agent default, not owner-approved)

- Decision: `cdg_core` overrides 33 of the 42 vanilla enchantment definitions. Unbreaking X, Breach VI; the 15 named enchantments (Fortune, Looting, Luck of the Sea, Lure, Quick Charge, Wind Burst, Riptide, Knockback, Punch, Depth Strider, Soul Speed, Swift Sneak, Frost Walker, Respiration, Thorns) V; the nine single-level enchantments stay I; every remaining multi-level vanilla enchantment is treated as "evenly growing" and set to XX: Protection, Fire/Blast/Projectile Protection, Feather Falling, Sharpness, Smite, Bane of Arthropods, Efficiency, Power, Density, Impaling, Fire Aspect, Loyalty, Piercing, Sweeping Edge.
- Why: ENC-001's table names the exceptions and says "XX for evenly growing enchantments" without listing them; Fire Aspect, Loyalty, Piercing and Sweeping Edge are the judgement calls (growth per level is even, but the effect scales oddly: fire duration, return speed, crossbow arrows, sweep damage).
- Alternatives: keep those four at vanilla (smaller surprise, but breaks the "XX" rule's plain reading).
- Evidence: GameTest (32 pass) reads the loaded enchantment registry: Sharpness 20, Unbreaking 10, Breach 6, Looting 5, Mending 1, and others as listed. Roman numerals XI-XX added to `en_us`.
- Not covered: other mods' enchantments (to be reviewed one by one), whether every vanilla effect formula scales sensibly past its vanilla level, the unique pack enchantments (ENC-004), anvil gating (ANV-001/ENC-002).
- Rollback: delete the files under `companion/src/main/resources/data/minecraft/enchantment/`.

## AD-010 Unique enchantment values: Resonant and Phoenix Bond (2026-12-16, agent default, not owner-approved)

- Decision: Resonant (weapons) adds 20,000,000 FE per level to the wielder's worn gadget cells on every hit (V = 100 MFE); Phoenix Bond (chestplate) removes 5% of Lifeline cooldowns per level (V = 25%, the spec's figure). Both max level V, `weight` 1, anvil cost 8, enchanting-table costs 25+10/level; neither is in any vanilla "obtainable" tag, so they exist only where loot or commands add them (found-only, ENC-004).
- Why: ENC-004 gives effects and says exact per-level values are a proposal.
- Evidence: unit tests (89) and GameTests (34): Resonant III adds exactly 60,000,000 FE per hit; Phoenix Bond V turns a 12,000-tick Phoenix Coil cooldown into 9,000.
- Not built: Realmbound, Anchored, Cartographer's, Oathkeeper; loot placement; the chance of a hit charging more than once through multi-hit weapons.
- Rollback: remove `data/cdg/enchantment/` and the two handlers in `CdgGameplayEvents`.

## AD-011 Anchored enchantment values (2026-12-16, agent default, not owner-approved)

- Decision: Anchored goes on leggings (max V, found-only like the other unique enchantments). Standing still (under 0.2 blocks moved per second) adds 2% knockback resistance per level per second, capped at 10 seconds, so V reaches full (1.0) resistance after 10 still seconds; moving resets it; the bonus is a transient attribute modifier.
- Why: ENC-004 gives the idea ("knockback resistance that grows while standing still") and calls the values a proposal; the slot is not stated, and legs fit a stance theme (alternatives: boots, chestplate).
- Evidence: unit tests (90) and GameTest (35 pass): 5 still seconds at V give 0.5, moving resets, removing the item clears it.
- Not covered: real-player movement jitter against the 0.2-block threshold, vehicles, knockback resistance from other sources beyond vanilla's 1.0 clamp.
- Rollback: delete `data/cdg/enchantment/anchored.json` and `anchoredTick`.

## AD-012 Waystone Capacitor semantics (2026-12-16, agent default, not owner-approved)

- Decision: a jump that starts at a waystone draws its FE (2 FE per block, rounded up) from the Waystone Capacitor in the block directly beneath that waystone, found through the standard block energy capability; an empty capacitor or no capacitor refuses the warp. Jumps with no origin waystone (warp items used in the field) are not charged FE by this adapter. The capacitor holds 1,000,000 FE (1 MFE) and the pack block is `cdg:waystone_capacitor` (placeholder texture).
- Why: TRV-003 says the capacitor "powers waystones", is "placed under a waystone" and "a dry capacitor refuses the warp", but does not say what a waystone with no capacitor does or whether field warp items pay. The strict reading makes the capacitor required, so FE travel cost always has a payer.
- Alternatives: a waystone without a capacitor works free (weaker; makes the capacitor optional); field warp items drawing FE from a personal battery (needs an origin and a battery that do not exist yet).
- Evidence: GameTests (38 pass): a placed capacitor holds 1 MFE; a 1,100-block jump draws exactly 2,200 FE; a rollback refunds it; an empty capacitor and a missing capacitor each refuse the warp.
- Not verified: real waystone blocks, charging the capacitor with Powah/Mekanism/Flux Networks, a real block texture and model, break/placement in survival, the capacitor staying linked after a waystone moves.
- Rollback: pass `needsCapacitor = false` in `WaystonesAdapter.onPre`.

## AD-013 One world-wide era, set by an administrator command for now (2026-12-16, agent default, not owner-approved)

- Decision: the pack tracks one era (1 to 8) per world, saved with the overworld (`cdg_era`). `/cdg era get` and `/cdg era set <1-8>` (permission level 2) read and set it; gates will later call `EraData.advanceTo`, which only raises it. Cross-dimension Waystone jumps are refused before Era III (TRV-001).
- Why: the spec defines eight eras and gate routes (RTE-001) but not whether the era belongs to a player, a team or the world, and no gate system exists yet. A single world value is the smallest foundation and is easy to widen later.
- Alternatives: per player (breaks shared bases and waystone use between teammates); per FTB team (needs the team integration that does not exist yet).
- Evidence: unit tests (93) and a GameTest (39 pass): the same cross-dimension jump is refused in Era II and allowed in Era III.
- Not built: the gates themselves (two routes each, RTE-001), per-team or per-player state, a player-facing era display, Rift Anchor's Era VI gate.
- Rollback: delete the `progression` package and `eraLocked` in the adapter.

## AD-014 Weapon proficiency XP and curve (2026-12-16, agent default, not owner-approved)

- Decision: each hit with a sword, axe or mace earns 1 XP in that family; total XP for level L is 25 * L * (L + 1) / 2 (level 50 = 31,875 hits); armor stands stand in for training dummies and stop at level 10; the level adds +0.5% damage per level through a LivingIncomingDamageEvent handler at low priority. XP is saved in player persistent data (`cdg_proficiency`) and copied on clone.
- Why: PRF-001 gives per-level effects and unlocks but no XP source or curve. Hits are the simplest observable signal.
- Alternatives: kills only; Project MMO skill XP; level curve by era.
- Evidence: 3 + 2 unit tests (110 pure total) and a GameTest (45 pass): level 0 adds nothing, level 50 adds 25%, one real hit earns 1 XP.
- Not built: attack speed and cooldown bonuses, the unlocked abilities, the shield-block bonus, spears/daggers/bows/crossbows/shields families, real training dummies.
- Rollback: delete `ProficiencyEvents` and the clone copy.

## AD-015 Era gates are completed by named routes, not detected by the pack (2026-12-16, agent default, not owner-approved)

- Decision: `EraGates` defines named routes per gate (at least two per era, from RTE-001's text). `/cdg era route <id>` (permission level 2) completes one, advancing the world only from the previous era; unknown, repeated or skipping routes are refused. Quests (FTB Quests reward commands), KubeJS or an administrator call it.
- Why: RTE-001's routes depend on Create, colony, magic, boss and Tokamak events that are not wired to the pack. A route command is the narrowest integration point every one of those systems can already use.
- Alternatives: pack-side detection per mod event (large, unverified APIs); one route per gate (violates RTE-001).
- Evidence: 3 unit tests (113 total); GameTests (45 pass) unchanged; the command itself is not run in a test.
- Not built: the quests and scripts that call the command, per-route progress, Assisted/party rules (BOS-001), per-team eras (AD-013).
- Rollback: delete `EraGates` and the `route` branch of `EraCommand`.

## AD-016 Relay Gate: next-registered-gate cycling, FE from the gate's own buffer (2026-12-16, agent default, not owner-approved)

- Decision: `cdg:relay_gate` (10 MFE buffer, standard energy capability) registers itself in a world list (`cdg_relay_gates`) when placed. Using it sends the player to the next gate in placement order (wrapping), at 2 FE per block (x4 across dimensions) with a 60 s (+60 s across dimensions) per-player cooldown from `RelayGateRules.Config.DEFAULTS`. It opens in Era III (`TravelTiers`).
- Why: TRV-004 prices the jump but the spec has no gate UI, naming or team ownership yet. Cycling is the smallest working behaviour; the FE rate is the existing unapproved default.
- Alternatives: named gates with a selection screen; destinations per team (needs FTB Teams and AD-013); an item that stores a destination.
- Evidence: 2 unit tests (RelayNetwork) and a GameTest (46 pass): refused in Era II; in Era III a 10-block use arrives at the second gate, draws 20 FE, starts a cooldown, and a second use is blocked.
- Not built: destination choice, ownership/teams, combat lock, a server config for the FE rate, recipe, texture (crying obsidian placeholder), cross-dimension use in a test.
- Rollback: delete `block/Relay*` and the registration in `CdgCore`.

## AD-017 Rift Anchor: placed block plus /cdg rift (2026-12-16, agent default, not owner-approved)

- Decision: `cdg:rift_anchor` registers the placer's one anchor (saved `cdg_rift_anchors`); a second placement is refused and the block returned. `/cdg rift` (any player) returns its owner to the anchor from any dimension in Era VI for 1,000,000,000 FE drawn from worn Gadget Cells, with a 10-minute per-player cooldown (`RiftAnchorRules.Config.DEFAULTS`), refused while combat-locked.
- Why: TRV-005 states the cost, cooldown and one-per-player limit but not how the jump is started. A command is the smallest trigger that needs no UI or item.
- Alternatives: an item that triggers the jump; using the block itself (only works when standing at it).
- Evidence: a GameTest (47 pass): a second anchor is refused, Era V is refused, Era VI jumps to the anchor and draws exactly 1 GFE from a 2 GFE cell, a repeat is blocked by the cooldown.
- Not built: cross-dimension test, offline/world-save behaviour, an item or keybind trigger, a recipe, a real texture, config keys for the fee/cooldown, persistence of a lost anchor when the placer logs off.
- Rollback: delete `RiftAnchor*`, `RiftBlocks`, `RiftTravel` and the registration in `CdgCore`.

## AD-018 Placeholder vanilla-ingredient recipes for the travel blocks (2026-12-16, agent default, not owner-approved)

- Decision: shaped recipes in `data/cdg/recipe/` for the Waystone Capacitor (iron, redstone, redstone block), Relay Gate (crying obsidian, diamond, ender eye) and Rift Anchor (netherite, diamond, a Relay Gate). Vanilla ingredients only, no era gating.
- Why: the blocks were uncraftable. Real recipes need the final mod set and balance (GAD-009 and the KubeJS recipe pass), which cannot be verified yet.
- Alternatives: leave them creative-only; use mod ingredients (Powah, Mekanism) whose ids and availability are unconfirmed.
- Evidence: a GameTest (48 pass) checks all three recipes load with the right result items.
- Not built: era gating of crafting, gadget and lifeline recipes, mod-based recipes.
- Rollback: delete the three recipe files.

### AD-018 extension (2026-12-16)

Placeholder vanilla-chain recipes also added for the Gadget Cell, EMP Charge, Lifeline Charm (from a Cracked Lifeline), Phoenix Coil (from a Charm) and Continuity Anchor (from a Coil). Same evidence (GameTest, 48 pass) and rollback. The seven defence gadgets and the Cracked Lifeline (an Evoker drop) still have no recipe.
Second extension: placeholder recipes for the seven defence gadgets (Aegis Nullifier I-III and Kinetic Dampener I-III as upgrade chains from a vanilla tier I, Kinetic Ward from a Mace). Same GameTest (48 pass) checks all 15 recipes load. Only the Cracked Lifeline (an Evoker drop) has no recipe, as intended.

## AD-019 Placeholder item models with vanilla textures (2026-12-16, agent default, not owner-approved)

- Decision: all 13 pack items (7 defence gadgets, Cracked Lifeline, Charm, Coil, Anchor, EMP Charge, Gadget Cell) get `item/generated` models that reuse a vanilla item texture, so they are not the missing-model cube. Original art is deferred to the texture workflow.
- Evidence: static check that every referenced vanilla texture exists in the 1.21.1 client resources jar (all 13 item and 3 block models pass). Not verified in a client (runtime client testing was authorized, not yet run).
- Rollback: delete `assets/cdg/models/item/*.json` for the 13 items.

### AD-019 update (2026-12-16)

Original 16x16 textures now exist for all 13 items, drawn from seven hand-made ASCII templates (shield, coil, plate, heart, orb, cell, charge) with per-item palettes; `tools/pack/make_item_textures.py` regenerates them (standard library only, no third-party art) and the item models now reference `cdg:item/<name>`. Reviewed on a native and 8x nearest-neighbour contact sheet only; no in-client check. Tiers of a gadget differ by colour, not shape. The three block models still use vanilla textures.
Block textures: original 16x16 faces for the Waystone Capacitor, Relay Gate and Rift Anchor from `tools/pack/make_block_textures.py` (standard library only); one texture per block applied to all six faces. Reviewed on a 12x nearest-neighbour sheet only; no tileability or in-client check, and no per-face variation (top/bottom/sides).

### AD-016 update (2026-12-16): destination choice

A Relay Gate now remembers a selected destination (index into the world gate list, saved with the block): sneak-use cycles to the next gate other than itself and shows its coordinates and dimension; a normal use goes to the selection, or to the next registered gate when nothing valid is selected. Evidence: 4 more RelayNetwork unit tests (118 total) and a GameTest (49 pass): a fresh gate has no selection, sneak-use selects another gate, a normal use arrives at it. Not built: gate names, a selection screen, ownership/teams. The selection is by list index, so it can point at a different gate after other gates are placed or removed.

## AD-020 Controlify is client-only (2026-12-16, agent default, not owner-approved)

- Decision: `pack/mods/controlify-controller-support.pw.toml` side changed from `both` to `client`. A dedicated-server boot failed on it with client-only class loads; a controller-input mod has no server role.
- Not applied (still open, see `docs/evidence/boot-triage-20261216.md`): Lithium vs Biomancy, Quad and its dependents, Copper Age Backport vs Vanilla Backport, Alshanex Familiars library class, Dramatic Doors recipe hook, wrong-loader jars. These remove or replace content, so they stay documented, not silently applied.
- Rollback: set `side = "both"` again.

## AD-021 Remove three mods the loader rejects (2026-12-16, agent default, not owner-approved)

- Decision: delete `better-combat-particle`, `boat-break-fix` and `typewriter-day-counter` from `pack/mods/` and refresh `pack/index.toml` with packwiz.
- Why: the first full server boot (`docs/evidence/boot-triage-20261216.md`) rejected them at load: `bc_particle` is a Fabric mod; `BoatBreakFix-Universal-1.0.2` and `vr_typewriter_daycounter_v1.2` are "for Minecraft Forge or an older version of NeoForge". They cannot load under any configuration on NeoForge 21.1.268, so they were never working content. The owner asked the agent to decide ordinary questions itself.
- Alternatives: keep and wait for NeoForge builds (none known); client-only flag (does not help, the client loader rejects them too).
- Rollback: `git revert` of this commit restores the three `.pw.toml` files and the index.
- Not changed: every other conflict in the evidence file (Lithium vs Biomancy, Quad, backports, Dramatic Doors, Steam 'n' Rails) stays documented, since those remove working content.

## AD-022 Remove five mods that crash the server boot (2026-12-16, agent default, not owner-approved)

- Decision: delete `lithium`, `copper-age-backport`, `quad`, `more-chests-variants-mcv` and `more-crafting-tables-mct` from `pack/mods/` and refresh the packwiz index.
- Evidence (`docs/evidence/boot-triage-20261216.md`): Lithium 0.15.4's `@Overwrite` of `FlowingFluid.canPassThrough` cannot narrow the protected access Biomancy's access transformer sets (mixin apply error at boot). Copper Age Backport registers `minecraft:copper_chest`, `copper_golem`, copper armor material and `copper_fire_flame` that Vanilla Backport already registers (duplicate registry keys, which caused a cascade of 20+ mod failures). Quad 1.2.9 declares Minecraft `[1.21,1.21.1)` and its `MinecartFurnaceMixin` finds no target on 1.21.1; More Chests Variants and More Crafting Tables require Quad.
- Choices: Biomancy kept over Lithium because it is gameplay content, Lithium is a performance optimisation; Vanilla Backport kept over Copper Age Backport (smaller conflict surface).
- Alternatives: pin other builds (none known for Quad); keep and accept a failing boot.
- Rollback: `git revert` of this commit.
- Still open: Dramatic Doors and Let's Do Compat recipe hook, Steam 'n' Rails sequenced-assembly recipes, Alshanex Familiars library class, Small Ships and DivineRPG.

## AD-023 Update familiarslib 1.7.1 to 2.0 (2026-12-16, agent default, not owner-approved)

- Decision: `packwiz update familiarslib` moved the pin from `familiarslib-1.21.1-1.7.1.jar` to `familiarslib-1.21.1-2.0.jar` (Modrinth version `9bQAzzox`, hash from packwiz).
- Why: Alshanex's Familiars v5.0 crashed the server boot with `ClassNotFoundException net.alshanex.familiarslib.item.camera.FamiliarPhoto`; a scan of the 1.7.1 jar found no `FamiliarPhoto` class, so the pinned library was too old for the pinned mod.
- Not verified: the 2.0 jar has not been booted; other mods that use familiarslib (if any) are unchecked. Evidence file: `docs/evidence/boot-triage-20261216.md`.
- Rollback: `git revert` of this commit.

## AD-024 Remove Let's Do Addon Compat; keep Dramatic Doors (2026-12-16, agent default, not owner-approved)

- Decision: delete `pack/mods/let-s-do-addon-compat.pw.toml` and refresh the index. Dramatic Doors stays.
- Evidence: the boot's datapack load aborted with `IllegalStateException: Not a JSON Object: null` in `RecipeManager ... $letsdocompat$interceptApply`. The failure persisted after Dramatic Doors was disabled (so it is not the cause) and moved on to the next stage only after the `letsdocompat-neoforge-2.3.1` jar was also disabled. An earlier note in the evidence file that blamed Dramatic Doors is corrected here.
- Cost: the compat glue between the Let's Do mods and other mods is lost until a fixed build exists.
- Rollback: `git revert` of this commit.

## AD-025 Two more client-only mods get side=client (2026-12-16, agent default, not owner-approved)

- Decision: `better-advanced-tooltips` and `lan-world-plug-n-play-mcwifipnp` set from `both` to `client` (PKG-004).
- Evidence: a static scan of every non-held jar's `neoforge.mods.toml` found five whose minecraft and neoforge dependencies are all `side="CLIENT"`: those two plus AppleSkin, Emojiful and Monsters in the Closet. The two changed are pure client features (tooltips, LAN sharing). AppleSkin, Emojiful and Monsters in the Closet stay `both` because they have server-side behaviour (saturation sync, shared emoji data, mob placement) that a client-only flag would drop.
- Not verified at runtime. Rollback: `git revert` of this commit.

## AD-026: Jetpack overheat lockout length (PVP-007)

- Status: agent default, not owner-approved. Spec fixes only "overheat after 30 s of flight in combat"; the lockout after overheating (10 s) and the 2x cooling rate out of combat are my defaults, held in `JetpackHeat.Config` so they can be changed without code edits to callers.
- Alternatives: fixed 30 s lockout (too punishing), no lockout until heat decays (stutter flight).
- Evidence: `JetpackHeatTest` (5 tests); unit suite 131 tests, 0 failures. Adapter for Iron Jetpacks / Create Jetpack not built; runtime unverified. Rollback: `git revert`.

## AD-027: Remove Abnormals Delight (datapack-load crash with Create)

- Status: agent default, not owner-approved.
- Evidence: a removal bisect (`tools/agent/mod_bisect.py --mode remove`, 4G heap, disposable server) reduced 586 candidate roots to one. Create + the five group-A add-ons + `abnormals_delight` (51 jars) reproduce the `IndexOutOfBoundsException` in `SequencedRecipe.initFromSequencedAssembly`; the same set without it (50 jars) booted to `Done`. The mod ships cutting/salvaging/cooking recipes and tags for Farmer's Delight; the exact mechanism that reaches Create is not identified.
- Alternatives: keep it and drop the five Create add-ons (loses far more content); keep both and wait for an upstream fix.
- Limits: not proven to be the only cause in the full ~1,100-jar pack; a full-pack boot is still required (unverified). It is a food-compat addon, so loss is small.
- Rollback: `git revert` of this commit restores `pack/mods/abnormals-delight.pw.toml`.

## AD-028: Remove Small Ships (dedicated-server crash)

- Status: agent default, not owner-approved.
- Evidence: Small Ships 2.0.2 (already the newest build per `packwiz update`) throws `ClassNotFoundException net.minecraft.client.gui.components.Renderable` while loading on a dedicated server (boot triage, `docs/evidence/boot-triage-20261216.md`). Marking it `client` would leave servers without its boat entities, breaking saves/worlds that use them. It is not named in the pack design doc or structure doc.
- Alternatives: keep and wait for an upstream fix; substitute another boat mod (no candidate vetted).
- Not changed: DivineRPG (also crashes the server boot, config read before spec) is **kept** because the design doc names it for Iceika, Arcana and Vethea; it needs an upstream fix, a compat workaround or an owner decision.
- Rollback: `git revert` of this commit restores `pack/mods/small-ships.pw.toml`.

## AD-029: Remove Supplementaries and Supplementaries Squared to keep DivineRPG bootable

- Status: agent default, not owner-approved; trades a decoration mod named in the pack design doc ("Supplementaries + Amendments", functional decoration) for DivineRPG, which the same doc requires for Iceika, Arcana and Vethea.
- Evidence: DivineRPG 1.10.10 calls Supplementaries' Moonlight config toggle (`SupplementariesLoader.rakedGravelEnabled`) from `BlockRegistry.<clinit>`, before the config spec is built, so mod construction aborts with `NullPointerException: Cannot get config value before spec is built`. Moonlight 3.9.6 (the newest) still fails; DivineRPG is already the newest build. A reduced dedicated-server boot with `cdg_core` + DivineRPG + its dependencies **without** Supplementaries reached `Done (4.95s)` and answered `cdg era get`. Dependents of Supplementaries: Supplementaries Squared (removed with it), Cultural Delights (already disabled in the disposable server), IDAS (optional). Moonlight Lib stays (other mods use it).
- Alternatives: drop DivineRPG instead (loses three realms); wait for an upstream fix; keep both (server cannot start).
- Not verified in the full pack. Rollback: `git revert` restores both manifest files. Revisit if DivineRPG or Supplementaries ships a fix.

## AD-030: Boss health scaling formula defaults (BOS-002)

- Status: agent default, not owner-approved. The spec calls the formula "a proposal to tune"; implemented as multiplier = 1 + 0.5 x (players - 1), counting at most 8 players, in `BossScaling.Config`.
- Property tested: per-player health load never exceeds the solo value, so a solo fight is not harder than a group's share (`PhysicsAndBossScalingTest`, 5 tests; unit suite 140 tests, 0 failures). UNIT-003's 1 J = 2.5 FE is in `PhysicsScale`.
- Not built: any boss adapter; runtime unverified. Rollback: `git revert`.

## AD-031: Assisted-mode warning multiplier (BOS-001)

- Status: agent default, not owner-approved. The spec says only "longer warnings"; `AssistedMode.WARNING_TIME_MULTIPLIER` = 1.5. All other BOS-001 numbers (50% health, 40% less damage, half loot rolls, 30 s Accord Sigil window) and the DRA-001 draught table come straight from the ledger.
- Evidence: `AssistedAndDraughtTest` (6 tests); unit suite 146 tests, 0 failures. No adapters built; runtime unverified. Rollback: `git revert`.

## AD-032: Remove Integrated Dungeons and Structures (IDAS)

- Status: agent default, not owner-approved. The first full-pack boot (owner-requested) failed at mod sorting: `idas` declares `supplementaries` as a mandatory dependency (range `*`), and Supplementaries was removed by AD-029. An earlier note calling it optional was wrong.
- Alternatives: restore Supplementaries (re-triggers the DivineRPG NPE); drop DivineRPG (design-doc dimensions). Removing IDAS loses only extra structures.
- Rollback: `git revert` restores the manifest entry (only valid together with reverting AD-029).

## AD-033: Remove Vertical Slabs Compat

- Status: agent default, not owner-approved. Found with a debugger on the full-pack boot: the pack `v_slab_compat:generated_pack` supplies `minecraft:loot_table/empty.json`, which duplicates the vanilla empty loot table and aborts datapack reload (`Adding duplicate key 'minecraft:loot_table / minecraft:empty'`). v4.0 is the latest version. Alternatives: keep it and block the file (no clean mechanism found). It only adds vertical-slab variants for other mods.
- Rollback: `git revert` restores the manifest entry.

## AD-034: Remove Delightful Creators

- Status: agent default, not owner-approved. Found with a debugger on the full-pack boot: Delightful Creators generates `cooking_fallback/<mod>/cooking/*` Create sequenced-assembly recipes from other mods' cooking recipes at load time. When the source recipe has an item that does not resolve, the generated recipe has air transitional/result items and Create throws `IndexOutOfBoundsException` in `SequencedRecipe.initFromSequencedAssembly`, aborting datapack reload. Observed id: `delightfulcreators:cooking_fallback/arsdelight/cooking/lightchee_tea` (a glass-bottle, 5-step recipe). This also explains the earlier Abnormals Delight finding (AD-027). Both mods are on their latest version.
- Cost: loses Create automation for Farmer's Delight (atlas tier III "Include", convenience only); no other mod depends on it.
- Rollback: `git revert` restores the manifest entry; keep Abnormals Delight and Ars Delight compat in mind.

## AD-035: Distant Horizons is client-side only (`side = "client"`)

- Status: agent default, not owner-approved. On the disposable full-pack server (24 GB host) Distant Horizons generated level-of-detail terrain for every dimension at start: with it the server thread stayed busy for minutes after `Done` and commands were answered only very late, at 7G it ran out of heap, at 10G the boot barely finished. Without it (jar absent from the server) the same ~1,114-jar pack reached `Done (218.224s)`, `cdg era get` -> Era 4 after `cdg era set 4`, and stopped gracefully.
- Effect: clients keep Distant Horizons (their own LOD generation); the dedicated-server ZIP does not ship it, so server-side LOD generation and server-to-client LOD streaming are lost.
- Alternatives: keep `both` and disable server-side generation via its config (untested); drop the mod.
- Rollback: set `side = "both"` again (`git revert`).

## AD-036: A "realm" for waystone discovery is any non-`minecraft` dimension (TRV-008)

- Status: agent default, not owner-approved. The spec says waystones in a realm link only after the player has entered it on foot but does not list the realm dimensions. The adapter treats every dimension outside the `minecraft` namespace as a realm; Overworld, Nether and End stay open.
- On foot = a `PlayerChangedDimensionEvent` that is not within 100 ticks of a waystone jump attempt (5 ticks for a rift jump). Visited realms are stored in player data (`cdg_realms_visited`). A waystone jump into an undiscovered realm is refused with a tooltip; hiding undiscovered realms from the waystone list is not built.
- Alternatives: an explicit dimension list in config (needs the final realm ids). Rollback: `git revert`.

## AD-037: Binding Ritual is delivered by a Binding Charter item (ANV-002)

- Status: agent default, not owner-approved. Occultism ritual recipes craft a result item from ingredients; they cannot transform a player's enchanted item in place, so "a pentacle around the anvil marks the item" is not expressible as one recipe. Design: an Occultism ritual (afrit pentacle, bound afrit book, realm-gem tag `cdg:realm_gems`, spirit-attuned crystal, paper, afrit essence) crafts a Binding Charter; used on a Draconic or better anvil it adds one binding credit to the item for 30 XP levels (anvil cost) and is consumed; incompatible enchantments combine only against credits, at most three bindings per item; ceilings still apply.
- The realm-gem tag is empty until the realm gems exist, so the ritual cannot be performed yet; the ritual recipe parses (reduced server boot with Occultism reached Done). The Enhanced Anvil's own `enable_unlimited_enchantments=true` stays; the pack hook cancels unmarked combinations.
- Rollback: `git revert`; ANV-002 would return to the earlier gate.

Correction (2026-12-17, to AD-037): the first commit of the Binding Charter ritual recipe and the empty `cdg:realm_gems` tag placed them under `companion/src/resources`, which Gradle does not package, so the earlier "recipe parses" claim was not evidence. They now live in `companion/src/main/resources/data/cdg/`. Verified properly: a reduced server boot with the valid recipe logs no error; a deliberately broken copy logs `Parsing error loading recipe cdg:ritual/craft_binding_charter`, proving the server reads it.

## AD-038: Draconic Anvil recipe uses Dragon's Breath in place of "dragon scale" (ANV-001)

- Status: agent default, not owner-approved. The Enhanced Anvil jar ships no recipe and Draconic Evolution has no dragon scale item. `cdg:draconic_anvil` crafts `enhancedanvil:enhanced_anvil` from an Arcane Anvil, 7 Draconium ingots and one Dragon's Breath. Era gating of the craft is not built (no recipe-gating mechanism exists in the pack yet).
- Evidence: reduced server boot with Enhanced Anvil, Draconic Evolution, Mekanism and Ars Nouveau parsed the recipe without error.
- Rollback: delete `companion/src/main/resources/data/cdg/recipe/draconic_anvil.json`.

## AD-039: Chrono Anchor numbers (ITM-001)

- Status: agent default, not owner-approved. The structure doc says "holds one chunk loaded for 1 hour, paid in FE" without amounts. Defaults in `ChronoAnchorRules`: 20,000,000 FE per hour, 40,000,000 FE buffer, activated by using the block. These are constants, not yet server config values (PKG-011 gap).
- Rollback: change the constants or `git revert`.

## AD-040: Realm gem elements for the three "Physical" realms (GEM-002)

- Status: agent default, not owner-approved. The structure doc's realm table lists Tropics, Bumblezone and Abyss with a "Physical" family (a status, not a gem element), but GEM-002 requires every gem to carry one of Fire, Frost, Shock, Arcane, Void, Temporal or Sonic. Defaults: Tropics Arcane (lush life magic), Bumblezone Sonic (buzzing), Abyss Frost (deep cold water). All other realms keep their documented family element; the Divine Twilight gem is Arcane (its Void half is Mortum only). All seven elements are carried by at least one realm (unit-tested).
- Rollback: edit `RealmGems.REALM_ELEMENTS`.

## AD-041: Remove Muffin's Thai's Delight so Apotheosis and Hostile Neural Networks can construct

- Status: agent default, not owner-approved. Evidence: in the full server set Apotheosis 8.9.0 and Hostile Neural Networks 6.6.0 abort mod construction with `NullPointerException: Trying to access unbound value: ResourceKey[minecraft:block / apotheosis:boss_spawner]` (and `hostilenetworks:sim_chamber`). The stack shows a mixin injected by Thai's Delight (`BlockEntityType.handler$...muffins_thaidelight$muffins$init`) copying a Placebo `DeferredSet` of valid blocks while the block registry is not yet bound. The same mods reach `Done` in reduced boots without it, and in the full set with Thai's Delight moved aside the unbound-value errors disappear (Alshanex Familiars then failed on a separate Familiars Lib class error). Apotheosis is core to gems and affixes (GEM-002), a food add-on is not.
- Alternatives: drop Apotheosis (loses affixes and gems); wait for a Thai's Delight fix; keep both (server cannot start). Muffin's Oven API is left in place.
- Not verified: a full boot to `Done` with Apotheosis present (the last attempt was killed by host low-memory protection). Rollback: `git revert` restores the manifest file.

## AD-042: Remove Productive Trees (incompatible with Productive Bees' Productive Lib)

- Status: agent default, not owner-approved. Evidence: Productive Trees 0.7.0 (latest 1.21.1 NeoForge build, March 2025) bundles Productive Lib 0.1.10 and its code uses `UpgradeableBlockEntity`; Productive Bees 13.13.0 (also in the pack) bundles Productive Lib 0.2.0, which no longer contains that class (jar listing of both bundled libs). JarJar selects the newer library, so Trees fails at construction with `ClassNotFoundException cy.jdkdigital.productivelib.common.block.entity.UpgradeableBlockEntity` (reduced boot with both present). Trees appears in the atlas/manifest rows only; no requirement or design section depends on it.
- Alternatives: downgrade Productive Bees to a build that bundles Productive Lib 0.1.x (loses Bees content/fixes); wait for a Trees update. Rollback: `git revert` restores the manifest file.

## AD-043: Heat hazard meter numbers (agent default, not owner-approved)

- Decision: the first hazard meter is Heat. It rises 4 per second while the player is in the Nether, falls 8 per second when safe, drains 20 per second under a countermeasure (Fire Resistance or a running Thermal Regulator), and at 100 hurts for 2 health per second. Constants live in `HazardMeter`; creative and spectator players are skipped.
- Rationale: the design doc names eight meters and their counters but gives no numbers. 25 seconds to fill gives a player time to react, and the Thermal Regulator and Fire Resistance counters follow the doc's Nether row.
- Alternatives: a config-driven table per realm (deferred until the other seven meters exist); damage scaled by exposure time. Rollback: remove `HazardEvents` and `HazardMeter`; the Thermal Regulator item then has no effect.
- Status: unit-tested rule and a GameTest of the meter and the counter; the damage is GameTested for Heat after the 60-tick spawn protection (an earlier same-tick attempt failed only because of that protection); Cold, Pressure, Darkness, Corruption, Sound, Temporal drift and Void are not built.

## AD-044: Cold, Sound and Pressure hazard meters (agent default, not owner-approved)

- Decision: `HazardKind` now has Heat (Nether), Cold (Iceika), Sound (Otherside) and Pressure (Abyss), all with the AD-043 meter numbers, checked once a second per player in the realm's dimension. Counters follow the design doc's realm table: Cold, Thermal Regulator; Sound, sneaking or Echo Damper; Pressure, Pressure Seal. At 100: Cold freezes for 2 health a second, Pressure drowns for 2 a second, Sound applies Glowing for 10 s ("detected").
- Rationale: the doc's realm table names these hazards and counters but no effects or numbers. Realm gear counters (Iceika armour, Hush plating, scuba and Bathic suits) belong to mods and items not present yet, so they are not counted.
- Alternatives: per-realm config table (deferred); Sound making mobs aggro instead of Glowing. Rollback: remove entries from `HazardKind`.
- Status: unit-tested kind/realm mapping; GameTest covers rise and the sneak, drain counters; effects at 100 untested; Darkness (Undergarden), Corruption (Voidscape), Temporal drift and Void are not built.

## AD-045: Darkness hazard meter, cleared by the Cleanse Injector (agent default, not owner-approved)

- Decision: `HazardKind.DARKNESS` (Undergarden) uses the AD-043 meter numbers. At 100 it applies the Darkness effect for 10 s. Its only counter is the Cleanse Injector, which clears the meter to zero. The doc lists "Rogdorium infusion, Cleanse Injector, Umbral gear" as counters; the other two need mod items and gear not yet defined.
- Alternatives: a passive Night Vision counter (not in the doc). Rollback: remove `DARKNESS` from `HazardKind`.
- Status: GameTest covers the rise and the cleanse; the Darkness effect at 100 and the realm detection are untested. Corruption, Temporal drift and Void are not built.

## AD-046: Arcane Dynamo numbers and Source bridge (agent default, not owner-approved)

- Decision: the Arcane Dynamo (ENG-003) turns Ars Nouveau Source into FE at 200 FE raw per Source with 10% loss (180 FE net), pulling up to 100 Source a second from adjacent Source stores and giving out up to 20,000 FE a tick from a 360,000 FE buffer. It reads Ars Nouveau 5.14.0's `CapabilityRegistry.SOURCE_CAPABILITY` and `ISourceCap.extractSource(int, boolean)` by reflection, so the companion mod needs no compile-time dependency on Ars Nouveau; any reflection failure disables the bridge.
- Rationale: the requirement asks for at least 10% loss and leaves output to balance; Botania's mana API (`velrondevs.botania.api.mana.ManaReceiver`) is receive-only in the jar listing, so mana is not supported (also no Source-to-mana path was added).
- Alternatives: compile against Ars Nouveau (needs a network-fetched Modrinth dependency and the Ars runtime on the GameTest server); config-driven numbers (deferred with the other balance tables). Rollback: remove `ArcaneDynamoBlocks.register` from `CdgCore`.
- Status: pure rules unit-tested; a GameTest covers conversion, the per-second cap and pushing FE to a neighbouring acceptor using a fake Source provider; verified in a reduced server boot (Ars Nouveau 5.14.0 plus cdg_core, 4 GB): a Source Jar set to 2000 Source next to a dynamo was drained and the dynamo filled to its 360000 FE cap (2000 x 180), and the arcane_dynamo and arcane_anvil recipes parsed with Ars present; Botania mana is not supported.

## AD-047: Remove Spellbooks of Twilight (server-incompatible)

- Decision: remove `pack/mods/spellbooks-of-twilight-iron-s-spells-x-the-twilight-forest-add.pw.toml` (Twilight Spellbooks 1.0.0, side "both"). The earlier "subset artifact" verdict (evidence update 24) was wrong for this mod only because the reduced set lacked Ace's Spell Utils; with its full closure (Twilight Spellbooks, Iron's Spells 'n Spellbooks, The Twilight Forest, Ace's Spell Utils, Curios plus cdg_core) the dedicated server still fails at mod construction: `Attempted to load class com/mojang/blaze3d/vertex/PoseStack for invalid dist DEDICATED_SERVER` while registering `net.redreaper.twilight_spellbooks.item.curios.spellbooks.fierySpellbook...`.
- Rationale: a client-only class reference in a common item class stops the whole server, and the pack needs a server ZIP. Marking it client-side only would desynchronise the item registry between client and server, so it cannot be shipped as a client-only mod either.
- Alternatives: wait for a fixed upstream build; keep it parked outside the server set. Rollback: `git revert` restores the manifest file.
- Evidence: reduced boot `twilight_spellbooks` (8 jars, 5 GB heap, fresh world), boot not reached.

## AD-048: Remove Reliquified Twilight Forest (needs a Relics class the pinned Relics no longer has)

- Decision: remove `pack/mods/reliquified-twilight-forest.pw.toml` (Reliquified Twilight Forest 0.5.3, the latest 1.21.1 NeoForge build). With its full closure (Reliquified Twilight Forest, Relics 0.12.13, OctoLib, The Twilight Forest, Curios plus cdg_core) the dedicated server fails while constructing `twilightforest`: the mixin `reliquified_twilight_forest.mixins.json:ChainBlockMixin` cannot attach because `it.hurts.sskirillss.relics.init.EffectRegistry` does not exist. Relics 0.12.13 and 0.12.1 (both checked in the jar listing) have no such class, so no 0.12.x Relics is expected to satisfy it.
- Rationale: the mixin failure stops the server, and the other Relics-based add-ons depend on the pinned Relics, so downgrading Relics below 0.12 would risk them. Reliquified Ars Nouveau and Reliquified Artifacts were not changed.
- Alternatives: pin a pre-0.12 Relics (not tested; risks the other add-ons); wait for an updated add-on. Rollback: `git revert` restores the manifest file.
- Evidence: reduced boot `reliquified_twilight_forest` (6 jars, 5 GB heap), boot not reached; the Alshanex Familiars boot with Familiars Lib 2.0 reached Done in the same session.

## AD-049: Corruption and Temporal drift hazard meters (agent default, not owner-approved)

- Decision: `HazardKind` gains Corruption (Voidscape) and Temporal drift (Chrono Dawn), using the AD-043 meter numbers (+4/s exposed, -8/s safe, -20/s countered, effect at 100). Corruption applies Wither for 5 s and is cleared by the Cleanse Injector (design doc: Cleanse Injector counters Corruption). Temporal drift applies Slowness II for 5 s; its design counters (Horologe gear, Stillglass, Return Kit) are not built, so nothing counters it yet. Void meter and Hazard Suits remain unbuilt; Rogdorium infusion and Vacuum gear (external mods) are not wired.
- Rationale: the structure doc (hazard table, lines 440-442) names these realms and counters but gives no numbers; reusing AD-043 keeps behaviour uniform and balance numbers can move to config later.
- Alternatives: lethal damage meters (rejected: effects keep deaths avoidable). Rollback: revert the enum entries.

## AD-050: Void hazard meter and Night Vision counter (agent default, not owner-approved)

- Decision: `HazardKind.VOID` (Voidscape; same AD-043 meter numbers) deals 2 magic damage a second at 100 and is countered while a Void Tether is worn (`cdg_tether_worn`). Night Vision now counters Darkness, as the hazard table lists. End edges are in the table but no realm id exists for them, so they are not wired; Vacuum gear (external) is not wired either.
- Rationale: the hazard table (structure doc lines 434-443) lists Void Tether as a Void counter and Night Vision as a Darkness counter.
- Alternatives: dimension-based End detection (needs a realm decision). Rollback: revert the enum entry and the two switch arms.

## AD-051: Hazard Suit design (agent default, not built, not owner-approved)

- Design: eight suits, one per `HazardKind`, each a chest-slot armour item with 0 armour points and an FE buffer (reusing the `GadgetCells.ENERGY` component). While worn with at least 1,000 FE, the suit counters its hazard (design doc: a powered gadget cuts the fill rate by 100%) and drains 1,000 FE per second; unpowered it counts as gear and halves the fill rate. Implementation plan: add a `HazardKind.suit` lookup in `HazardEvents.countered`, an `ArmorMaterial` with an empty defence map, and a shared armour-layer texture per suit.
- Why not built yet: eight suits need item models, an armour layer texture each and a recipe each, and the design doc gives no recipe or capacity numbers. Building it without those would add placeholder art in eight places. Half-rate gear countering (design doc: gear cuts fill by 50%) also needs a fractional meter, which `HazardMeter.next` does not support yet.
- Rollback: nothing implemented.

## AD-052: End edge counts for the Void meter (agent default, not owner-approved)

- Decision: the Void meter (AD-050) is also exposed in minecraft:the_end more than 1,000 blocks from the origin (the outer islands), since the hazard table lists "End edges" without a realm id or boundary. Rollback: remove `onEndEdge` from `HazardEvents`.

## AD-053: Remove NERB, Bits 'n Bobs and Kaleidoscope End (full-pack pre-loading errors)

- Decision: remove `not-enough-recipe-book-nerb`, `create-bits-n-bobs` and `kaleidoscope-end` from `pack/mods`. The full-pack boot (evidence update 31) stops in FML pre-loading: `biomancy` is declared incompatible with `nerb` (any version); `bits_n_bobs` 2.3.5 is incompatible with `tfmg` 1.2.2 or below (the pinned TFMG is 1.2.0, and TFMG Community Edition 1.3.3a lists the original TFMG as incompatible, so updating is a fork swap); `kaleidoscope_end` 1.1.3 needs `kaleidoscope_lib` 1.0.8+, which no manifest jar or Modrinth project provides.
- Rationale: NERB is an "Include (test)" performance extra (the recipe book is replaced by EMI anyway) while Biomancy is content; Bits 'n Bobs is a small Create add-on and TFMG is the content the structure doc names; Kaleidoscope End only adds End foods to Kaleidoscope Cookery. Each removal is reversible and none is named in the requirements ledger.
- Open: Quality API 1.9.0 (named in the requirements) needs `silver_lib` 1.2.1+, not found on Modrinth; CurseForge lookup needs a key, so it is unresolved. Structory Towers "not a valid mod file" is unresolved.
- Rollback: `git revert` restores the manifest files.

## AD-054: Remove the MineColonies Tweaks and Compatibility add-ons; pin Malfu Combat Animation 3.0

- Decision: remove `tweaks-addon-for-minecolonies` (MineColonies Tweaks 3.15) and `compatibility-addon-for-minecolonies` (MineColonies Compatibility 3.13) from `pack/mods`; change the Malfu Combat Animation pin from 3.1-1.21.1+ (`t2YSQBvl`) to 3.0 (`6kKftwaA`).
- Evidence: full server boot. Tweaks' mixin `AbstractEntityMinecoloniesRaiderMixin` fails (`@Shadow field envDamageImmunity` not found in MineColonies 1.1.1445-snapshot), which stops mod construction; Compatibility declares Tweaks 3.12+ as a required dependency. Malfu 3.1-1.21.1+ is the newest 1.21.1 NeoForge build but its declared version `3.1-1.21.1+` throws `IllegalArgumentException: Empty pre-release` before any mod loads, so no server can start with it; 3.0 loads.
- Rationale: both add-ons are optional MineColonies extras not named in the requirements ledger. A different Tweaks build might fit the snapshot (the pin is CurseForge, which I cannot list without a key) and can be retried.
- Rollback: `git revert` restores the three manifest entries.

## AD-055: Structory: Towers moves from `mods/` to `datapacks/` (Modrinth datapack file)

- Decision: replace `pack/mods/structory-towers.pw.toml` (the 1.0.17 `fabric/forge/neoforge/quilt` jar `Structory_Towers_26.2_v1.0.17.jar`, version `ziO4YIv1`) with `pack/datapacks/structory-towers.pw.toml` (the same release's `datapack` file `Structory_Towers_v1.0.17.zip`, version `uxUF2h4B`, sha512 recorded in the entry). The rights status (OD-011, "Ship, installer-only") is unchanged; this only changes which published file of the same release is installed. I did not read either file's contents.
- Evidence: a NeoForge 21.1.268 server stops in FML pre-loading with `Missing ModLoader in file (Structory_Towers_26.2_v1.0.17.jar)` / "is not a valid mod file" when the jar is in `mods/`. The Modrinth project is typed `mod` but publishes a separate `datapack` file for the same version number, with a near-identical size (488,685 versus 491,515 bytes).
- Unverified: the datapack has not been loaded by a server (the installer must place `datapacks/` where the server reads global datapacks, and the pack tools that glob `pack/mods` only, such as `rights_matrix.py`, do not see this entry).
- Rollback: `git revert` restores the jar entry.

## AD-055 amendment: install path is `config/paxi/datapacks/`

- The `datapacks/` folder at the pack root is not read by Minecraft, so the Structory: Towers datapack entry now lives at `pack/config/paxi/datapacks/structory-towers.pw.toml` (installed to `config/paxi/datapacks/Structory_Towers_v1.0.17.zip`, read by the pinned Paxi 5.1.3). Evidence: the update 39 boot logs `Found new data pack Structory_Towers_v1.0.17.zip, loading it automatically` and reaches `Done`. Whether its structures actually generate is unverified.

## AD-056: Remove GregTech CEu Modern, GregLink and LDLib2 (cannot boot on a dedicated server)

- Status: agent default, not owner-approved. Applies the constitution's rule for infeasible constraints: document a reversible equivalent and the affected requirements.
- Decision: remove `gregtech-ceu-modern`, `greglink` and `ldlib` from `pack/mods`. LDLib2 was only needed by GregTech (no other manifest jar depends on LDLib, checked from the mod descriptors).
- Evidence (boot-triage updates 29, 30, 38): GTCEu 7.0.2 stops mod construction on a dedicated server (`ClientLevel` loaded in `CommonInit.init`) with LDLib2 2.2.50, 1.0.35.a and 1.0.41; GTCEu 1.4.6 stops on a Create class the pinned Create does not have. The pack requires a bootable server ZIP.
- Affected: the structure doc's GregTech mentions (ore processing, chemistry tier, EU to FE) and UNIT-001/UNIT-002 text about GregTech's `eu-to-fe` setting become inapplicable for GregTech itself; the same tiers are covered by Modern Industrialization, Mekanism, Create: The Factory Must Grow and Create: Chemistry, which stay. Any KubeJS recipe or quest content that mentions GregTech items is unknown (a grep of `pack` for gtceu found only manifest entries).
- Alternatives: keep GregTech and ship an unbootable server (rejected); wait for a fixed GregTech build. Rollback: `git revert` restores the three manifest entries once a build boots.

## AD-057: Stillglass Vial counters Temporal drift (agent default, not owner-approved)

- Decision: `cdg:stillglass_vial` is a drinkable consumable (stack of 16, uncommon) that sets a 10-minute ward (`cdg_stillglass_until`, an expiry game tick on the player). While the ward lasts the Temporal drift meter is countered (-20 per second instead of +4), per the structure doc's hazard table (Stillglass consumables counter Temporal drift). Placeholder recipe: clock, 2 glass, glass bottle, quartz. Texture is the draught bottle recoloured (placeholder, self-reviewed only). Horologe gear and the Return Kit are not built.
- Rationale: the doc gives no duration, recipe or era; 10 minutes matches a Chrono Dawn visit. Duration is a constant in `StillglassVialItem`, not yet in a config.
- Rollback: delete the item, its registration and the `TEMPORAL` branch in `HazardEvents.countered`.

## AD-058: Hazard Suits built (agent default, not owner-approved; amends AD-051)

- Decision: eight chest-slot suits `cdg:hazard_suit_<hazard>` (heat, cold, sound, pressure, darkness, corruption, temporal, void). Each has 0 armour points, a 1,000,000 FE buffer (the `cdg:energy` component, standard item energy capability, so any FE charger works) and counters only its own hazard (-20 per second instead of +4) while it holds at least 1,000 FE, drawing 1,000 FE per second the meter is exposed. The doc says "one suit per realm hazard, FE-powered" and gives no numbers; capacity, drain and the placeholder recipe (iron chestplate, one hazard-themed item, redstone; shapeless) are my defaults.
- Amendment to AD-051: the half-rate effect of an unpowered suit is NOT implemented (it would need a fractional meter); an unpowered suit does nothing.
- Visuals: vanilla's leather armour layer tinted by a `dyed_color` default component per hazard, so no new armour art; the inventory icons are eight recoloured placeholders viewed enlarged by me only. Neither the worn rendering nor the icons have been seen in game.
- Not done: gear that cuts the fill rate by 50% (the other counters in the doc's list), suits for realms without a meter, and a config for the numbers.
- Rollback: delete `HazardSuits`, `HazardSuitItem`, the capability loop in `GadgetCells`, the registration in `CdgCore` and the suit branch in `HazardEvents.step`.

## AD-059: Horologe Circlet and Return Kit (agent default, not owner-approved)

- Decision: the last two Temporal drift counters from the structure doc's hazard table. `cdg:horologe_circlet` is helmet-slot gear (shares the Hazard Suit armour material, tinted gold) that cuts the Temporal drift rise by 50% (4 to 2 a second); this is the doc's "gear cuts the fill rate by 50%" rule, so `HazardMeter.next` gained a `riseReduction` overload (the decay and counter-drain numbers are unchanged). `cdg:return_kit` (stack of 4) clears the Temporal drift meter and teleports the user to their respawn point, or the world spawn when none is set. Placeholder recipes: circlet = 5 gold ingots and a clock; kit = ender pearl, clock, compass, paper.
- Rationale: the doc gives no numbers; the 50% figure comes from the doc's general countermeasure rule, the Kit follows its name. Not built: the other realm hazards' gear (Cinder, Iceika, Umbral gear etc. come from other mods), and cross-dimension return (the Kit uses the respawn dimension).
- Unverified: icons (self-reviewed placeholders), the worn Circlet rendering, teleport across dimensions in a real game.
- Rollback: delete the two items, their registrations in `HazardSuits`, the `riseReduction` call in `HazardEvents.step` and the overload in `HazardMeter`.

## AD-060: Survey Drone (agent default, not owner-approved)

- Decision: `cdg:survey_drone` (Era VI per the structure doc's gadget table: "maps a 512-block area and its ores, then returns"). Using it reports the most plentiful ores (top 12, ids and counts) in the loaded chunks of a 32x32-chunk (512-block) area centred on the user, with a 5-minute cooldown, and refuses below Era 6. It reads each chunk section's palette counts (`PalettedContainer.count`) instead of walking blocks, so a use costs about 25,000 palette reads and no per-block work. Placeholder recipe: iron, ender eye, redstone, compass.
- Rationale: the doc gives no range numbers beyond 512 blocks and no flight model; an item that reports instantly keeps tick work bounded and needs no entity. Only generated, loaded chunks are counted (the scan never forces generation).
- Not built: a flying drone entity, map drawing, a return trip, FE draw. Unverified: in-game output, icon (self-reviewed placeholder), and use against real worldgen ores. A GameTest now places a diamond ore in a loaded chunk and confirms the palette-count scan (`SurveyDroneItem.scan`) reports it (99 of 99 headless tests passed).
- Rollback: delete `SurveyDroneItem`, `SurveyDroneScan`, the registration in `GadgetItems`, and the model, recipe, texture and lang keys.

## AD-061: Dragon Bond Whistle maps to Dragon Mounts Remastered's Dragon Whistle (agent default, not owner-approved)

- Decision: do not build a second whistle. Dragon Mounts Remastered 1.9.2 (pinned in the pack) already ships `DragonWhistleItem`, `DragonWhistleHandler` and `DragonWhistleEvent`, a cooldown-based call for a player's tamed dragons that tracks dimension and distance. The structure doc's "Dragon Bond Whistle" (Era V, calls a bonded dragon from up to 256 blocks) is treated as satisfied by that item, per the rule to prefer existing mod integrations over duplicates.
- Evidence: class names and string constants in the jar only (no config key for range was found in the jar or `pack/config`); the real call range, recipe and Era gate are unverified. The 256-block figure is an unverified requirement until a runtime check.
- Follow-up if the range or Era gate is wrong: a KubeJS recipe gate (Era V) and, if the range cannot be configured, a small `cdg_core` wrapper item; this needs Dragon Mounts as a compile dependency.
- Rollback: build `cdg:dragon_bond_whistle` as a wrapper instead.

## AD-062: Colony Ledger and a compile-only MineColonies dependency (agent default, not owner-approved)

- Decision: `companion/build.gradle` gains the LDTeam Maven (`https://ldtteam.jfrog.io/artifactory/modding/`, group `com.ldtteam` only) and `compileOnly 'com.ldtteam:minecolonies:1.1.1445-1.21.1-snapshot'` (non-transitive), the same snapshot as `pack/mods/minecolonies.pw.toml`. It is not a runtime dependency, so GameTests still run without MineColonies. `cdg:colony_ledger` (Era II) lists the MineColonies colonies the user owns in the current dimension: id, name, citizens/maximum and centre. All MineColonies calls live in `ColonyLedgerBridge`, which is loaded only when `ModList` reports `minecolonies`. Placeholder recipe: book, compass, emerald, ink sac.
- Rationale: the structure doc says the ledger "shows every colony's stock, needs and trade routes"; stock and needs depend on request-system and warehouse calls that cannot be checked without running MineColonies, and "trade routes" has no matching MineColonies concept, so this first version reports only what the API plainly offers (`IColonyManager.getColonies`, `IColony.getName/getID/getCenter/getCitizenManager`, `IPermissions.getOwner`). The API sources were read from the published `-sources.jar`.
- Unmet or unverified: stock, needs and trade routes are not shown; the item was not run against a real colony (the GameTest runtime lacks MineColonies); icon is a self-reviewed placeholder. A Gradle online resolve (not `--offline`) is needed once on a fresh machine to cache the dependency.
- Rollback: remove the Maven block, the `compileOnly` line, the three `ColonyLedger*` classes, the `COLONY_LEDGER` registration and the model, recipe, texture and lang entries.

## AD-063: Blueprint Table and Field Lab deferred (agent default, not owner-approved)

- Decision: neither item is built now. ITM-001 stays partial for them.
- Blueprint Table (structure doc: "Turns Structurize scans into MineColonies build orders", one line, Era III): MineColonies already turns Structurize scans and its Build Tool placements into builder work orders through the Builder's Hut, so a pack block would duplicate a native workflow. Building one means calling MineColonies' work-order API for a builder hut and pairing it with scan files, and none of that can be exercised without running MineColonies (the GameTest runtime lacks it, and a full MineColonies boot is outside the 8 GB test limit with a world to build in). The Structurize jar exposes no `api`-named scan or blueprint classes to compile against the way MineColonies does, so the call surface would be guessed.
- Field Lab (structure doc: "Portable analysis kit for realm samples and genes", Era IV): the pack has no realm-sample or gene item, data model or recipe anywhere in the spec, so any implementation would be an invented system.
- Revisit when: the owner supplies the intended workflow, or a runtime test of MineColonies with a builder becomes affordable.
- Rollback: not applicable (nothing built).

## AD-064: Field Lab built as a provenance and realm-gem analyser (agent default, not owner-approved)

- Decision: supersedes the Field Lab part of AD-063. `cdg:field_lab` (Era IV) is used with a sample in the other hand and reports the sample's provenance from the existing PVP-010 tag (natural, replicated, synthetic, or an unreadable-tag line) and, for a realm gem, its realm and element. The report is `FieldLabItem.analyse`, a static method so a GameTest can exercise it. Placeholder recipe: iron, glass, copper, brewing stand.
- Rationale: the structure doc's "realm samples and genes" has no data model, but the pack already has realm gems (GEM-002) and an item provenance tag (PVP-010) that need a way to inspect them in play. This gives the kit a real, testable job without inventing a gene system. Genes are not implemented.
- Verification: unit and headless GameTests (100 of 100, including a Field Lab report test). Unverified: the in-game chat output and the icon (self-reviewed placeholder).
- Rollback: delete `FieldLabItem`, its `GadgetItems` registration, model, recipe, texture, lang keys and the GameTest.

## AD-065: Codex Lens built server-side as a block inspector (agent default, not owner-approved)

- Decision: `cdg:codex_lens` (Era II) used on a block reports its name and registry id (click-to-copy, for pasting into the Codex or EMI search box), its source mod and up to six tags (other namespaces first). Formatting is the pure `CodexLensLines`. Placeholder recipe: glass panes, book, stick.
- Rationale: the spec line "open its Codex and EMI entries" needs a client screen; no Codex or EMI API is on the build path and no client can be run here. The server-side inspector delivers the lookup step without inventing client code. Opening the screens directly is not implemented.
- Verification: unit tests (209, 0 failures) and headless GameTests (100 of 100; item and recipe load). Unverified: the chat output, click-to-copy and the icon (self-reviewed).
- Revisit when: a client run or an EMI compile-only dependency is available. Rollback: delete the item class, registration, model, recipe, texture, lang keys and test.

## AD-066: Blueprint Table built as a Structurize tool dispenser (agent default, not owner-approved)

- Decision: supersedes the deferral in AD-063. `cdg:blueprint_table` (Era III) is a plain block; used with an empty hand it gives the player whichever of Structurize's Scan Tool (`structurize:sceptersteel`) and Build Tool (`structurize:sceptergold`) they lack. Item ids are looked up in the registry at use time, so there is no compile dependency; it reports when Structurize is absent or the era is below III. Scans are placed with the Build Tool and built by a MineColonies Builder, which already turns blueprints into build orders. Placeholder recipe: paper, planks, compass.
- Rationale: the spec line "Turns Structurize scans into MineColonies build orders" is satisfied by the existing Structurize and MineColonies flow; the missing piece is a pack-specific, era-gated entry point. Item ids were read from structurize-1.0.840-1.21.1 (lang and item models). No custom build-order code, so nothing to break on MineColonies updates.
- Verification: pure test `BlueprintTableRulesTest` (210 unit tests, 0 failures); headless GameTests 100 of 100 (block, loot, recipe, model load). Not verified: the hand-out itself (Structurize is absent from the GameTest runtime), the textures (self-reviewed), the Builder flow.
- Rollback: delete the block classes, `CdgCore` registration, blockstate, models, loot table, recipe, textures, lang keys, the axe tag file and the test.

## AD-067: CAP-009 first slice, unbreakable gear becomes breakable (agent default, not owner-approved)

- Decision: once a second per player (the existing CAP-006 tick), any damageable item with the `minecraft:unbreakable` component in the main inventory, armour or offhand is stripped of it, unless the player is in creative mode. Logic is the pure `DurabilityCaps.shouldStripUnbreakable`; the walk is `CdgGameplayEvents.stripUnbreakable`.
- Rationale: CAP-009 says no item may be unbreakable without upkeep. The spec's "Unbreaking caps at X" has no value for X and the "drain FE per use instead" path needs a per-use hook with an FE source on arbitrary tools; neither is invented here. Stripping is the conservative, reversible subset: it removes true invulnerability from gear that carries the flag (mods, commands, loot).
- Not done: the Unbreaking level cap, the FE drain per use, items in containers or on the ground. The ledger row stays "In progress".
- Verification: `DurabilityCapsTest` (211 unit tests, 0 failures); headless GameTests 101 of 101 (a carried unbreakable pickaxe is stripped, a stone item is untouched).
- Rollback: delete `DurabilityCaps`, `stripUnbreakable`/`stripOne` and the call in `onPlayerTick`, and the two tests.

## AD-068: Creative and infinite items lose their recipes through a KubeJS script (agent default, not owner-approved)

- Decision: `pack/kubejs/server_scripts/creative_items_removed.js` calls `event.remove({ output: id })` for 112 creative or infinite item ids (creative energy cells, storage cells and disks, bins, tanks, motors, capacitors, upgrades and similar) found in the installed jars' `en_us.json` lang keys; the file is listed in `pack/index.toml` and `pack.toml`'s index hash was updated. `packwiz refresh` on a copy reproduced both hashes exactly.
- Rationale: STO-001 and CAP-010 forbid unlimited storage and creative items in survival. A name-pattern rule was rejected because it would hit decorative blocks such as the Create Casing "creative encased" family. The list is explicit and was filtered by hand: lang keys ending in `.help`, `.infinite` or tooltips, the Armourer's Workshop creative library, Botania's Infinite Fruit and Extra Botany's Infinite Wine (survival items), and The Bumblezone entries were left out.
- Not done: loot-table removal (LootJS part of CAP-010), items obtainable through other mod mechanics such as shop or ritual outputs that do not use recipes, the creative tab and commands (staying available to operators is intended). Ids that do not exist in the installed set are harmless but unconfirmed; the list was not re-run against registries in a booted server.
- Verification: static pack validation 1359 checked, 0 failed (Node syntax check passes); packwiz index parity. A full-set boot (9 GB, 1,118 jars) loaded the script in 0.041 s; KubeJS warned that 10 listed ids do not exist (three Extra Disks chemical items, Immersive Convergence creative energy source, Quarry Plus creative fuel module, five Steve's Carts creative parts), so they were removed from the list (102 ids remain). The remaining ids produced no warning. Not verified: that the recipes were actually gone in game.
- Rollback: delete the script and its index entry, refresh the index (`packwiz refresh`).

## AD-069: Creative-only items are stripped from generated loot by a global loot modifier (agent default, not owner-approved)

- Decision: `cdg:creative_strip` (`LootCreativeStrip`) removes every stack in the item tag `cdg:creative_only` from all generated loot. The tag lists the same 102 ids as the KubeJS recipe script, each with `required: false` so ids from absent mods do nothing. It is registered in `neoforge/loot_modifiers/global_loot_modifiers.json`.
- Rationale: finishes the loot half of CAP-010 without LootJS, whose 1.21 API I could not verify here; the companion mod already carries a global loot modifier (ENC-002), so this follows the same pattern and the tag is datapack-editable.
- Limit: the tag duplicates the script's id list, so the two must be edited together (a generator script is not committed). Items placed directly in structure chests by a mod's own code are not covered.
- Verification: headless GameTests 102 of 102 (modifier leaves ordinary loot alone; the tag loads). Not verified: removal of a real creative item from a real loot table, since none of those mods are in the GameTest runtime.
- Rollback: delete `LootCreativeStrip`, its serializer line, the tag, the modifier json, its entry in `global_loot_modifiers.json` and the test.

## AD-070: Energy unit configs shipped in the pack (agent default, not owner-approved)

- Decision: `pack/config/modern_industrialization-server.toml` sets `forgeEnergyPerEu = 1` (the mod's default is 10) and `pack/config/Mekanism/common.toml` sets `energyType = "FORGE_ENERGY"` (already the default, now explicit). Both files hold only the changed key; NeoForge fills the rest from defaults. Key names, defaults and ranges were read from the files a full-set boot generated in the disposable server. `packwiz refresh` regenerated `index.toml` and `pack.toml`.
- Rationale: UNIT-002 fixes these two values; GregTech's setting no longer applies (AD-056).
- Verification: static pack validation 1361 checked, 0 failed. Not verified: that MI reads the partial file and runs at 1 FE per EU (no machine was run).
- Rollback: delete the two files and run `packwiz refresh`.

## AD-071: Apothic enchantment cap config for Breach and Unbreaking (agent default, not owner-approved)

- Decision: `pack/config/apotheosis/enchantments.cfg` sets `minecraft:breach` Max Level 6 (Apothic default 10) and `minecraft:unbreaking` Max Level 10 (default 14). Only these two blocks are in the file; keys and format were read from the file Apothic generated in the disposable server. Unbreaking X is taken as 10 (vanilla's "originally 10" in the same file); the spec leaves X unspecified.
- Rationale: DMG-004 and the Breach/Unbreaking part of ENC-001 and CAP-009. `cdg_core` already overrides vanilla enchantment definitions (AD-009), but Apothic's own config can raise levels past a datapack definition, so both are set.
- Verification: static pack validation passes after `packwiz refresh`. Update: a later five-jar boot confirmed Apothic reads the partial file and applies Breach 6 and Unbreaking 10 (evidence update 51); play behaviour is still untested. Earlier: a boot to check it was killed by Claude Code's low-memory protection (about 2.5 GB free while the server ran); I stopped the leftover java process (PID 37716, started by my script), restored `server.properties` and the disposable config file, and did not retry.
- Rollback: delete the file and run `packwiz refresh`.

## AD-072: Spawner blocks pay FE per spawn from a nearby energy block (agent default, not owner-approved)

- Decision: `SpawnerEvents` handles `FinalizeSpawnEvent` for `MobSpawnType.SPAWNER`. It collects energy blocks (standard `Capabilities.EnergyStorage.BLOCK`, extractable) within `[spawner] searchRadius` (default 4, max 8) of the spawned mob and takes `[spawner] fePerSpawn` (default 500, 0 disables) in full from the first one that can pay (`SpawnerToll.pay`, pure). With no payer the spawn is cancelled. Both values are in `cdg-server.toml`.
- Rationale: CAP-012 says every spawner pays FE per spawn and a spawner without FE stops. The spec names no price, source or range, so a nearby energy block (battery, cell, cable-end buffer) is the least invented source; the price is a placeholder.
- Consequences: dungeon spawners in the wild are inert unless someone powers them. Mob farms that do not use spawner blocks (Mob Grinding Utils, Industrial Foregoing, Create farms) are not covered. The scan is at most 17x17x17 blocks per spawner spawn.
- Verification: unit tests (214, 0 failures) and headless GameTests (103 of 103): a spawner spawn with no energy nearby is cancelled, a natural spawn is untouched. Not verified: payment from a real energy block, real spawner blocks, Apothic Spawners behaviour.
- Rollback: delete `SpawnerEvents`, `SpawnerToll`, the `[spawner]` config section and the tests.

## AD-073: Just Dire Things Time Wand capped at 4x (agent default, not owner-approved)

- Decision: `pack/config/justdirethings-server.toml` sets `[time_wand] time_wand_max_multiplier = 4` (default 256) and `time_wand_fake_player_allowed = false` (default true), so clickers and other fake players cannot run it. The mod already charges `time_wand_rf_cost` (100) times the multiplier in FE and Time Fluid, so cost rises with speed without further code. Keys, defaults and the power-of-two note were read from the file the mod generated in the disposable server.
- Rationale: CAP-011 caps tick accelerators at 4x with FE cost rising with speed; this is the only accelerator the spec names.
- Not covered: "any similar item" from other mods (none identified), machine-speed upgrades, and generator burn multipliers (left at their defaults of 4).
- Verification: static pack validation after `packwiz refresh` (1362 checked, 0 failed, the TOML parses). Not verified: the mod honouring the partial file or the 4x limit in play.
- Rollback: delete the file and run `packwiz refresh`.

## AD-074: Distant Horizons thread budget and request rate in the pack config (agent default, not owner-approved)

- Decision: `pack/config/DistantHorizons.toml` sets `[common.multiThreading] numberOfThreads = 4` (default 8) and `[server] generationRequestRateLimit = 10` (default 20 per second per client). Keys were read from the file the mod generated in the disposable server.
- Rationale: DH-001 asks for the mod's own thread budget and a per-player rate limit. The two numbers are placeholders for a first pass.
- Not done: "pause below 18 t/s" (no such DH setting found in the generated config), Chunky pregeneration, DH-002 (ore leak test needs a client and Anti-Xray together). LOD Server Support stays unused.
- Verification: static pack validation after `packwiz refresh`. Not verified: DH loading the partial file or the effect on generation.
- Rollback: delete the file and run `packwiz refresh`.

## AD-075: JVM flags per performance preset as a tested table (agent default, not owner-approved)

- Decision: `tools/pack/jvm_presets.py` maps the five presets to heap sizes (Potato 5, Low 8, Medium 10, High 14, Ultra 28 GB; Ultra's spec range is 24-32) and returns the flags: G1GC with string deduplication (plus `ParallelRefProcEnabled` and `MaxGCPauseMillis=200`) for heaps up to 16 GB, generational ZGC (`-XX:+UseZGC -XX:+ZGenerational`) from 24 GB. Heaps of 17 to 23 GB are rejected because the spec does not cover them. `tests/pack/test_jvm_presets.py` has 5 tests (all pass).
- Rationale: PERF-003 needs the flags to follow the preset. No launcher profile writer or first-launch preset buttons (PERF-001, FancyMenu) exist yet, so this is the data they will read; it is not wired into any install.
- Not done: PERF-001 buttons, PERF-002 Lite profile, writing launcher profiles, the two extra G1 flags are my choice and not in the spec.
- Rollback: delete the module and its test.

## AD-076: Lite profile selector over the manifest (agent default, not owner-approved)

- Decision: `tools/pack/lite_profile.py` lists the mods a Lite install leaves out: manifest Side "Client only", Area not Performance, Library, Multiplayer & admin or Pack scripting, Decision not Core or Library, and a purpose text matching a cosmetic keyword list taken from the structure doc (animation, sound, particle, shader, Distant Horizons, menu, overlay and similar). Run against `mod_manifest.csv` it gives 45 mods (for example Battle Music, Not Enough Animations, Particle Rain, Smooth Gui). Run `python tools/pack/lite_profile.py` to see the list.
- Rationale: PERF-002 and the structure doc define the Lite profile by category, not by name, and the manifest has no cosmetic flag. A keyword rule over a purpose text is a first pass and can miss or over-include; the list needs a human read before any launcher profile uses it. Distant Horizons is client-only in the spec's Lite wording, but it is `Both` in the manifest (it also runs on the server), so it is not in this list and must be handled by the profile writer.
- Not done: building a Lite client ZIP or launcher profile, joining a full server with it (the acceptance check), PERF-001 buttons.
- Verification: `tests/pack/test_lite_profile.py` (5 tests; 10 pass with the JVM tests).
- Rollback: delete the module and its test.

## AD-077: FTB Quests chapter skeletons generated (agent default, not owner-approved)

- Decision: `tools/pack/gen_quest_chapters.py` writes 42 empty chapters and `chapter_groups.snbt` to `pack/config/ftbquests/quests/`: 24 era chapters (8 eras x Steward, Engineer, Adventurer, named from the structure doc's era headings), 16 realm chapters (the realm gem ids), `primordial_dragon` and `codex_and_settings`. Eras and realms sit in two chapter groups. Ids are the first 16 hex digits of a SHA-256 of the file name, so reruns are identical; the output is committed and a test compares the generator against the committed files. Values are comma separated because the repository's SNBT validator (nbtlib) needs commas, and FTB Quests accepts them.
- Rationale: QST-001 asks for the chapter count; quest content is a separate, large writing job that depends on era design and item ids, so the chapters hold no quests, rewards or dependencies yet. Icons and titles are placeholders.
- Verification: a five-jar boot (FTB Quests, FTB Library, FTB Teams, Architectury, FTB Filter System) logged "Loaded 3 chapter groups, 42 chapters, 0 quests, 0 reward tables" (the third group is FTB's default group); static pack validation 1406 checked, 0 failed; `tests/pack` 12 tests pass. Not verified: the in-game quest book, chapter order and icons.
- Not done: quests, tasks, rewards, the Codex book (QST-002), recipe labels (QST-003), EasyNPC compat.
- Rollback: delete `pack/config/ftbquests`, the generator and its test, and run `packwiz refresh`.

## AD-078: First Codex pages generated as a Patchouli book (agent default, not owner-approved)

- Decision: `tools/pack/gen_codex.py` writes a Patchouli book `cdg:codex` into `cdg_core`'s data (`data/cdg/patchouli_books/codex/`): `book.json`, four categories (Blocks, Items, Gadgets, Systems) and 42 entries, one per `custom_content.csv` row. Entry text is the row's description, era and kind; five rows whose built behaviour differs from the spec line (Codex Lens, Colony Ledger, Blueprint Table, Field Lab, Survey Drone) use a text describing what was built. Icons are the item itself when `cdg_core` has an item model for it, otherwise a book. Output is committed and a test compares the generator with the files.
- Rationale: QST-002 wants a Codex with a page per mechanic (about 90) plus the 16 module pages. The custom-content table is the one structured source of mechanics available, so it seeds the book; mechanic pages written from the master specification are a later, larger job. Patchouli is already in the pack.
- Verification: JSON validity and the generator test (13 tests in `tests/pack` pass); the dedicated server boots with Patchouli and the jar (Done), but Patchouli parses books on the client, so no entry has been loaded or rendered. Not verified: the book format against Patchouli 93, how it looks, and any way to obtain the book item (no recipe or quest reward gives it yet).
- Rollback: delete `data/cdg/patchouli_books`, the generator and its test.

- Update (same day, AD-078): the generator also writes one entry for each of the 67 era milestones in the structure doc (lines such as "**I-2 First Discipline.** ..."), in eight era categories, split into pages of at most 420 characters. The book now has 109 entries in 12 categories. The text is the structure doc's own, lightly cleaned of markup. Still missing: the 16 module pages and any mechanic not covered by a milestone line. Same verification limits as above.

- Update 2 (AD-078): the generator also reads the structure doc's "The 16 modules" table and its four realm tables, adding 16 Dragon module pages and 16 realm pages (attacks and counterplay; zones, bosses, conquest and survey). The book now has 141 entries in 14 categories. The page counts QST-002 asks for are now met in number (about 90 mechanics, 16 modules, 16 realms); the mechanic coverage is the 42 custom-content rows plus 67 era milestones, so some mechanics have no page of their own.

## AD-079: Every player is given the Codex once on first login (agent default, not owner-approved)

- Decision (amended the same day): `CodexGrantEvents` gives a Patchouli guide book with the `patchouli:book` component set to `cdg:codex` the first time a player places a MineColonies Town Hall (`minecolonies:blockhuttownhall`), as the structure doc's I-1 says; the first version gave it on login, which did not match the spec. Flag `cdg_codex_given` in the player's persistent data), only when Patchouli is loaded. Item and component are looked up in the registries by id, so there is no compile dependency; Patchouli 93's component type is `DataComponentType<ResourceLocation>` (read from its class signature). The book is dropped at the player's feet if the inventory is full.
- Rationale: the Codex pages (AD-078) need a way into the player's hands; structure doc I-1: "Placing the Town Hall gives the Codex". A recipe or quest reward can follow once quests exist.
- Verification: unit tests (214) and headless GameTests (103) passed on the login version; the Town Hall version compiles and was not re-run (Patchouli and MineColonies are absent from the GameTest runtime, so the handler returns early). Not verified: the grant itself, the component name `patchouli:book` (the class holds a "book" registration name), or the book opening to the Codex.
- Rollback: delete `CodexGrantEvents`.

## AD-080: Era lane chapters get two quests each from the structure doc's era table (agent default, not owner-approved)

- Decision: `gen_quest_chapters.py` now reads the era table at the top of the structure doc (entry gate, Steward, Engineer and Adventurer lane content, exit milestone) and gives each of the 24 era lane chapters two checkmark quests: the lane's content (subtitle shows the entry gate) and the era's exit milestone, which depends on the first. 48 quests in all. Realm, Primordial Dragon and Codex chapters stay empty. Quests have no rewards and no real tasks, only a checkmark.
- Rationale: QST-001 needs chapters; the table is the one place the spec ties lane content to eras, so the quests mirror it without inventing tasks. Real tasks and rewards need item ids and balance work that belong with the era design.
- Verification: a five-jar boot (FTB Quests, Library, Teams, Architectury, Filter System) logged "Loaded 3 chapter groups, 42 chapters, 48 quests, 0 reward tables"; static pack validation 1406 checked, 0 failed; `tests/pack` 14 tests pass. Not verified: the quest book in game, positions, quest dependencies drawn correctly.
- Rollback: restore the AD-077 generator output (empty chapters) and run `packwiz refresh`.

- Update (AD-080): the 16 realm chapters also get a Conquest quest and a Survey quest each, from the structure doc's four realm tables (boss and zone lists in the subtitle, the conquest and survey conditions in the description), 32 more checkmark quests. A five-jar boot logged "Loaded 3 chapter groups, 42 chapters, 80 quests, 0 reward tables"; validation 1406 checked, 0 failed; 15 pack tests pass. The Primordial Dragon and Codex chapters are still empty.

- Update 2 (AD-080): the Primordial Dragon chapter now holds 16 module quests (4 x 4 grid, tier and phase in the subtitle, the module's counterplay in the description) and the Codex chapter one "Open the Codex" quest. All 42 chapters now carry quests: 97 in total, confirmed by a five-jar boot ("Loaded 3 chapter groups, 42 chapters, 97 quests, 0 reward tables"); validation 1406 checked, 0 failed. Every quest is still a plain checkmark with no reward.

- Update (AD-075): `jvm_presets.PRESETS` now also holds the PERF-001 preset values from the structure doc (system RAM, heap, render and simulation distance, Distant Horizons radius, shader level, texture cap, Lite profile) as data, with a test that the heap column matches the flag table and grows with the tier. Still no FancyMenu buttons or launcher profile applies them (PERF-001 stays open); Low's Distant Horizons and shader values are read as off because the spec names none.

## AD-081: Era I lane quests use item tasks (agent default, not owner-approved)

- Decision: the content quests of the three Era I lane chapters get item tasks instead of a checkmark: Steward (Town Hall, Builder and Farmer huts, Cooking Pot), Engineer (Andesite Alloy, Water Wheel, Mechanical Press, Sophisticated Storage chest), Adventurer (Iron's Spells scroll, Apotheosis gem). Every item id was found in the item models of the installed jars. All other quests stay checkmarks.
- Rationale: Era I has no gate and its content is cheap and well defined; later eras need design before real tasks.
- Verification: five-jar boot loaded 97 quests with no FTB Quests error (Create, Sophisticated Storage and MineColonies were not in that boot, so the item ids were not resolved in game); validation 1406/0; 16 pack tests pass.
- Rollback: empty `ITEM_TASKS` in `gen_quest_chapters.py` and regenerate.

- Update (AD-081): Era II lane quests also get item tasks. Steward: University hut, Iron Coin, Trading Core. Engineer: Brass Ingot, Steel Ingot, Metallurgic Infuser, Energizing Orb, Item Pipe, Energy Pipe. Adventurer: Novice Spell Book, empty Book of Binding. Ids checked against jar item models; the Marketplace hut and a CreateColonies item had no matching model and were left out. Boot loaded 97 quests without error; validation 1406/0; pack tests pass. Item ids not resolved in game.

- Update 2 (AD-081): item tasks added for Era III Steward (guard tower, archery hut) and Engineer (AE2 controller, Ultimate control circuit, MI bronze boiler, PneumaticCraft drone, CC computer, Integrated Dynamics variable), Era IV Engineer (draconium ingot, wyvern core), Era V Steward (Mechanic hut) and Engineer (antimatter pellet), Era VIII Engineer (Ad Astra tier 1 rocket). Ids come from jar item models; where none matched (Mekanism fission parts, GregTech, Draconic core) the item was omitted. Adventurer lanes of Eras III-VIII, Steward lanes of IV and VI-VIII and the Era VI-VII Engineer lanes stay checkmarks, as do all exit milestones. Boot 97 quests, no error; validation 1406/0.

## AD-082: Every quest pays XP points as a placeholder reward (agent default, not owner-approved)

- Decision: each of the 97 quests has one `xp` reward: 500 points for exit milestones, 300 for realm Conquest, 100 for everything else. The numbers are placeholders in `XP_DEFAULT`/`XP_REWARD` of `gen_quest_chapters.py`. XP carries no progression gate or ceiling risk, so it is the safest reward until item and currency rewards are balanced (Lightman's Currency, realm materials).
- Verification: five-jar boot loaded 97 quests without error; the log does not count rewards, so that they parsed as XP rewards is unconfirmed. Validation 1406/0, pack tests pass.
- Rollback: remove the `rewards` line from `quest_text` and regenerate.

- Update 3 (AD-081): companion items (`cdg:`) added as tasks where an era's lane names them: Codex Lens and Colony Ledger (Era II), Expedition Beacon, Gadget Cell, Heat Hazard Suit and Grapple Coil (Era III), Aegis Nullifier I and Kinetic Dampener I (Era IV), Primordial Alloy and Arcane Anvil (Era V). Era assignment follows the Era each item is gated to in the code or my reading of the structure doc, not an exhaustive check. Boot 97 quests, validation 1406/0.

## AD-083: The Dragon Whistle is gated to Era V by a right-click event (agent default, not owner-approved)

- Decision: `WhistleGateEvents` cancels `PlayerInteractEvent.RightClickItem` for any `dmr:dragon_whistle*` item while the world's era (`EraData`) is below V, with an action-bar message (`cdg.whistle.too_early`). The rule is pure (`WhistleGate`). This implements the Era gate left open in AD-061; the range and recipe are still the mod's own and unverified.
- Evidence: unit tests 216 run, 0 failures (two new in `WhistleGateTest`); item ids `dmr:dragon_whistle.<colour>` seen as model names in the jar, so the base item id is assumed to be `dmr:dragon_whistle` and the prefix match covers both. The event was not exercised in a GameTest or a client; whether the mod's whistle handles use through another event is unknown.
- Rollback: delete `WhistleGateEvents`, `WhistleGate`, the test and the lang line.

## AD-084: FTB Essentials player teleport commands are switched off (TRV-007, agent default, not owner-approved)

- Decision: `pack/config/ftbessentials.snbt` sets `teleportation.{back,home,rtp,spawn,tpa,warp}.enabled = false`, as TRV-007 requires ("/home /warp /spawn /back /tpa /rtp off for players"). Admin commands (`/tpl`, `/tpx`, `/tp_offline`) and the other FTB Essentials utilities are left on. Values are comma separated so the repository's nbtlib check accepts the file.
- Evidence: a five-jar boot (FTB Essentials, Library, Teams, Ranks, Architectury) rewrote the file with `enabled: false` for all six commands; validation 1407 checked, 0 failed. Not checked: that the commands are really refused in game, and the other TRV-007 sources (Tempad, Mekanism teleporters, Iron's Spells, Ars Nouveau, Ad Astra, Compact Machines) which are still unhandled.
- Rollback: delete the file and run `packwiz refresh`.

## AD-085: Powered tools pay 50 FE per block instead of wearing (CAP-009, agent default, not owner-approved)

- Decision: `FeUpkeepEvents` on `BlockEvent.BreakEvent`: when a non-creative player's main-hand tool is damageable, already worn and has an item energy capability that can pay `[upkeep] fePerUse` (default 50, 0 disables), it pays that FE and is repaired by 1 point, cancelling the wear the break is about to cost. Combined with AD-067 (unbreakable gear becomes breakable) and the Unbreaking cap (AD-071), "no item is unbreakable without upkeep" now has an FE route for tools that store FE.
- Limits: only block breaking is covered (no attacks, no armour, no other tool uses); a tool at 0 wear still takes one point on its first use; whether any pack tool both stores FE and is damageable is not checked. 50 FE is a placeholder.
- Evidence: 218 unit tests, 0 failures (two new in `FeUpkeepTest`); the event was not run in a GameTest or in game.
- Rollback: delete `FeUpkeepEvents`, `FeUpkeep`, its test and the `[upkeep]` config entry.

- Update (AD-076): I reviewed the 45-mod Lite list by reading the names and kept six in Lite through a `KEEP` set: Certain Questing Additions (quest content), Reese's Sodium Options, Better World Loading, Lighty, Sodium Shadowy Path Blocks and Euphoria Patches (options, loading, lighting or shader-compat fixes). The list is now 39 mods, checked by name only, not by each mod's page or behaviour. No Lite ZIP is built and no join test has run.

## AD-086 — Gold coin quest rewards (2026-12-19)

- **Decision:** Exit milestone quests pay 2 and Conquest quests pay 1 Lightman's Currency gold coin on top of XP (40 reward entries; `COIN_REWARD` in `tools/pack/gen_quest_chapters.py`). Also added item tasks for the remaining era lanes (AD-081).
- **Alternatives:** XP only (no economy link); loot-table rewards (needs reward-table design).
- **Rationale:** Ties quest progress to the Era II trade economy. Placeholder balance, not owner-approved.
- **Evidence:** Small boot loads 42 chapters / 97 quests with no error. The item reward key layout (`item`, `count`) matches strings in the ItemReward class, but the reward is not confirmed to pay in game.
- **Rollback:** Empty `COIN_REWARD` and regenerate.

## AD-087 — Boss arena death return (BOS-004) (2026-12-19)

- **Decision:** `[bossArenas] arenas` in the server config lists arenas (`id|dimension|min|max|entrance`). `BossArenaEvents` cancels a player death inside one, restores full health, teleports the player to the entrance (inventory untouched) and heals and de-targets every hostile mob inside. Empty by default, so nothing changes until arenas are configured.
- **Alternatives:** Corpse or grave mod (conflicts with "gear returns"); discarding the boss (would not respawn without a spawner).
- **Rationale:** No arena system exists yet; a config box is the smallest reversible design. Arena coordinates await boss structures.
- **Evidence:** `BossArenasTest` (4 tests); unit suite 222/0. Not exercised in a GameTest or in game.
- **Rollback:** Leave the arena list empty or delete `BossArenaEvents`.

## AD-088 — Remove Eternal Starlight's Delight (2026-12-19)

- **Decision:** Removed `eternal-starlight-s-delight.pw.toml` (Modrinth YylITkmH, versions 1.5.0 and 1.4.0 both tested) from the pack.
- **Problem:** Its `RecipeManager.apply` injection calls `HashMap.containsValue` once per recipe over the whole recipe set. With the pack's 174,869 recipes that is quadratic; the server main thread sat in it for more than 12 minutes (thread dump, 1.5.0) and more than 3.5 minutes without finishing (thread dump, 1.4.0) after "Loaded recipes".
- **Evidence:** Without it the same 1,117-jar set reaches `Done (207.650s)` (evidence update 53).
- **Alternatives:** Keep and wait (unbounded startup for every player); older versions (1.4.0 has the same hook); patch the mod (not ours to redistribute).
- **Rationale:** It is a Farmer's Delight compatibility add-on for Eternal Starlight; the realm itself and Farmer's Cutting: Eternal Starlight stay. Catalog and rights lists are kept for provenance.
- **Rollback:** Restore the `.pw.toml` and refresh the index if the author fixes the hook (retest with a full boot).

## AD-089 — Accept the post-start server-thread stall for now (2026-12-19)

- **Decision:** Keep WorldEdit 7.3.8 and MEGA Cells 4.11.0. The stall they cause after `Done` (evidence 56: block-state map and recipe compression scan on the server thread) is recorded as a known start-up cost, not fixed. Agent decision, not owner-approved.
- **Alternatives:** Remove WorldEdit (tested: the stall remained because of MEGA Cells); remove MEGA Cells (a core AE2 storage extension); wait for upstream fixes (MEGA Cells 4.11.0 is already the newest release).
- **Rationale:** Neither mod can be dropped without losing content or an admin tool, and removing one does not fix the delay. The cost is one time per server or world start and was measured on a 8 GB-heap disposable server only; it is not measured on a client.
- **Re-test:** Re-measure time from `Done` to the first answered command after any change to either mod or to the recipe count. Revisit if a client join test shows a long freeze.
- **Rollback:** Add an AD that removes or replaces the mod.

## AD-090 — Crafted route for Cataclysm boss ingots (BOS-005) (2026-12-19)

- **Decision:** `pack/kubejs/server_scripts/boss_materials_craft.js` adds shapeless recipes for the five Cataclysm boss ingots (ignitium, witherite, cursium, enderite, black steel): 3 netherite ingots + 2 diamond blocks each, id `cdg:bos005/<name>_without_the_fight`.
- **Alternatives:** Lightman's market trades (trader data format unverified without a game); colony expedition rewards (no expedition loot design yet).
- **Rationale:** Smallest verifiable slice of BOS-005 ("a costlier craft"). Placeholder balance, agent default, not owner-approved. The market and expedition routes stay open.
- **Evidence:** Static validation 1407/0 (JavaScript syntax only). The recipes are not run in a KubeJS boot or in game; the item ids were checked against the jar item models.
- **Rollback:** Delete the script.

## AD-091 — Server-side draught reveal (DRA-002) (2026-12-19)

- **Decision:** `DraughtRevealEvents` re-sends, every 100 ticks while a draught lasts, the real block state of each ore tagged `c:ores/<family>` for the tier's families inside the tier's spherical radius, using block-update packets. Beyond the radius nothing is sent.
- **Alternatives:** Client-only highlight (cannot see ores an anti-xray plugin hides from chunk data); resend the original chunk when the effect ends (not built).
- **Rationale:** DRA-002 requires that with Anti-Xray on, a draught reveals real blocks only inside its radius. The anti-xray mod's own API was not read; the packets carry the true state either way.
- **Limits:** The highlight through stone is client work and not built. Revealed blocks stay true on the client until their chunk is sent again. Not tested together with the Anti-Xray mod.
- **Evidence:** GameTest `draughtRevealsOnlyNearbyOresOfItsFamilies` (iron ore 5 blocks away found; 30 blocks away, and a diamond ore, not found); GameTests 105/105.
- **Rollback:** Delete the class.
