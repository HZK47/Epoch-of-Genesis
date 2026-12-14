# Research checkpoint: copper recipes, storage movement, candidate artifacts

Base checkpoint 9a29029 on task/mod-research-index. This file is in the next checkpoint; use git rev-parse HEAD and git status --short to verify it.

Research remains incomplete: 2,216 in-progress records, 13,791 attempts, 17,972 findings and 329 compatibility leads. Cache coverage: 2,065 records with 2,095 source-linked SHA-256-verified candidate JARs, 143 non-held records without a verified candidate in the scanned scope, and eight rights-held records. Candidates are not selected or installed mods; preserve ten distinct genuine negative leads before declaring failure.

Five excluded unselected official Modrinth candidates (Via Romana, Autumnity, Atmospheric, Personality and Allurement) were downloaded into ignored project-local cache, verified against provider SHA-512, hashed with SHA-256 and given bounded outer audits. Exact paths, versions, hashes, dependency ranges and license caveats are in docs/research/official-custom-license-candidates-20261214.md and its inspection batch. Source lists and exclusion decisions are unchanged.

Six unlinked excluded entries have additional source-based dependency and migration leads: docs/research/linkless-dependency-migration-20261214.md. These are identity candidates, not selected artifacts or runtime results.

Supplementaries issue 2216 concerns recipe errors in version 4.1.4 with Vanilla Backport; exact candidate 4.1.6 has item-existence guards on both cited recipe JSONs but not on the corresponding advancement JSONs. Issue 2227 reports a four-mod ordering cycle for different specified versions, including Wetland Whimsy, which is not established as selected. See docs/research/supplementaries-copper-order-20261214.md and CW-327/328. Probe: python tools/agent/supplementaries_copper_probe.py --check.

Functional Storage candidate tags and Create and Carry On static code have relocation-protection anchors; effective tags, config, alternate hooks and conservation remain unverified. See docs/research/drawer-relocation-20261214.md and CW-329. Probe: python tools/agent/functional_movement_probe.py --input-root C:/EoG --check.

Validation: index build --check, 16 index tests, JAR audit and agent suites, backlog check, both static probes and focused tests; refreshed artifact-cache coverage. No Minecraft or mod code was run. Next: research and acquire authorized missing exact files, investigate the highest-impact selected-version conflicts and saves, validate all dependency versions and runtime under the user's testing constraints, and preserve rights holds and all source lists.
