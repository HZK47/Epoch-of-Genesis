# Copper backport resource and chunk-read overlap

The original manifest contains Copper Age Backport and Vanilla Backport. The following are unselected exact research candidates; neither list status is changed:

- Copper Age Backport 1.21.1-0.1.5.1-pre, SHA-256 4e930b223957195f8ae15cac8cc272dbdfbd49db323ea43ce97bd0189fda2313, [candidate](https://api.modrinth.com/maven/maven/modrinth/a1llHwl4/ZyjDScTQ/a1llHwl4-ZyjDScTQ.jar).
- Vanilla Backport 1.2.2, SHA-256 af66aa2458f21c691b5c0feb14439e15c72e14051ed592050df1b6bf8bdeb089, [candidate](https://api.modrinth.com/maven/maven/modrinth/6xwxDTgf/mGS7BxD4/6xwxDTgf-mGS7BxD4.jar).

In the existing bounded, rights-aware resource-overlap report, both exact candidates have 61 minecraft loot-table paths and 29 minecraft recipe paths where both resource hashes were obtained and differ. The report also shows 61 differing blockstate and 227 differing model paths. Byte differences alone do not establish different gameplay: for example, both copper chest loot tables contain the same item entry and custom-name copy function while one additionally specifies a random sequence. Pack priority, tags, modifiers, conditions, registry ownership and the full resource scan remain unresolved.

The existing bounded Mixin report identifies five literal common target/selector pairs, including ChunkSerializer.read. The copper candidate's javap output shows a chunk-data method traversing sections, block_states and palette entries, then attempting to remap legacy copperagebackport-prefixed identifiers present in a known set; it also examines block-entity and item data. The Vanilla Backport leaf-litter chunk mixin shows a separate palette traversal which changes the leaf-litter flower_amount property to segment_amount when present. These static anchors do not establish actual Mixin ordering, feature activation, overlap on the same state, save corruption or successful loading.

Reproduce with the matching project-local cache and JDK:

    python tools/agent/run_bounded.py --seconds 120 -- python tools/agent/backport_overlap_probe.py --check

The probe checks current rights, candidate hashes, bounded precomputed resource/Mixin evidence and static javap anchors; it does not execute mod code or Minecraft. After exact version selection, review registry conflicts, effective resource priority and feature toggles. With separate runtime authorization, test old and new block IDs, leaf-litter properties, block entities and container contents through load, save and reload on disposable copies with backups. Preserve the owner's listed mods pending evidence-backed decisions.
