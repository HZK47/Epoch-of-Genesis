# First full-pack server boot triage (2026-12-16)

Status: **HEADLESS BOOT FAILED - pack does not start.** Disposable root-local server `.tmp/prod-server` (NeoForge 21.1.268, 6G heap, 1,144 jars, `cdg_core` rebuilt from `295a6ce`). Tool: `tools/agent/boot_triage.py` (moves jars aside in `.tmp/disabled-mods`, never touches `pack/`).

## Root causes found (real, reproduced)

| Mod(s) | Failure | Likely fix (owner/agent decision pending) |
|---|---|---|
| Lithium 0.15.4 + Biomancy 2.9.11.2 | Biomancy's access transformer makes `FlowingFluid.canPassThrough` protected; Lithium `@Overwrite` private cannot narrow it. Mixin apply error at boot. | Drop Lithium or Biomancy (Biomancy is already a manifest conflict with Not Enough Recipe Book). |
| Quad 1.2.9 | Declares Minecraft `[1.21,1.21.1)`; `MinecartFurnaceMixin` finds 0 targets on 1.21.1. | Needs a real 1.21.1 build; only one candidate exists. |
| More Chest Variants, More Crafting Tables (+1.21) | Require Quad. | Same as Quad. |
| bc_particle (Fabric), BoatBreakFix, vr_typewriter_daycounter | Wrong loader (Fabric or old Forge). | Replace or drop. |
| Dramatic Doors 3.3.2 | Its `letsdocompat` recipe mixin throws `Not a JSON Object: null` and aborts datapack load. | Drop or find a fixed build. |
| Apotheosis 8.9.0, Hostile Neural Networks | `Trying to access unbound value` (block registered too late) at construction. | Version check / dependency order. |
| Productive Trees, Twilight Spellbooks, DivineRPG, GregTech (gtceu) and others | Class or registry errors at construction (missing library class, duplicate registration, client-only classes on a dedicated server). | Per-mod review; several look client-only. |

The triage loop disabled **51 jars** in the disposable server. Many are cascade victims (a dependent whose parent was disabled), so this list is evidence of where to look, not a verdict on each mod. After the last round the boot reached datapack load and then failed on a Create sequenced-assembly recipe (`IndexOutOfBounds` in `SequencedRecipe.initFromSequencedAssembly`), probably a knock-on of the disabled mods.

## Not verified

No world was created; nothing about Curios slots, waystones, loot, villagers or `cdg_core` in the full pack has been observed. `release.json` stays `promotable:false`.

## Next actions

1. Decide the pack conflicts above (agent default: keep content mods, drop performance mods Lithium/ModernFix-class first).
2. Re-run `python tools/agent/boot_triage.py` after each manifest change until the server prints `Done`.
3. Then verify `cdg_core` in the full pack and generate configs for ENC-003.

## Update: registry-stage root causes (later rounds)

- Copper Age Backport duplicates content that another backport mod also registers (`minecraft:copper_chest`, `copper_golem`, copper armor material, `copper_fire_flame`): `Adding duplicate key ... to registry`. Most of the 23-mod registry-stage failures were `unbound value` fallout from this. Agent default for the test server: disable Copper Age Backport and keep Vanilla Backport. Pack decision still pending.
- Alshanex Familiars: `ClassNotFoundException net.alshanex.familiarslib.item.camera.FamiliarPhoto` (library class missing).
- Controlify and Small Ships load client-only classes on a dedicated server; they belong in the client pack only.
- DivineRPG's Supplementaries compat reads a config before it is built (`Cannot get config value before spec is built`).
- A final re-run was stopped by the system for low memory; its orphaned server process was stopped by PID. The boot has still never reached `Done`, so the result remains HEADLESS BOOT FAILED.

## Update 2: mod loading now passes; datapack load still fails

With the root causes above disabled in the disposable server only (Lithium, Quad, More Chest Variants, More Crafting Tables, Dramatic Doors, Let's Do Compat, the three wrong-loader jars, Copper Age Backport, Alshanex Familiars, Controlify, Small Ships):

- Mod construction and registry phases **pass** (no `has failed to load`).
- At 5G heap the datapack load ran out of memory (`OutOfMemoryError: Java heap space`). 7G got past that; the pack needs at least about 7G on a server.
- Let's Do Compat's recipe hook (`letsdocompat ... interceptApply`) threw `Not a JSON Object: null`; disabling it moves the failure on.
- Datapack load then fails with `IndexOutOfBoundsException` in Create `SequencedRecipe.initFromSequencedAssembly` (a sequenced-assembly step recipe with no ingredients). A static scan of every non-held mod jar found no sequenced-assembly recipe with an empty step, and `kubejs`/`datapacks` hold none, so the recipe is not yet identified. Next: add a debug mixin-free probe (run with `-Dlog4j` recipe-id logging) or bisect the Create add-ons.
- Still never printed `Done`. `cdg_core` untested in the full pack.

## Update 3: the Create sequenced-assembly failure is in group A

- Disabling TFMG and Create Optical (the only non-core step types) did **not** change the failure.
- Disabling group A (Steam 'n' Rails, Modular Golems, Create Food, Delightful Creators, Garnished; 5 jars, the five biggest sequenced-assembly providers) in the disposable server let the datapack load pass the failure: `RecipeManager: Loaded 158555 recipes`. So the offending recipe is in one of those five. A static scan found no empty step in their JSON, so the fault is probably a recipe whose ingredient is dropped at load (a tag or item from a mod that is not present). Next: disable them one at a time, or log the recipe id.
- The server runs for these steps took longer than 420 s at 7G (recipe generation alone: Sawmill 20 s, 44,752 recipes); a full boot needs a window of at least 900 s.
- A 900 s boot attempt was stopped by the system for low memory (about 13 GB was free before and after; the 7G server plus the Windows commit load is too heavy while other tools run). Its orphan was stopped by PID. Not restarted.
- The server still has never printed `Done`; `cdg_core` remains untested in the full pack.

## Update 4: static ranking of the group-A suspects

Ingredient shapes in the five group-A mods' sequenced-assembly steps (scan of the jar JSON, no runtime):
- **Steam 'n' Rails 0.3.0-beta.2:** 314 `create:deploying` steps (e.g. `track_birch.json`) put an **array of alternatives** (`[{"tag":"c:nuggets/iron"},{"tag":"c:nuggets/zinc"}]`) where Create 6.0.10 expects a single ingredient object. Garnished `phantom_steak.json` has one such step. This is the prime suspect for the `IndexOutOfBounds` (an ingredient that decodes to nothing).
- Delightful Creators `mushroom_rice.json`: a `children`-compound ingredient (2 steps), a secondary suspect.
- The rest of the shapes (`item`, `tag`, fluid) are normal Create forms.
- Next run (needs free memory): disable Steam 'n' Rails alone and boot; if it passes, record the pack decision (drop, pin another build, or patch via datapack override).

## Update 5: decisions applied and what remains

Applied to the manifest (agent defaults, each reversible): AD-020 Controlify client-only; AD-021 three wrong-loader mods removed; AD-022 Lithium, Copper Age Backport, Quad, More Chests Variants, More Crafting Tables removed; AD-023 familiarslib 1.7.1 to 2.0; AD-024 Let's Do Addon Compat removed (Dramatic Doors kept: the earlier suspicion was wrong, the failure persisted without it).

Not applied: Small Ships (`ClassNotFoundException net.minecraft.client.gui.components.Renderable` on a dedicated server) and DivineRPG (its Supplementaries compat reads a Moonlight config before the spec is built) are both already at their newest builds per `packwiz update`, so no pin fix exists. Boss Checklist: DivineRPG Addon depends on DivineRPG. Steam 'n' Rails remains the suspect for the Create sequenced-assembly crash. These need either an upstream fix, a different mod, or the owner's call to drop them.

Nothing here has been boot-verified; the server has never printed `Done`.

## Update 6: minimal-set dedicated-server boot PASSED (cdg_core verified loading)

To get real-server evidence without the 7G full pack, the disposable server ran with only `cdg_core` (rebuilt from `dc2b281`'s code), Curios 9.6.1, Waystones 21.1.48, Balm 21.0.68, Architectury 13.0.12 and Cloth Config 15.0.140, at a 3G heap, 240 s window, process-tree cleanup by `run_headless.py`.

- Result: `Done (5.417s)!`, 0 `ERROR` or `Exception` lines (client-dist warnings aside), `Core 0.0.0-bootstrap (cdg_core)` listed, `Curios API: Loaded 12 curio slots` and `Loaded 1 curio entities`, Balm registered `waystones:common` (37 properties).
- Tier: HEADLESS DEDICATED-SERVER BOOT of the minimal set passed. Not a full-pack result: the full pack still never printed `Done`, and no player joined, no world interaction was driven (no commands were sent), so gameplay behaviour in a real world remains unverified.
- The full mods folder was restored afterwards (`mods` = the 1,100-jar set, heap back to 7G).

## Update 7: console commands against the minimal-set dedicated server

`tools/agent/server_commands.py` (bounded: 240 s to `Done`, 8 s per reply, graceful `stop`, then process-tree kill) booted the same minimal set (3G) and sent console commands. Replies, from `.tmp/server-commands.txt`:

| Command | Server reply |
|---|---|
| `cdg era get` | `The world is in Era 1` |
| `cdg era set 3` | `The world is now in Era 3` |
| `cdg era get` | `The world is in Era 3` |
| `cdg era route nonexistent` | `Route refused: unknown route` |
| `cdg rift` | `A player is required to run this command here` |
| `cdg era set 99` | `Integer must not be more than 8, found 99` |

Shutdown was graceful. Verified: command registration, EraData persistence within a run, route refusal and argument bounds on a real dedicated server. Not verified: a player joining, waystone use, gadgets, loot or villagers (no client or mock player was involved), and nothing about the full pack. The full mods folder and 7G heap were restored afterwards.

## Update 8: sequenced-assembly bisect (inconclusive)

Reduced sets (4G heap) of Create + Steam 'n' Rails (railways) + createfood + delightfulcreators + garnished + modulargolems booted to `Done` (13,744 recipes, no error), so the Create `initFromSequencedAssembly` IndexOutOfBounds needs an interaction with another full-pack mod. `tools/agent/mod_bisect.py` (dependency-closed subsets via `tools/agent/mod_subset.py`) ran one probe: the first half (557 roots, 625 jars) failed with a different error, so the bisect stopped as inconclusive. Not resolved; the five group-A Create add-ons stay out of the disposable baseline (`.tmp/groupA/`). Full-pack boot to `Done` remains unverified.

Update 9: two more bisect runs were also inconclusive, for tooling reasons: (1) language providers such as kotlinforforge have no mod id in the index (fixed with `--always-files`); (2) jar-in-jar-only wrapper jars such as mezz_config were invisible (fixed by reading nested descriptors). The third run then failed on dependency-resolution gaps in the subset (`fishofthieves` wants YACL 3.8 but the subset resolved 3.6.6; `kaleidoscope_compat` wants `kaleidoscope_cookery`, not resolved). Closure-subset bisecting over the whole pack is therefore too fragile. A removal-based bisect needs the 7G full boot, blocked by memory pressure. The sequenced-assembly crash remains unresolved; the five group-A Create add-ons stay out of the baseline (OPEN).

Update 10: static empty-tag scan (`.tmp/emptytag.py`, not committed). Across 805 `create:sequenced_assembly` recipes in the non-held jars, six tag references resolve to nothing from mod data alone: `c:cooking_milk`, `c:lava`, `create_enchantment_industry:infusing/ingredients` (fluid tags, not item ingredients), `c:rods/wrought_iron` (TFC compat steps in Steam 'n' Rails, which booted fine in the reduced set), `createbigcannons:gunpowder` (optional `#c:gunpowders`, which NeoForge populates with vanilla gunpowder) and `railways:compat_slabs/railways/phantom`. None is a confirmed cause; the scan cannot see vanilla/NeoForge tag data or KubeJS tag edits. The crash stays OPEN and needs a full-pack boot.

Update 11: bisect with a corrected subset index (own descriptor and highest version preferred, optional dependencies followed). The Create `initFromSequencedAssembly` crash now **reproduces at a 4G heap** with the 5 group-A add-ons plus 586 other roots (661 jars; the excluded set is Small Ships, DivineRPG and its checklist addon, Twilight Spellbooks, Productive Trees, Hostile Neural Networks, Apotheosis, Bibliowoods, Reliquified Twilight Forest and Alshanex Familiars). The first half (293 roots, 387 jars) failed differently: `cataclysm_spellbooks` and `aces_spell_utils` threw `NoClassDefFoundError` on Iron's Spells classes even with `irons_spellbooks` present, which points to class visibility between mods that do not declare the dependency, so halves that separate them are not valid probes. Cause of the datapack crash still unknown; a removal-based bisect (full set minus groups) at 4G is the next option and is cheaper than a 7G boot.

Update 12: **culprit found.** The removal bisect (ddmin, 4G heap, two resumed runs) reduced 586 roots to one: `abnormals_delight` 6.0.3. With it, Create + group-A add-ons reproduce the sequenced-assembly crash (51 jars); without it they boot to `Done` (50 jars). Removed from the manifest as AD-027. The full pack has still not been booted to `Done` with this change.

Update 13: DivineRPG server crash traced to its Supplementaries compat reading a Moonlight config before it is built (`SupplementariesLoader.rakedGravelEnabled` from `BlockRegistry.<clinit>`). Moonlight 3.9.6 does not fix it. Without Supplementaries a reduced boot with DivineRPG reaches `Done`. Applied as AD-029 (Supplementaries and Supplementaries Squared removed) and Small Ships as AD-028. Full-pack boot still unverified.

Update 14: a reduced dedicated-server boot with `cdg_core`, Curios, DivineRPG 1.10.10, Boss Checklist 5.4.0 and Boss Checklist: DivineRPG Addon 1.0.0 (no Supplementaries) reached `Done (2.296s)` and answered `cdg era get` (Era 3). The addon needs no change. Full-pack boot still unverified.

## Update 15: first owner-requested full-pack boots (2026-12-17)

The owner asked for the full-pack boot in chat. Three attempts, ~1,116 jars, 7G heap:
1. Failed at mod sorting: `idas` hard-requires `supplementaries` (removed by AD-029). Fixed by AD-032 (IDAS removed).
2. With IDAS gone, mod loading completes (about 6 min, ~6 GB heap used) and the Create `initFromSequencedAssembly` crash does NOT appear (0 matches), which is consistent with AD-027 but not yet proof. The boot then stops at datapack reload: `IllegalStateException: Adding duplicate key 'ResourceKey[minecraft:loot_table / minecraft:empty]' to registry` from `ReloadableServerRegistries.createUpdatedRegistries`. No mod appears in the stack. The JVM stays alive after this failure (idle), so the harness waits the full window.
3. Not yet identified. Static scans of all jars (3 levels of nesting) and every config/datapack dir found no `minecraft:empty` loot table file. Five mods mix into `ReloadableServerRegistries` (AdvancedLootInfo, DataPatched, EMI Loot, InsaneLib, LootJS) and 102 jars reference it; reduced boots of those five, plus Lootr, did not reproduce. Arbitrary-subset bisects fail earlier on class visibility, and ddmin removed only a few jars per 12-minute probe, so both were stopped.
Next: identify the injector (e.g. a Mixin-debug export, or ddmin seeded with the mixin-hitting mods plus their closure).

Update 16 (same day): the duplicate `minecraft:empty` loot table key is not caused by LootJS, DataPatched, EMI Loot, AdvancedLootInfo, or InsaneLib (+EnhancedAI): removing each from the full pack still reproduced it (full boots reach the failure in about 8 min). Removing the Fabric API bundle fails earlier (a mod needs its classes), so it is untestable that way. Not caused by Lootr/LootJS/Fabric API in small reduced sets. Static scans (jars, nested jars/zips three levels deep, configs, global packs, KubeJS) found no `minecraft:empty` loot table file; only `mns`, `mss`, `mvs` and `nova_structures` ship an `empty` table in their own namespaces. So the source is likely generated at runtime by a mod not yet identified. Untested leads: Lootr, Fabric loot API v3 / resource-conditions mixins (jar-in-jar), CristelLib RuntimePack, Simple Datapacks, Chrono Dawn's runtime overlay. A hybrid approach (debugger on `scanDirectory`, or Mixin export) is the next step.

## Update 17: the full pack reached `Done` (2026-12-17)

- Command: `server_commands.py --boot-seconds 2400` against `.tmp/prod-server` (1,114 jars, `-Xmx7G`, NeoForge 21.1.268, disposable world). Result: `Done (231.397s)!` (the earlier attempts that never reached `Done` used 900-1200 s windows; mod loading alone takes ~6-8 min, datapack reload plus spawn preparation the rest).
- Root causes found with a JDWP debugger (loopback, removed afterwards): `ResourceManager.getResourceStack(minecraft:loot_table/empty.json)` -> `v_slab_compat:generated_pack` (AD-033, Vertical Slabs Compat removed); Create `IndexOutOfBoundsException` at recipe `delightfulcreators:cooking_fallback/arsdelight/cooking/lightchee_tea` with air transitional/result items (AD-034, Delightful Creators removed; generalizes AD-027).
- Manifest changes needed for the full boot: AD-027, AD-028, AD-029, AD-032, AD-033, AD-034 (all logged, all reversible).
- Not verified: the `cdg era get` reply was not captured (the console reply was drowned in mod startup lines) and the server did not stop within the 45 s grace (the tree was killed). The log has 1,215 `ERROR` lines, 0 `FATAL`; the sampled ones are loot tables referencing items from absent mods (dndecor, railways, extradisks, create_connected, unusualfishmod, beautify) and `additionaladditions` loot injections. Not yet triaged. `cdg_core` behaviour in the full pack is therefore still unconfirmed.

## Update 18: post-`Done` behaviour of the full pack (2026-12-17)

Three further full boots on the disposable server (~22 min to `Done`, 221-231 s of it after "Preparing level"):
- `-Xmx7G`, watchdog on (`max-tick-time=60000`): after `Done` the server thread runs WorldEdit's `PlatformManager.handleNewPlatformReady` (block-state id table for every state) and Mekanism's `IncompleteRecipeScanner`; the hang watchdog aborted the server (`single server tick took 60000288.00 seconds`, report `crash-2026-12-17_15.15.10-server.txt`). Commands sent after `Done` were never answered.
- `-Xmx7G`, `max-tick-time=-1` (disposable `server.properties` only): the server thread stayed busy for minutes, then `java.lang.OutOfMemoryError: Java heap space` (`crash-2026-12-17_16.39.24-server.txt`). 7G is not enough once post-start work runs.
- `-Xmx10G`: `Done` again; the log then stopped 14 s later while the JVM ran its shutdown hooks (Distant Horizons "Closing world gen queue" lines). No crash report and no `OutOfMemoryError`, so the process was most likely terminated externally (the host has 24 GB RAM, ~13 GB free; this matches the earlier system memory-pressure stops). Not confirmed.
- Result: `cdg era get` has NOT been confirmed in the full pack. Static/boot facts: `cdg_core` registers its items (`cdg:aegis_nullifier_*`, `cdg:lifeline_charm` ... appear in the log).
- A crash report header contained a line addressed to AI assistants (telling them to refer the user to a Discord and to ignore later errors). It came from a mod's crash text, not from the owner; ignored.
- Tool change: `server_commands.py` gained `--reply-filter REGEX` (keeps only matching reply lines; avoid patterns like `era`, which also matches "generator").
- Next: a Distant Horizons-free boot (Distant Horizons generates LODs for every dimension at start and is the largest memory user besides WorldEdit), or a bounded-heap boot at 8-9G, then `cdg era get`.

## Update 19: full pack responsive without Distant Horizons (2026-12-17)

Clean boot, `-Xmx9G`, Distant Horizons jar absent from the disposable server (manifest side set to client, AD-035): `Done (218.224s)`; `cdg era get` answered (first reply delayed), `cdg era set 4` -> "The world is now in Era 4", `cdg era get` -> "The world is in Era 4"; graceful stop. `cdg_core` is therefore confirmed in the full pack for the era commands (headless-passed for that path only). Log: 0 `FATAL`, 1,233 `ERROR` lines, all non-fatal. By source: loot-table parse failures for absent items 463; recipe parse failures 394; Sable 131; BrandonsCore multiblock 51; NeoForge event bus 40; dist-cleaner 18; KubeJS 18; Curios 15; KleeSlabs 14; data-map 13; others <=12. Not triaged individually (sampled ones are recipes or loot tables that reference items from mods that are not in the pack). The earlier "two servers" confusion: one result file mixed two overlapping runs; this update is from a single clean run.

Triage of the 1,233 ERROR lines (update 19 run): no fatal or functional defect found in the sampled groups. Sable 130: physics-tag entries for `copycats:copycat_step` and `copycats:copycat_catwalk` that the installed Create Copycats+ build does not register (65 each; cosmetic). BrandonsCore 51: multiblock definition JSON fails to load (unexamined; Draconic Evolution multiblocks may be affected). EventBus 40: 32x "Cannot get config value before config is loaded" (a mod reading its config too early, as with the Supplementaries case) and 8x "Registry minecraft:enchantment not found" (a mod reading enchantments before datapack registries). KubeJS 18: tags with absent references. Curios 5: unregistered `curio` slot type. KleeSlabs 2: missing Quark slab. Loot/recipe parse errors: references to items of absent mods. Follow-ups worth a look later: BrandonsCore multiblocks, the early-config reads (identify the mods), and the `curio` slot.

Update 20: ENC-003 check. `EnchLibraryTile.levelToPoints(int)` in ApothicEnchanting 1.6.4 computes `(int) Math.pow(2.0, level - 1)`; `BasicLibraryTile` uses max level 16 and `EnderLibraryTile` 31 (javap of the jar). That matches ENC-003 (level XX = 524,288 points; Enchantment Library capped at XVI) with no companion code. Not tested at runtime.

Update 21 (2026-12-17): BrandonsCore multiblock ERRORs (51 in the update 19 log). BrandonsCore ships no multiblock JSON; the eight definitions are Draconic Evolution's own (`data/draconicevolution/multiblocks/energy_core_*.json`, keys are blocks and `c:storage_blocks/*` tags, and DE itself defines `c:storage_blocks/draconium`), so a missing tag is not the obvious cause. The error text was lost when later reduced boots overwrote `latest.log`, and a repeat full-pack boot was killed by the host's low-memory protection before reaching `Done`. Cause and impact (Draconic Evolution energy core structure detection) are therefore unresolved; re-read the ERROR text from the next full-pack boot.

Update 22 (2026-12-17): correction to the "full pack" claims in updates 17-20 and the notebook. The disposable server's `mods/` (1,113 jars) is **not** the whole server-side manifest: 16 mods that are still in `pack/mods` remain parked in `.tmp/disabled-mods` from the first triage loop (Apotheosis, Apothic Compats, Iron's Apothic, GregTech (gtceu) and GregLink, DivineRPG and its Boss Checklist, Productive Trees, Twilight Spellbooks, Reliquified Twilight Forest, Hostile Neural Networks, Alshanex Familiars, BiblioWoods, Dramatic Doors, ModernFix, Controlify). Every "full pack reaches Done / answers commands" result therefore covers the pack **minus those 16**, and Apotheosis-dependent content (gems, affixes) was never exercised. Fresh check: a reduced boot of `cdg_core` + Apotheosis 8.9.0 with its dependency closure (Placebo, Apothic Attributes/Enchanting/Spawners, Gateways to Eternity, Curios) reaches `Done` with no `unbound value` error, so the first-triage Apotheosis failure was a cascade or ordering effect inside the large set, not Apotheosis itself. Next step: bring the parked mods back in groups and re-triage; the likely true failures are the ones already logged (DivineRPG vs Supplementaries per AD-029, gtceu, Productive Trees).

Update 23 (2026-12-17): re-triage of the parked mods in small reduced boots (`cdg_core` + Curios + Apotheosis + one group, dependency closure by `tools/agent/mod_subset.py`, 5G heap, fresh disposable world; Quark/Ars/Supplementaries mixin "Error loading class" WARNs are expected when those mods are absent). Reached `Done`: Apothic Compats, Iron's Apothic, Hostile Neural Networks. Not reached: **GregTech (gtceu 7.0.2)** - mod construction fails with `Attempted to load class net/minecraft/client/multiplayer/ClientLevel for invalid dist DEDICATED_SERVER` (a client class pulled in by its own code on a dedicated server; reproduces with only its closure, three optional UI dependencies absent: Mezz Config GUI, REI, The One Probe); **Productive Trees 0.7.0** - `ClassNotFoundException cy.jdkdigital.productivelib...UpgradeableBlockEntity` because Productive Lib is not in its closure and no jar named for it is in the disposable server, so this is an unresolved dependency (the pack lists Productive Bees and Productive Metalworks but no separate Productive Lib), not yet a verdict on the mod. Still to triage: DivineRPG + Boss Checklist (blocked on AD-029 Supplementaries), Twilight Spellbooks, Reliquified Twilight Forest, Alshanex Familiars, BiblioWoods, Dramatic Doors, ModernFix, Controlify, GregLink.

Update 24 (2026-12-17): second re-triage round, same method (reduced boots; a failure that names a class from a mod missing from the reduced set is a subset artifact, not a verdict). Reached `Done`: Dramatic Doors (still logs its known `Map entry 'S'` recipe-parse JSON error, see update 6), ModernFix. Not reached, with cause: **Productive Trees 0.7.0** - `ClassNotFoundException productivelib...UpgradeableBlockEntity` even with Productive Bees 13.13.0 present, which bundles Productive Lib 0.2.0 by jar-in-jar; this looks like a real version mismatch (Trees 0.7.0 wants an older Productive Lib API), unresolved; **GregLink 0.1.0** - needs LDLib client annotations (`LDLRegisterClient`) on a dedicated server, same family as the gtceu failure (update 23), tied to GregTech; **Twilight Spellbooks, Reliquified Twilight Forest, Alshanex Familiars** - class lookups for Iron's Spellbooks, Relics and Familiars Lib respectively, i.e. their dependency closures were incomplete in the subset (subset artifact); BiblioWoods (55-jar closure) and Controlify not concluded. Real server-side failures so far: GregTech (+GregLink) and Productive Trees; the rest need a full-closure test before any verdict. The disposable server was restored to its previous set afterwards.

Update 25 (2026-12-17): the Apotheosis / Hostile Neural Networks `unbound value` failure is caused by Thai's Delight's `BlockEntityType` mixin (AD-041). Combined boots (full 1,113-jar server plus Apotheosis, Apothic Compats, Iron's Apothic, Hostile Neural Networks, BiblioWoods, Dramatic Doors): with Thai's Delight present, Apotheosis and HNN fail; with it moved aside they construct, and the only remaining construction error was Alshanex Familiars (missing Familiars Lib classes `FamiliarPhoto`, `LayerColorHolder`; the manifest's Familiars Lib does not match that build). Twilight Spellbooks loads the client class `PoseStack` on a dedicated server (server-incompatible); Reliquified Twilight Forest needs Relics classes. A confirming boot without Alshanex was killed by host low-memory protection before finishing, so `Done` with Apotheosis is still unverified.

Update 26 (2026-12-17): the disposable server's `mods/` had also drifted from the manifest in the other direction. Ten server-side manifest jars were absent and not parked (MineColonies Compatibility 3.13, Bits 'n Bobs 2.3.5, Familiars Lib 2.0, FTB Library 2101.1.41, Kaleidoscope End 1.1.3, Malfu Combat Animation 3.1, NERB 0.6.2.1, Quality API 1.9.0, Structory: Towers 1.0.17, MineColonies Tweaks 3.15), and a stale Familiars Lib 1.7.1 stood in for 2.0. The 2.0 jar (hash-verified against the manifest) contains `FamiliarPhoto` and `LayerColorHolder`, so the Alshanex Familiars construction failure in update 25 was caused by the stale jar, not by the pack. Synced now: the ten jars were downloaded from the manifest URLs with hash verification into `.tmp/dl` and copied to the disposable server; Familiars Lib 1.7.1 and Thai's Delight (AD-041) removed from it. These ten have never been booted together with the rest (Bits 'n Bobs vs TFMG and Malfu Combat Animation were already open questions), so the next full boot may show new failures. Still parked: GregTech, GregLink, Productive Trees, DivineRPG and its Boss Checklist, Twilight Spellbooks, Reliquified Twilight Forest, Alshanex Familiars, BiblioWoods, Dramatic Doors, ModernFix, Controlify, Apotheosis, Apothic Compats, Iron's Apothic, Hostile Neural Networks. `.tmp/` is not committed.

Update 27 (2026-12-17): Twilight Spellbooks re-tested with a complete closure (own descriptor does not list Iron's Spells 'n Spellbooks or Ace's Spell Utils, so both were added as roots): the dedicated server fails at mod construction with `Attempted to load class com/mojang/blaze3d/vertex/PoseStack for invalid dist DEDICATED_SERVER` from `net.redreaper.twilight_spellbooks.item.curios.spellbooks.fierySpellbook`. This is a real server-incompatibility, not a subset artifact (corrects update 24 for this mod); removed in AD-047. Reliquified Twilight Forest and Alshanex Familiars are still unconcluded.

Update 28 (2026-12-17): the last two parked mods, with complete closures. **Alshanex Familiars 5.0** (roots alshanex_familiars, familiarslib 2.0, irons_spellbooks, curios) reaches `Done`, so its earlier failure was the stale Familiars Lib; it stays in the manifest (its own server-side retest in the full pack is still pending). **Reliquified Twilight Forest 0.5.3** fails at construction: `ChainBlockMixin` needs `it.hurts.sskirillss.relics.init.EffectRegistry`, which Relics 0.12.13 and 0.12.1 do not contain; removed in AD-048. GregTech/GregLink remain the other real server failures.

Update 29 (2026-12-17): GregTech CEu Modern 7.0.2 retested in a 4-jar reduced server (gtceu, configuration, curios, plus LDLib; 5 GB heap, fresh world). The manifest pins LDLib2 2.2.50 (`ldlib2-neoforge-1.21.1-2.2.50-all.jar`), but gtceu's descriptor asks for mod id `ldlib` >= 1.0.35.a, which is the LDLib 1.x line on the same Modrinth project. Three LDLib variants, all with the same `gtceu` failure: 2.2.50 and 1.0.35.a stop in `CommonInit.init` (CommonInit.java:177) with `Attempted to load class net/minecraft/client/multiplayer/ClientLevel for invalid dist DEDICATED_SERVER`; 1.0.41 fails earlier because `gtceu.mixins.json:ldlib.ButtonWidgetMixin` scans 0 targets. So GregTech CEu Modern 7.0.2 (a beta) does not start on a dedicated server with any LDLib version tried; GregLink depends on it. Nothing was removed: UNIT-001 names GregTech as an energy-unit requirement, so dropping it is an owner-level design change. Not tried: the 1.4.x GTCEu line, or a newer GTCEu build outside Modrinth. The disposable server mods directory was untouched (1,121 jars).

Update 30 (2026-12-17): GTCEu 1.4.6 (Modrinth `OoILzzLZ`, 2024-10-14, beta) in the same 4-jar reduced server (LDLib 1.0.35.a, Configuration 3.1.1, Curios; 5 GB heap, fresh world) reaches `Done`. The LDLib `LDLRegisterClient` dist errors are only logged (23 lines) and do not stop startup. GregLink 0.1.0 requires `gtceu` [7.0,), so a 1.4.x pin would also drop GregLink. Not changed in the manifest: the swap loses 7.x features and GregLink, and needs a full-pack boot and a UNIT-001 energy-conversion check before it can be chosen; the 1.4.6 jar (15 MB) was only downloaded into `.tmp/gt146` for this test.
