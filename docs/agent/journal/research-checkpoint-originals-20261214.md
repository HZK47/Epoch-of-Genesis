# Research checkpoint: original releases and source verification

Research resumed at the owner's request. Base Git HEAD was 9de009c on task/mod-research-index. No mod was removed, reclassified, installed or selected; no Minecraft process was launched.

## New exact evidence

- Provider APIs confirmed SHA-512 matches for cached Better Combat Particle 0.0.2, Typewriter Day Counter 1.2 and Boat Break Fix 1.0.2 JARs. The sources and individual hashes are in docs/research/inspections/provider-sha512-verification-20261214.jsonl. A provider NeoForge tag is not proof that a legacy-only or Fabric archive loads.
- Historical original-project Decorative Blocks 5.0.2 for NeoForge 1.20.4: provider version https://api.modrinth.com/v2/version/nhJ1G0zi ; source JAR https://cdn.modrinth.com/data/t6BIRVZn/versions/nhJ1G0zi/decorative_blocks-NeoForge-1.20.4-5.0.2.jar ; SHA-256 9a7183c599ebcaa2e5f563929e709036f75b103f72811bf305741234a69340b5. Provider SHA-512 matched cached bytes. Bounded static audit found 84 classes, no audit errors and a declared Minecraft range [1.20.4, 1.21), which excludes 1.21.1. The unlinked manifest identity remains unresolved.
- Historical Insignis Nouveau file 5350316: https://www.curseforge.com/minecraft/mc-mods/insignis-nouveau-zoeys-gems/files/5350316 ; https://mediafilez.forgecdn.net/files/5350/316/ZG-InsignisNouveau-1.20.1-1.0.0.jar ; SHA-256 e2b44692b707a04eb528fd45ba308793c84b08ff4d8039d94f84f6931a6a6bb4 matches the previously inspected project-recorded artifact, but no independently authenticated provider SHA-256 was obtained. Static audit reports legacy Forge metadata and no class files. Manifest identity, 1.21.1 compatibility and conflicting release terms remain unresolved.
- Cataloged Kotlin for Forge Maven kffmod-neoforge 5.13.0 component SHA-256 86ac6fee5c1144ba60eab3168728e73e5843c090c9e73dddf873f7e49016b745 with its existing research-only scope. It is not the standalone all-in-one player JAR.

## Verification and remaining limits

Canonical overlay: 2,216 in-progress records, 13,924 attempts, 18,131 findings. Cache coverage: 1,373 main records with at least one source-linked local candidate and five rights-held, plus 131 excluded records without a verified candidate in this cache scope. These counts do not certify target game version, runtime behavior or redistribution permission. Thirteen main-list rows have no standard catalog entry.

Ran mod_index build --check (PASS, 2,216 records and 373 unresolved joins), 16 index tests, 108 JAR-audit tests, seven rights tests, and compatibility/baseline/nested and qualified-range report checks; all passed. Refreshed bounded catalog-derived compatibility, class, resource, mixin, nested, Java, datapack, recipe, dependency and cache reports. Reports remain static and several scans explicitly incomplete.

Reconciled 192 inspection JSONL files: 188 already matched the canonical overlay; two timestamp-conflict batches and one mixin report-hash conflict should not overwrite existing attempts; one file is a backlog, not a merge batch. Historical mixin report digests 84ce07eae9cff8f7ff5406f129a27a975fdd1b349fb2309f8089c3cf8957abc6 and 5d1b52c2d5b096464f66ba4db22331689d9f90c64f9004c714d56878014add3e are present in Git at c97ef33 and 9a29029; only the summary held-record list differed among their parsed rows.

Next: investigate target-version availability for the remaining entries, preserve strict collision/rights controls, inspect exact pack behavior and dependencies, and do not mark a record failed without ten distinct definitive negative leads. No runtime compatibility is implied by these checks.


## Additional creator behavior and compatibility leads

The excluded-behavior-compatibility-20261214.jsonl batch adds 10 successful creator/provider source attempts and 17 findings for four unchanged excluded-list records. Beyond Adventures: mission timing, rewards, datapack adjustment, server-side contracts/currency and creator asset-use limits. Elite X Quality Guns: creator TaCZ requirement; 6.0 lists mesh loader and unofficial port while 6.1 lists no API dependencies; separate port migration and renderer leads remain version-scoped. CobbleBoss: creator-documented global Pokemon level cap, biome-or-structure spawning, zero/missing reward-chance fallback, command rewards and config migration; paid team-battle feature not assumed included. Perfect Plushies: GeckoLib requirement, head-slot and merchant changelog, and an old Forge 1.20.1 chest-loot issue as an unconfirmed regression-test lead. All are creator claims or reports, not selected-pack runtime observations.

## Later source and static audit additions

- Added source-reported, version-scoped compatibility leads for Advanced Peripherals, Nolijium, Resourcify, Steam n Rails, Sophisticated Backpacks, Sable and KubeJS. The watchlist links each claim to its exact source finding. These reports are not local reproductions and do not prove the selected pack is affected.
- The separate hash-pinned Advanced Peripherals scoped outer audit examined all 515 outer class constant pools without errors or skipped classes. Its two case-colliding language files are byte-identical, but the archive still fails the normal strict catalog gate. Nested content and runtime safety remain unverified. Curated report: docs/research/advanced-peripherals-scoped-outer-20261214.json; reproducible command: .tools/venv/Scripts/python.exe tools/agent/advanced_peripherals_scoped_outer_audit.py.
- Source batches: docs/research/inspections/main-compatibility-issues-20261214.jsonl, ap-scoped-backpack-reports-20261214.jsonl and sable-kube-source-20261214.jsonl.
- Checkpoint verification commands (from C:/EoG with the project venv): python tools/agent/mod_index.py build --check; python tools/agent/artifact_cache_coverage.py --check; python -m unittest discover -s tests/mod_index -v; python -m unittest discover -s tests/jar_audit -v; python -m unittest discover -s tests/agent -p test_advanced_peripherals_scoped_outer_audit.py -v. See current bounded-run logs under .cache/agent/logs for actual results.
- Next: resolve the 13 main-list strict catalog gaps individually without weakening rights or collision checks, distinguish historical artifacts from target-version candidates, obtain further genuinely distinct source evidence for all in-progress records, and investigate compatibility for the actual selected versions. Minecraft has not been launched.
