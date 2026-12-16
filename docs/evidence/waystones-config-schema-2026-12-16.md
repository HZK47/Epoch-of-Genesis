# Waystones 21.1.48 native config schema (TRV-002/003)

Source: the GameTest server (`EOG_HEADLESS_STAGE=gt9`, exit 0, 12 tests passed) loaded Balm 21.0.68 and Waystones 21.1.48 from Modrinth Maven next to `cdg_core` and generated `config/waystones-common.toml` (37 properties). Nothing here was exercised by a warp.

## Findings

- `[teleports] warpRequirements` is a list of strings: optional `[condition, ...]` then `function(params)`, applied in order. Default list includes `[is_not_interdimensional] scaled_add_xp_cost(distance, 0.01)`, `[is_interdimensional] add_xp_cost(27)`, `min_xp_cost(0)`, `max_xp_cost(27)` and `[source_is_inventory_button] add_cooldown(inventory_button, 300)`.
- Function names found in the jar: `add|min|max|multiply|scaled_add|scaled_multiply` for `xp_cost`, `level_cost`, `item_cost`, `cooldown`, `soft_cooldown`. Conditions include `is_interdimensional`, `is_not_interdimensional`, `is_within_distance`, `source_is_inventory_button`, `target_is_global`, `source_is_warp_plate|scroll|warp_stone`.
- `[inventoryButton] inventoryButton` defaults to `""` (not shown); `enableCooldowns` and `enableCosts` default to true.
- Argument syntax for cooldown functions is UNVERIFIED (the cooldown takes an id and seconds; scaled variants take a variable and factor).

## Draft mapping of TRV-002 (not applied, unverified)

- XP: keep a `scaled_add_xp_cost(distance, <rate>)` line; the rate is the open agent decision (`xpPointsPerBlock` 0.05 in `WaystoneTravelRules` is not owner-approved).
- Cooldown: base 30 s, `scaled_add_cooldown(<id>, distance, 0.1)`, a zeroing rule inside 100 blocks (`is_within_distance`), +60 s `[is_interdimensional]`.
- Not expressible natively: FE cost (TRV-003 needs the pack Capacitor block and a Waystones `registerRequirementType`), and "interdimensional warps refused before Era III" (needs an Era state that does not exist yet).

## Probe results (same day, GameTest server with a pre-written config; the probe test was not kept)

A throwaway GameTest built a stub `Waystone` 1,000 (and 50) blocks away, called `WaystonesAPI.resolveRequirements(WaystonesAPI.createUnboundTeleportContext(player, stub))`, read `appendHoverText`, `consume`d it and resolved again.

- Default config: a 1,000-block warp shows `Experience Cost: 10` (0.01 per block).
- `scaled_add_xp_cost(distance, 0.05)` with `max_xp_cost(27)`: 27 for 1,000 blocks and 2 for 50 blocks. XP scaling by distance works as documented.
- `add_cooldown(warp, 30)`: after `consume`, the player is blocked (`canAfford` false) with `Cooldown: 29 seconds` shown. This works.
- `scaled_add_cooldown(warp, distance, F)` is accepted by the parser but added nothing in these runs: base 30 plus factor 0.1 and plus factor 1.0 both left 30 s (expected 130 s and 1,030 s). On its own it produced no cooldown. A mixed run with four ids showed two lines of `Cooldown: 9 seconds` that I could not explain. Treat the scaled cooldown form as not working until understood.
- The argument order `scaled_add_cooldown(distance, 0.1, warp)` is rejected: the log shows `Could not parse warp requirement` with a stack trace.
- A near warp (inside 100 blocks) with `[is_within_distance(100)] multiply_cooldown(warp, 0)` stayed usable after a far warp.
- Consequence: a 30 s + 1 s per 10 blocks cooldown cannot yet be expressed with the native config. Options: stepwise tiers using `is_within_distance(N)` conditions (an approximation), or a pack-registered `RequirementType` (code).

## Next step to verify

A GameTest that places two waystones, builds `WaystonesAPI.createUnboundTeleportContext(player, waystone)` and reads `resolveRequirements(...)` before and after a draft config, or a dedicated-server warp once the owner accepts the EULA.
