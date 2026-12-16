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

## Next step to verify

A GameTest that places two waystones, builds `WaystonesAPI.createUnboundTeleportContext(player, waystone)` and reads `resolveRequirements(...)` before and after a draft config, or a dedicated-server warp once the owner accepts the EULA.
