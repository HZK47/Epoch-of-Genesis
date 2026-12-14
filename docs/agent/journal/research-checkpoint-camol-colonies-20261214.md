# Research checkpoint — Camol, colonies and storage

Parent checkpoint: `cebdf6ef6b23ae657d850fc5091c243986ffdb9ed2716b9fd1291e5487099116` on `task/mod-research-index`. Run `git rev-parse HEAD` and `git status --short --branch` for the current checkpoint. No Minecraft, mod code or interactive Claude session was run.

Research remains in progress: 2,216 records, 7,216 attempts, 11,284 findings, 1,799 catalog rows covering 1,779 distinct records, 18 uncataloged manifest rows and 254 watchlist entries. Other index records outside the manifest remain incomplete. Before registering any failure, record at least ten distinct genuine negative leads, not retries or blocked access. Candidates are not selections or runtime proof.

## Newly audited target-version candidates

All 12 official provider files were compared across at least two transfers after rights checks, corroborated against independent third-party SHA-1 listings, and statically audited without mod execution. SHA-256 values are locally computed, not publisher-authenticated. Exact project identity for unlinked source rows, owner version selection, redistribution terms and runtime remain unresolved. The two Nobility candidates are alternatives, not simultaneous selections. Full source URLs, dependency declarations, scope and audit results are in `docs/research/inspections/` and `artifact-catalog.jsonl`. JARs, receipts and detailed audits remain in the ignored project-local cache; no third-party JAR is committed.

| Record | Candidate project/version | SHA-256 |
| --- | --- | --- |
| `manifest:000605` | Roots Classic 1.5.10 | `29d8a909126a93947197ab4b7b8c0bfa779b0f0eeeb0068423254ffb9631c7dc` |
| `manifest:001069` | Gravitational Modulating Additional Unit 6.4 | `11c078cf2031ca863a5cec5d2f69590ddee84e67a16066f2b42ee7d78221982d` |
| `manifest:001245` | ConnectedTexturesMod 1.2.1+3 | `bf1bfdf13a7fd8d9f0521b9ef9466e57dabfebaa54d972563bcb0f379c4c8b35` |
| `manifest:001265` | Camol 1.21.1-0.4.0 | `246a1b691681fd5da4ee89e55442a1891b2c5bae6aed059ac69b91d4fdf3580b` |
| `manifest:000753` | AllTheLeaks 1.1.16+1.21.1 | `05dea4e7a7ca3c6e11804adc79cee3534eb3f2ef1ea49bbf9afb839227e3bba5` |
| `manifest:000755` | Crash Utilities 9.0.4 | `67a47d02f7f7c8b291e920416eb96242bd48f0cbc50f947adb439c4212ea39f9` |
| `manifest:000768` | Memory Settings 6.0 | `83721e70a8702b4389ca5d83daa5b30f55797561ee30d788cec2987b7ce3e042` |
| `manifest:000887` | Overloaded Armor Bar 2 | `d9c809d62e4dac5e2dabfd6c672bbe47e89e41f680d0937aa59e49f7f65ff405` |
| `manifest:000332` | Minecolonies: War 'N Taxes 5.1.2 | `535f388ffe91111a09fd29338c702583155aea7fe4ba21c2cf7e7eaaf20710a2` |
| `manifest:000337` | TownTalk 1.2.0 | `98139f54cc0f6f4be6d7fa8927cd170df8b14545ae04643436dbd48517589eb4` |
| `manifest:000342` | MineColonies: War 'n Nobility 1.2.1 | `a1a232629ae8f8d76a9adcf8c579c6136640dee6a92b478b4cf6cfb71cdd5630` |
| `manifest:000342` | MineColonies: War 'n Nobility 1.1.5 | `8383c8ef081cc9fb35eb64dd4dbccbefa29d54601235a3c17e3983a84ad1f131` |

TownTalk contains a 10,261,020-byte `respack/assets/minecolonies/sounds.json` and 2,291 OGG entries. A narrowly scoped audit rule lists that exact path as uninspected without opening it; unrelated oversized metadata, ZIP expansion and other safety limits remain enforced. Its nested inventory explicitly reports incomplete coverage. No sound content or playback was verified.

## Compatibility evidence

- `CW-246`: [Camol's 0.4.0 release](https://www.curseforge.com/minecraft/mc-mods/camol/files/9019881) warns about Sable/Create Aeronautics support and links [Sable issue 1601](https://github.com/ryanhcode/sable/issues/1601). In the exact unselected Sable 2.0.6 JAR, a rights-checked static probe finds separately allocated root and chunk tags, `save` passing the root tag to attachment writing, and `load` passing the chunk tag to attachment reading. The platform methods use `neoforge:attachments`. The anchors support investigation but do not establish runtime reachability, actual data loss or selected versions. All The Tweaks is owner-excluded; do not enable it as an automatic workaround. See `docs/research/sable-camol-attachments-20261214.md`.
- `CW-253`: the War 'n Nobility creator reports moving its required war dependency from War 'N Taxes to Fyrd in 1.2.0 and advises WNT users to stay on 1.1.5. Exact unselected 1.2.1 metadata requires `fyrdnfealty`; unselected 1.1.5 requires `minecolonytax`. The creator of Fyrd says it and WNT cannot start together. Confirm identities, selected versions and migration before changing anything; no EOG startup was run.
- `CW-250`: AllTheLeaks 1.1.16 declares eight versioned incompatibilities. Eight currently cataloged outer candidate versions fall outside their ranges under six limited numeric comparisons and two pinned Maven comparisons. Other versions, nested providers, loader semantics and runtime remain unresolved.
- `CW-122` and `CW-254`: the 13-candidate wrench-tag snapshot has no direct Sophisticated Storage namespace entry but nested tags, other providers and datapack ordering remain unresolved. Create: Storage maintainers report separate compacting fixes in 1.3.6 and 1.3.7; regular Storage Boxes are not network members. Test package and item conservation against exact selections.
- Camol and Crash Utilities each declare a Minecraft interval that directly excludes 1.21.1 despite provider labels; the pinned FML fallback model may admit 1.21. Verify actual loader behavior. Roots armor repair and CTM framed-texture fixes are creator-reported historical regression leads, not runtime proof.

## Coverage and verification

The resource scan indexes 2,130,507 of 4,000,000 ZIP entries with zero budget skips, five rights-held candidates unavailable and two unknown JSON shapes; it reserves 699,255,574 of 738,197,504 resource bytes and 82,556 of 100,000 reads. The Mixin and nested-Java outer-entry caps remain 2,200,000, leaving 69,493 entries. Mixin reports 655 incomplete candidates, 214 errors and 761 uninspected nested JARs; nested Java reports 54 incomplete candidates and 171 deeper uninspected references. These limits prevent completeness claims. TownTalk’s bulk sound manifest and audio are uninspected. The nested range delta found no new conditionally actionable comparisons, and the namespace join retained ten conditional groups.

The catalog-dependent reports were regenerated; twelve selected catalog reports and the nested-provider and nested Java inventories reproduced against the local cache. The Sable and wrench-tag static probes passed, the new parser negative controls passed, and the index check, 16 mod-index tests, 103 JAR-audit tests, 265 agent tests (one Windows symlink skip) and backlog check passed. An isolated staged snapshot independently passed the index and all three test suites; only this documentation was updated after that snapshot. Five rights-held candidates and known aliases remain excluded; seven other backlog records remain unpromoted. No selected runtime, server startup or compatibility behavior is established by these tests.

From a fresh project PowerShell shell:

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/sable_attachment_probe.py --project-root C:\EoG
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/wrench_tag_scope_probe.py --input-root C:\EoG --check
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/artifact_recipe_nested_providers.py --check
python tools/agent/run_bounded.py --seconds 300 -- python tools/agent/mod_index.py build --check
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/mod_index -q
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/jar_audit -q
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/agent -q
python tools/agent/run_bounded.py --seconds 300 -- python tools/agent/promote_artifact_backlog.py --check
```

Archive-dependent checks require matching cached candidates. Continue research for every index record and authorized exact artifact, including the 18 uncataloged manifest rows. Resolve exact version selection, Sable attachment persistence, war-mod dependency transition, item conservation, and rights. Check scan entry, archive-byte and read budgets before expansion; preserve owner exclusions and rights holds.
