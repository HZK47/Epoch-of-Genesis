# Research checkpoint — magic, colonies and Copycats

Parent checkpoint: `00240344f590d73cd78200590bd66a6545f6eda0602df8b9fc78871f0e4a7351` on `task/mod-research-index`. Run `git rev-parse HEAD` and `git status --short --branch` for the current checkpoint. No Minecraft, mod code or interactive Claude session was run.

Research remains in progress: 2,216 records, 7,140 attempts, 11,146 findings, 1,776 catalog rows covering 1,757 distinct records, 40 uncataloged manifest rows and 238 watchlist entries. Before registering any failure, record at least ten distinct genuine negative leads, not retries or blocked access. Existing candidates are not selections or runtime proof.

## Newly audited local candidates

Each official provider file was compared across at least two transfers after rights checks and statically audited without execution. SHA-256 is locally computed, not publisher-authenticated; the evidence batches identify where independent third-party SHA-1 listings corroborate bytes. The original manifest links only some projects and pins no releases. Project identity, exact version selection, redistribution and runtime remain unresolved. The ColoniesCreate record is ambiguous between separate projects; do not treat its candidate association as a resolved identity. Full source URLs, dependency declarations, exact scope and class-audit results are in `docs/research/inspections/` and `artifact-catalog.jsonl`. JARs, receipts and detailed audits stay in the ignored project-local cache; no third-party JAR is committed.

| Record | Candidate project | SHA-256 |
| --- | --- | --- |
| `manifest:000026` | ColoniesCreate | `3bc3befa4a58c690a7899e98d7edb8cde31824e716a9a3faec45bbf9ce652679` |
| `manifest:000027` | Compatibility addon for MineColonies | `4f2dbc65a03d44e4b3870304861a6b29b0ec4b69b4efa0a0c57a41b5901b8df0` |
| `manifest:000033` | Stylecolonies | `c5a6075394a7e83b26f843e266f17762272b640ba5e7cff0f0d1860f058e3b62` |
| `manifest:000035` | Tweaks addon for MineColonies | `e341988383acbcb2c63164abb2886d81eb00b3db1cce1d97d68980ae7a935778` |
| `manifest:000118` | Abyssal Planet | `a78be49c248a73ba575dcc0e54a35d49401f745f3d3c842bed2f15268edf0315` |
| `manifest:000253` | Dyenamics and Friends | `c9797951ec4773d885cad8e15944374d9e33a43102cfafdb883a71d142a3510f` |
| `manifest:000324` | Xtones Reworked | `850fa3fdb66bd4abe722b473712cb72f716031e2b26e590e1034e43f5ce75b11` |
| `manifest:000374` | Enhanced Anvil | `f9636089a96c0e0ed27ef0e10370fcd2cb962ddde7415b85d680507b4d50f4de` |
| `manifest:000574` | Biomancy Reforged | `22b43944ded8bf13fed902e4a3cca6c2bd50bc3c175648ba2899444a4440e81a` |
| `manifest:000575` | Botania Revived | `2a07f3be04b9ff93ddc08af6f68bf4d915f170accc49811d5abe902ac1029fb9` |
| `manifest:000583` | Extra Botany Revived | `d0554b57149b46beaefe38f11d20ded9b93dbbc954d4deb2939fd2f58cb19dad` |
| `manifest:000596` | Masterful Botany | `149f31cb429cba84226411b287ec9403df8dbff365feedb0e0cf2f34e1755c5c` |

## Compatibility findings

- `CW-231`: exact Biomancy Reforged 2.9.11.2 metadata explicitly marks `nerb` incompatible in `[0,)`; cataloged NERB candidate 0.6.2.1+1.21.1 falls within the pinned Maven direct range. Exact selections and loader behavior remain unverified; do not silently remove either mod. The creator also reports a 2.9.11.2 dedicated-server crash fix (`CW-238`).
- `CW-232` and `CW-233`: distinguish the upstream Copycats storage invalidation warning from the separate board schematic crash report; the `copycats_storage_probe.py` verifies bytecode anchors without proving reachability or data loss. Client reproduction is externally verified only. Existing `CW-172` concerns a separate material-consumption report.
- `CW-234`: Dyenamics and Friends 2.2.2 declares Dyenamics required despite a general description saying zero hard dependencies; the NeoForge declaration appears twice. `CW-235`: Enhanced Anvil's 1.0.4 file declares mod version 1.0.0; its creator claims a historical per-tick full-world scan was removed.
- `CW-236`: the ambiguous ColoniesCreate candidate requires MineColonies `[1.1.1420,)`; one cataloged 1.1.1269 candidate fails that direct comparison, while another 1.1.1445 candidate satisfies it. `CW-237`: Botania Revived 3.0.6 has an optional client Sodium minimum 0.8.13; one 0.8.12 candidate fails, while cataloged 0.8.13 and 0.8.15 candidates satisfy the direct comparison. Conditions, selection and loader semantics remain unverified.
- Four new one-level nested dependency comparisons are recorded; three concern Curios embedded in an owner-excluded parent and must not imply it is enabled. The namespace join preserves possible same-parent embedded providers without claiming registration.

## Coverage and verification

The 12 new artifacts add 50,659 ZIP entries, exceeding the previous 33,058 entry headroom. The finite Mixin and nested Java outer-entry caps were each raised from 2,100,000 to 2,200,000; both now use 2,117,601 entries, leaving 82,399. The resource scan indexes 2,117,601 of 4,000,000 entries with zero budget skips, five rights-held artifacts unavailable and two unknown JSON shapes; it reserves 699,221,600 of 738,197,504 resource bytes and 82,447 of 100,000 reads. Mixin still reports 651 incomplete candidates, 214 errors and 759 uninspected nested JARs; nested Java reports 53 incomplete candidates and 170 deeper uninspected references. These limits prevent completeness claims.

The catalog-dependent reports were regenerated; twelve selected catalog reports, the nested-provider report and nested Java report reproduced against the local cache, the Copycats static probe passed, and the index check, 16 mod-index tests, 101 JAR-audit tests, 262 agent tests (one Windows symlink skip) and backlog check passed. An isolated staged snapshot independently passed the index and all three test suites. Five rights-held candidates and known aliases remain excluded; seven other backlog records remain unpromoted. No selected runtime, server startup or compatibility behavior is established by these tests.

From a fresh project PowerShell shell:

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/copycats_storage_probe.py --project-root C:\EoG
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/artifact_recipe_nested_providers.py --check
python tools/agent/run_bounded.py --seconds 300 -- python tools/agent/mod_index.py build --check
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/mod_index -q
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/jar_audit -q
python tools/agent/run_bounded.py --seconds 300 -- python -m unittest discover -s tests/agent -q
python tools/agent/run_bounded.py --seconds 300 -- python tools/agent/promote_artifact_backlog.py --check
```

Archive-dependent checks require matching locally cached candidates. Continue uncataloged identity research and ten distinct negative leads before failure. Resolve exact selected versions, declared incompatibilities, rights and the item-conservation leads. Check all scan entry, archive-byte and read budgets before adding candidates; record exclusions and incomplete scans explicitly.
