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
