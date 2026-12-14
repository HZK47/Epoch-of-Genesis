# Research checkpoint: bridge recipes, sorting, villager behavior and artifacts

Base 6f5ac9b on task/mod-research-index. This file belongs to the next checkpoint; use git rev-parse HEAD and git status --short to identify and verify it.

Research remains incomplete: 2,216 in-progress records, 13,811 attempts, 17,996 findings and 330 watchlist entries. Cache coverage identifies 2,067 records with 2,097 source-linked SHA-256-verified candidate JARs, 141 non-held records without a verified candidate in scanned scope and eight rights-held records. Candidates remain unselected; ten distinct genuine negative leads are required before a failure is recorded.

Two excluded, unselected candidates were acquired and audited: Epic Fight X Minecolonies 1.0.0 SHA-256 57c2d137ded9e05caa30ffed3db820396de70495b308978d7e7b921ed36905c5 and PackMenu 7.0.4 SHA-256 b322c14400d143de06543b25b6f280b4559a94c81dd70ed5f570f0768114e2bf. Source URLs, checksums, project-local receipt paths and dependency metadata are in docs/research/round3-linkless-official-candidates-20261214.md and the adjacent inspection batch. The bridge project/GitHub licenses and the JAR's declared license differ; exact-release rights need review before distribution. PackMenu contains static Placebo references despite omitting it from declared NeoForge dependencies; effective requirements remain unverified.

The exact GregLink candidate includes a transformer branch constructing a replacement GTShapedRecipeSchema static initializer with an empty key-array schema; the exact GTCEu 7.0.2 candidate declares the target field and initializer. This does not prove execution or recipe behavior. The creator describes the shaped schema as disabled. See docs/research/greglink-schema-20261214.md and CW-064; repeat with python tools/agent/greglink_schema_probe.py --check.

ReFoxed's server sort/quick-stack static call paths and a separate throw-all method were examined; the latter lacks a direct restoration call in the inspected method. This is not proof of an item-loss defect or global safety. A separate FTB issue involved a different sorter and older storage versions. See docs/research/refoxed-conservation-20261214.md and CW-330; repeat with python tools/agent/refoxed_conservation_probe.py --input-root C:/EoG --check.

Villager trade, breeding, serialization and crop harvesting leads remain conditional on cited excluded versions; see docs/research/excluded-villager-harvest-20261214.md. No excluded mod was installed or selected; source lists and rights holds remain intact.

Validation: index build --check, 16 index tests, JAR audit and agent suites, backlog check, both static probes and focused tests, refreshed cache coverage; no mod code or Minecraft was run. Next: continue primary-source research and authorized exact candidate acquisition; resolve version/identity and license discrepancies; validate loader dependencies and high-impact save/item conservation using permitted tests.
