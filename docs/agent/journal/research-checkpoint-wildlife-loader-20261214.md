# Research checkpoint — wildlife, utilities and pinned loader

Parent checkpoint: `fe925a0d070a47f6bb2198f14a33da622e6c7b66b3cf80964cffd16a142d4fc2` on `task/mod-research-index`. Run `git rev-parse HEAD` and `git status --short --branch` for the current checkpoint. No Minecraft, mod code or interactive Claude session was run.

Research remains in progress: 2,216 records, 7,177 attempts, 11,213 findings, 1,787 catalog rows covering 1,768 distinct records, 29 uncataloged manifest rows and 245 watchlist entries. Other index records outside the manifest also remain incomplete. Before registering any failure, record at least ten distinct genuine negative leads, not retries or blocked access. Candidates are not selections or runtime proof.

## Newly audited target-version candidates

All 11 official provider files were compared across at least two transfers after rights checks, corroborated against independently listed SHA-1 values, and statically audited without mod execution. SHA-256 values are locally computed, not publisher-authenticated. Exact project identity for unlinked source rows, owner version selection, redistribution terms and runtime remain unresolved. Full source URLs, dependency declarations, exact scope and class-audit results are in `docs/research/inspections/` and `artifact-catalog.jsonl`. JARs, receipts and detailed audits stay in the ignored project-local cache; no third-party JAR is committed.

| Record | Candidate project | SHA-256 |
| --- | --- | --- |
| `manifest:000365` | Cosmetic Armor Reworked | `6328049755735159c55f5918ac301cff53a8d8790c3fe63e32e7d8a0e37f123f` |
| `manifest:000510` | Spice of Life: Carrot Edition | `ae3e73a08c8373fbee639b2feaf21c2e08caf9e4a44f8dfa610f44a5143f2fd1` |
| `manifest:000570` | Ars Technica | `64b70f39f8c8ca38262c69e2b84a6494a8a11c8ef7e570d8136b1818d5d3159d` |
| `manifest:000599` | Neo Vitae | `b151a085eeb65e147d4f45f138faa774096d9139ef5953ddd2d0cd2755ffaff3` |
| `manifest:000603` | Potions Master | `df18c93b8ab22ac529f5dd8342678f3a3c287d85ff9a587ed31b27b79ed42560` |
| `manifest:000638` | Simple Weather | `bb8f5a73ad7e32d82149a1ba7bd1cb494cdfabe346fe196f1a2c30eae4216325` |
| `manifest:000663` | Hardened Armadillos | `28f4b2cdb77e6b938527c7417f66000c49eef8e1830315bbc0b41b03b2695dc5` |
| `manifest:000672` | More Dragon Eggs | `d70d9560783e2aa30945185e543c793f890c642e4268c6c2116102a26b73d6bf` |
| `manifest:000685` | Sussy Sniffers | `66acf51a7278bdd9a168e8fd846eddd5db7afb99d3a70d6d74b51ec9b0e42a44` |
| `manifest:001036` | More Flux Storage | `859a67e94f8c09f980724e2661cb96576ddf5c034251a646d22b65ad63187744` |
| `manifest:001064` | Elevator Mod (OpenBlocks Elevator) | `c3908b14549addaa18951c473d2d1f67a3df61bcf5599c6031e71ca5685bf14c` |

Insignis Nouveau also has an independently verified **historical 1.20.1 Forge** research file, SHA-256 `e2b44692b707a04eb528fd45ba308793c84b08ff4d8039d94f84f6931a6a6bb4`, cached under `.cache/mod-research/historical/`. It is not a 1.21.1 NeoForge candidate and is not in the target catalog. Its metadata license label differs from the candidate project page; exact release terms require review. The entry remains in progress and no failure was recorded (`CW-245`).

## Compatibility evidence

- `CW-231` is strengthened by a probe of the exact pinned FancyModLoader 4.0.45 bytecode and Maven 3.8.5 range controls. If the exact Biomancy and NERB candidates are both discovered on an applicable side and no dependency-removal override applies, the evidence supports an incompatibility loading error. The independently reviewed loader source revision is not proven to be the JAR build source, and the pack was not launched. See `docs/research/biomancy-nerb-loader-20261214.md`.
- `CW-239`: Sussy Sniffers' exact unselected candidate declares Minecraft `[1.21,1.21.1)` although its provider labels it 1.21.1; direct interval comparison excludes 1.21.1, while the project pinned FML fallback model admits 1.21. Actual loader behavior remains unverified.
- `CW-240`: More Dragon Eggs 5.0 has static bytecode anchors targeting Minecraft `EndDragonFight.setDragonKilled(EnderDragon)` and the vanilla egg block. The manifest's wider role for each dragon type is not established; neither are mixin application or behavior for other modded dragons. Reproduce with `dragon_egg_scope_probe.py` and see `docs/research/dragon-egg-scope-20261214.md`.
- `CW-241` records a creator-reported historical Subtle Effects/Hardened Armadillos crash fix, not a confirmed current failure. `CW-242` records Neo Vitae's creator-reported bottom-face output-tank fix and a fluid-conservation test plan. `CW-243` and `CW-244` distinguish upstream Cosmetic Armor networking and Spice of Life food-viewer reports from unverified EOG behavior. No owner selections were changed.

## Coverage and verification

The resource scan indexes 2,125,392 of 4,000,000 entries, with zero budget skips, five rights-held artifacts unavailable and two unknown JSON shapes; it reserves 699,253,529 of 738,197,504 resource bytes and 82,538 of 100,000 reads. The Mixin and nested Java outer-entry caps remain 2,200,000, leaving 74,608 entries. Mixin reports 652 incomplete candidates, 214 errors and 760 uninspected nested JARs; nested Java reports 53 incomplete candidates and 170 deeper uninspected references. These limits prevent completeness claims. The nested range delta found no new conditionally actionable comparisons; the namespace join retained ten conditional groups.

The catalog-dependent reports were regenerated; twelve selected catalog reports and the nested-provider and nested-Java inventories reproduced against the local cache. The pinned-loader and dragon bytecode probes passed, as did the index check, 16 mod-index tests, 101 JAR-audit tests, 262 agent tests (one Windows symlink skip) and backlog check. An isolated staged snapshot independently passed the index and all three test suites; only this documentation was updated after that snapshot. Five rights-held candidates and known aliases remain excluded; seven other backlog records remain unpromoted. No selected runtime, server startup or compatibility behavior is established by these tests.

From a fresh project PowerShell shell:

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/biomancy_nerb_loader_probe.py --input-root C:\EoG --check
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/dragon_egg_scope_probe.py --project-root C:\EoG
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/artifact_recipe_nested_providers.py --check
python tools/agent/run_bounded.py --seconds 300 -- python tools/agent/mod_index.py build --check
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/mod_index -q
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/jar_audit -q
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/agent -q
python tools/agent/run_bounded.py --seconds 300 -- python tools/agent/promote_artifact_backlog.py --check
```

Archive-dependent checks require matching locally cached candidates. Continue researching every index record and obtaining authorized exact artifacts, including the 29 uncataloged manifest rows. Resolve exact selected versions, declared incompatibilities, Insignis identity/rights, and item/fluid conservation leads. Check scan entry, archive-byte and read budgets before expansion; preserve rights holds and owner exclusions.
