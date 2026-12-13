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
