# Research checkpoint — Apothic, Sable and embedded providers

Parent checkpoint: `963ea5d10eb916b90b06e0c3741b3bb692ae897124167ec77ee5e798cf95f238` on `task/mod-research-index`. Run `git rev-parse HEAD` and `git status --short --branch` for the current checkpoint. No Minecraft, mod code or interactive Claude session was run.

Research remains in progress: 2,216 records, 7,094 attempts, 11,069 findings, 1,764 catalog rows for 1,745 distinct records, 52 uncataloged manifest rows and 230 watchlist entries. A candidate is not an owner-selected version. Before registering any failure, record at least ten distinct genuine negative leads, not retries or blocked accesses.

## New local artifact candidates

Official provider downloads were rights-checked, compared across independent transfers and statically audited without execution. SHA-256 values below are locally computed; a third-party SHA-1 listing corroborates each but does not authenticate the SHA-256. All six original manifest rows are unlinked, so project identity, exact selected version, redistribution terms and runtime remain unverified. Receipts, paths, source URLs, declared dependencies, scope and audit details are in the indexed findings and the two `docs/research/inspections/*candidates-20261214.jsonl` batches; JARs and receipts remain in the ignored project-local cache.

| Record | Candidate | SHA-256 |
| --- | --- | --- |
| `manifest:000346` | Iron's Apothic 2.2.6 | `6b1db875e123cd662d502edea769d7132b6b72404a5135aa734f6b752c5a3143` |
| `manifest:000347` | Apothic Compats 0.2.6.1 | `078b1a1c5739a916abd555c18b736e7ff25622ea45ff9e5d2727feade4d17d2a` |
| `manifest:000348` | Apothic Equipment 1.0.0 | `d1db485fdb08d2a4318f73c299259b3dc80a9b2725ab0e42eac64376ee1b31f8` |
| `manifest:000977` | Soulplied Energistics 1.0.3 | `a28a2a088141817ed18a034a07dc36a9659119d8a2fba0ea7d7ee6bdfe4a8699` |
| `manifest:000989` | Charging Gadgets 1.14.1 | `411bae6c95c1c4ab19e0431785341dabe39b6eaf5f132abd00514264243ba2ac` |
| `manifest:000990` | Cobblegen Galore 0.2.9 | `06f2969117c1b79c3114f3cc695f736e78ccab54dc5f8ce81cd585283da42ba2` |

Iron's Apothic's project is marked custom license; its linked source describes MIT code and CC BY 4.0 assets/docs, but exact release equivalence and distribution terms require review. No third-party JAR is committed.

## Compatibility evidence

- `CW-101` now distinguishes the creator's Furniture 1.1.5 wardrobe/Sable fix claim from the wider closed container report. `CW-227` tracks separate open Sable attachment duplication reports with no reported exact Sable version. See `docs/research/furniture-sable-item-integrity-20261214.md` and the rights-checked `tools/agent/furniture_sable_probe.py`.
- `CW-228`: Cobblegen's candidate declares Minecraft `[1.21,1.21.1)`, although its provider page labels it 1.21.1. Direct comparison excludes 1.21.1; the pinned FML fallback model admits 1.21. Actual loader behavior is not verified.
- `CW-229`: Soulplied's own historical changelog claims fixes for multiple/infinite soul keys; test conservation and capacity with selected versions.
- `CW-230`: the unselected Apothic Equipment candidate's bow recipe includes a socket component, unlike a same-path reserve TerraFirmaCraft candidate; 32 analyzed paths overlap. Reserve and excluded statuses are unchanged; datapack precedence and runtime are unverified. Apothic Compats has six `allthemodium` namespace leads, all with recognized root conditions; absence is not established.
- `artifact-recipe-nested-providers.jsonl` joins existing namespace leads to one-level embedded mod IDs without opening archives or hiding warnings: ten conditional matches, five in the same parent. Namespace ownership, loader selection, registration and runtime remain unverified. Rebuild after its two input reports change.

## Coverage and verification

The 19 catalog-dependent reports were regenerated. Twelve selected catalog reports, the nested Java inventory and the new nested-provider report passed independent `--check` reproduction against the local cache. The resource screen indexed 2,066,942 of 4,000,000 entries, with no budget skips, five held artifacts unavailable and two unknown JSON shapes; 698,605,119 of 738,197,504 resource bytes and 81,724 of 100,000 reads are reserved. Mixin and nested-Java inventories independently consumed 2,066,942 of 2,100,000 outer-entry caps; Mixin still has 648 incomplete candidates, 214 errors and 756 uninspected nested JARs. Nested Java has 53 incomplete candidates and 170 deeper uninspected JAR references. These budgets and incomplete scans limit conclusions. The nested range delta found no new actionable direct-range comparisons.

Fresh-shell engineering configuration and 12 skill mirrors passed static checks; actual Claude session discovery, model access and hooks remain untested. The index build check, 16 mod-index tests, 101 JAR-audit tests, 262 agent tests (one Windows symlink skip), seven-backlog check and nested Java report check passed. A fresh staged snapshot independently passed the index and three test suites; a documentation-only command correction followed that snapshot. Five rights-held candidates and known same-hash aliases remain excluded; seven other backlog records remain unpromoted.

From a fresh project PowerShell shell:

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 30 -- python tools/agent/furniture_sable_probe.py --project-root C:\EoG
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/artifact_recipe_nested_providers.py --check
python tools/agent/run_bounded.py --seconds 300 -- python tools/agent/mod_index.py build --check
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/mod_index -q
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/jar_audit -q
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/agent -q
python tools/agent/run_bounded.py --seconds 300 -- python tools/agent/promote_artifact_backlog.py --check
python tools/agent/engineering_setup.py --check
python tools/agent/sync_skills.py --check
```

Rebuild both namespace and nested inventory reports before `artifact_recipe_nested_providers.py --write`; current archive-dependent checks require the matching local cached candidates. Continue source-grounded work on uncataloged records, exact owner version selection and the conservation/loader/recipe leads. Expand scan caps only after assessing bounded memory, time, bytes and previously indexed coverage; never silently replace an owner selection or bypass rights holds.
