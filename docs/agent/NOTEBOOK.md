# Successor notebook

Checkpoint: 2026-12-15 13:59 -03:00. Project `C:\EoG`, branch `task/mod-research-index`,
HEAD `1485a19`. Recheck Git status, process identities, and checkpoints before acting.
This is not a readiness declaration. The full preserved prior notebook is
[journal/NOTEBOOK-archive-2026-12-15-a11b3b27f606.md](journal/NOTEBOOK-archive-2026-12-15-a11b3b27f606.md)
(SHA-256 `a11b3b27f60660d37f4b4700e1e42e687fd2f4b6c180e25023f287f21e1aee9e`).

## Scope and guardrails

- Complete environment preparation, source research, compatibility analysis and evidence-based index;
  do not implement gameplay, launch Minecraft, or start an interactive Claude session during setup.
- Follow `AGENTS.md`, owner decisions and license notices. Keep files, tools and caches under `C:\EoG`.
  Preserve all mod lists, identities, exclusions, Git history, rights holds, claims and receipts.
- Ten distinct genuine leads are required before registering a mod research failure. A provider error,
  rights hold, source ambiguity, static scan, or missing result does not establish incompatibility.
- Use bounded process-tree commands and retries. Never clear unknown locks, stop markers, journals,
  leases, circuit breakers, attempts or receipts. Investigate recorded process identity before action.

## Environment and entry points

- Target Minecraft 1.21.1, NeoForge 21.1.268, Java 21; pins in `tools/toolchain/lock.json`.
  Setup and repair: `docs/agent/TOOLCHAIN.md` and `docs/agent/PYTHON_LOCAL.md`.
- Fresh PowerShell activation uses the project-local tagged Python and Packwiz wrapper:

```powershell
Set-Location C:\EoG
$p='.\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
# If Packwiz wrapper is missing or needs repair, run this before activation:
& $p -I -B .\tools\agent\run_bounded.py --seconds 150 -- $p -I -B .\tools\toolchain\repair_packwiz_wrapper.py
. .\tools\toolchain\activate.ps1 -PythonTag eog-py31317
```

The repair command is only needed if the wrapper requires repair; it builds offline using pinned Go.
Activated Packwiz defaults to project-local cache and configuration. Explicit caller flags can override.
The texture workflow and the two appearances are in `skills/eog-textures/STYLE_GUIDE.md`.

## Research checkpoints

At 2026-12-15 13:59 -03:00 the saved progress files reported the following, not proof of liveness:

- Modrinth source queue: 1,690 of 1,694 eligible attempted; 1,444 captured, 208 index-only,
  38 deferred; 522 predeferred of 2,216 total. Source bytes are evidence, not completed analysis.
- Candidate queue: 139 attempted, 131 candidate-only and eight deferred; 1,444 source captures
  and 214 index-partial reported. Candidates remain unmerged and are not compatibility proof.
- Non-Modrinth bulk queue: 34 of 127 processed or explicitly deferred. `manifest:000004` and
  canary `excluded:000426` have interrupted claims requiring reconciliation. Preserve their receipts.
- Static JAR queue: 17 of 1,803 candidates audited, plus three predeferrals; observations are
  historical static evidence, not executed JARs, target-version selection, or compatibility proof.
  Preserve rights holds and verify identity, permitted acquisition and published hashes before analysis.

The coordinator journal recorded research round 1 with no blocked reason. The initial automatic
switch to static had not yet been verified. Inspect its journal and process identities, not old PIDs.
`docs/agent/RESEARCH_SLICES.md` explains safe status, stops, recovery and ownership. It cannot
prove each worker advances from aggregate freshness; other shared phases can delay static indefinitely.
Do not prepare over its existing journal. Other research phases are independently managed.

Read small bounded status outputs and inspect the returned project-local logs:

```powershell
& $p -I -B .\tools\agent\run_bounded.py --seconds 60 -- $p -I -B .\tools\agent\research_slice_coordinator.py --status
& $p -I -B .\tools\agent\run_bounded.py --seconds 60 -- $p -I -B .\tools\agent\modrinth_capture_queue.py --status
& $p -I -B .\tools\agent\run_bounded.py --seconds 60 -- $p -I -B .\tools\agent\modrinth_candidate_queue.py --status
& $p -I -B .\tools\agent\run_bounded.py --seconds 45 -- $p -I -B .\tools\agent\mod_context.py search 'Create' --limit 5
```

Queue checkpoints are in `.cache/agent/` under the respective queue names; compact lookup and
pagination are documented in `docs/agent/MOD_CONTEXT.md`. Unknown means unknown, not absence.

## Agents and verification

- NVIDIA model: `nvidia/nemotron-3-ultra-550b-a55b`. Cooperative project limits are 16 agent
  slots, 80 locally measured request starts per rolling minute and 40 per key. External clients and
  provider arrival times are outside that guarantee. Keys are private; never print or commit them.
- Prefer NVIDIA for suitable independent routine analysis; use Claude Sonnet/Opus for harder work,
  and Haiku only when Claude Code integration is crucial. See `docs/agent/NVIDIA_BUG_REVIEW.md`.
- The review team and batch produce hypotheses requiring independent checks. All 101 planned file
  windows returned responses, but collection does not prove cross-file review or current coverage;
  some source files changed afterward. Check `docs/agent/PREPARATION_REVIEW_BATCH.md`.
- Fresh-shell full preflight passed 214 modules plus reported setup/build/packaging checks at the
  earlier checkpoint: `.cache/agent/logs/dff6dfa6c4e44a6d894e3f36ba16e006.log`. The coordinator
  and compact lookup changes postdate it; their targeted installed suites passed separately:
  logs `54f82cb8e350451a849092e8b956dfca`, `da74f59190a5429894b48258a69db8ec`,
  `2c24842541da4dce9a62b4b8f8d211cd`, `9fbd51be981048ecaf55c6065542f35e`,
  `26aadacfc650449e99e40b07702705c4`, `8cdeee503f9c4f8784e241f336e65dcd` and
  `395a352e7de54e98a477eca002a3eba0` under `.cache/agent/logs/` with `.log` extension.
- Claude entitlement, interactive discovery/hooks, end-to-end autonomous operation, actual game
  compatibility and client acceptance remain unverified. Static tests do not establish these.

## Next actions

1. Verify coordinator and each queue independently, including the first safe static switch; reconcile
   interrupted claims from saved evidence without guessing or resetting budgets.
2. Complete research for every preserved mod, including non-Modrinth leads and rights-permitted,
   hash-verified JAR analysis; record sources, uncertainty, dependencies, interactions and risks.
3. Review and merge supported findings into the canonical index; assess cascading effects and
   independently verify reported bugs and current-source preparation-review claims.
4. Run a fresh bounded full preflight after later changes, when phase coordination permits:
   `& $p -I -B .\tools\agent\run_bounded.py --seconds 2400 -- pwsh -NoProfile -File .\tools\toolchain\preflight.ps1 -Full -PythonTag eog-py31317`
5. Resolve remaining blockers, update this notebook with measured results, then commit and push the
   authorized setup branch. Declare readiness only after all required checks and scope are complete.


2026-12-15 current research checkpoint: A guarded static import for manifest:000001 succeeded (log 7ca143a38ae54ab181721738bf9841f7). Independent comparison found 2,216 records in the same order, exactly one added attempt and finding on that record, and 2,215 other rows byte-identical. Baseline overlay SHA-256 was 23932184bf37612b855a800ff28dc636f60c27c5b71778fb670af4127f31dbdc; new overlay SHA-256 was 923d7c43f28fe54b0444814fdf3aa74113805d0dd1783343e33f087cf243aea8. Baseline backup and immutable batch/provenance are preserved. Candidate-only static evidence is not runtime compatibility. Derived index is stale and the refresh prototype is NO-GO: tests proved an external-edit overwrite race and mixed-generation reader window. Do not force a rebuild.

The import adapter/queue and optional supervisor are installed and tested. An earlier Windows access denial and a later preparation deferral are documented by logs d904234b086c4a8691fff52b859ec52c and 3df86768a4374a4981c8a7a10fd668dd; the exact holder and cause were not established. Prior immutable artifacts must be preserved. Static-import supervisor stopped in reconciliation_required on manifest:000005, diagnostic TimeoutError at import_prepare_locked. The queue and supervisor pending claims, adapter lease, and our queue stop marker remain; no process should retry or clear them until exact reconciliation. The saved overlay still matched the pending baseline 923d7c43f28fe54b0444814fdf3aa74113805d0dd1783343e33f087cf243aea8 at independent read-only check. No immutable static batch was observed after this attempt began. Inspect .cache/agent/static-import-queue/ and actual process identities; the diagnostic stage is prepublication in the reviewed code but exact child/version binding still needs proof. The reviewed exclusive-handle static_import_reconcile.py and tests are installed but have not been applied; see STATIC_IMPORT_RECONCILIATION.md. See STATIC_IMPORT_SUPERVISOR.md.

NVIDIA checkpoint 2026-12-15T19:58Z: five bounded batches completed; their outputs are unverified source-backed drafts, not completed mod research. The supervisor was restarted as PID 5200, log tag 6ad38fd30de444d88fe17e8d683cdd82, with at most 100 batches or 24 hours for this invocation. Check .cache/agent/nvidia-driver-supervisor/journal.json and actual process identity; it can stop on errors or budget and does not autonomously research non-Modrinth mods, analyze JARs, validate compatibility, or finish the canonical index. The older waiting job stop marker remains preserved. README worker PID 19640 and source-only merger PID 32544 were resumed and are waiting for source phase/producers; verify actual status.

Coordinator remains stopped after candidate_checkpoint_unverified (stderr .cache/agent/research-slice-coordinator/335fbd4fb12f47bca5c4399cbff5e9e9.stderr.log). The candidate worker exited on a resource-wait timeout, its stale running checkpoint is not proof of a clean stop, and old child launches had no durable lease. Preserve the coordinator stop, slice markers, candidate claims and journal; do not invent a stopped checkpoint or reset budgets. A future child Job/lease guard and conditional recovery are staged but not installed. The conditional recovery and a quarantine-aware static-continuation change are staged only. Their isolated coordinator, fairness and recovery tests passed (logs d2f4170fff5d41ea975de59d0cc9f221, 8414b189430d4d698fa8c877db7f1def, d291eeae56224db6bfe68eb43bf26e04 and 4a01b9d068554fd285e6f2580eb41d93). The installed coordinator still does not accept the quarantined final-scan status. Two NVIDIA review requests failed with timeout or empty-response categories (sanitized log 9d74c0ce964d449a9adb4549e467ece6); neither verified the staged diff. Current staged coordinator SHA-256 e895e1a2741209df2b4521def1fbdf7b35c6a8b1916f4e9331d433c657b80dcc and candidate queue SHA-256 8d2909a9515f8309cf66dda69136e49eb612f82263992068b0a96035dfc91206. Independent verification and a safe legacy-child handoff remain required before deployment. The independent JAR scan and full unattended index pipeline are not currently running. The non-Modrinth canary has an old interrupted_requires_reconciliation checkpoint; do not reset it.

Fresh-shell full preflight passed 228 isolated shards and all listed build, packaging, tooling and pixel-workflow checks at the then-current checkpoint (log 18c8070a8dc44ea29848cc2ccddc52c1; summary .cache/toolchain/preflight-test-runs/5b662fa5e9794ce6b54b5d74a8c23433/summary.json). Later import diagnostic changes passed five installed focused suites but postdate that full run. Claude live discovery, authentication, actual gameplay compatibility and complete mod research remain unverified.

Failure-label safeguard: mod_index.py rejects new failed transitions through its canonical merge until a receipt-backed verifier of ten genuinely distinct leads is implemented. Historical failures are preserved, not certified. Old processes need coordinated restart before the guard applies; external edits remain outside it. See FAILURE_GUARD.md. For current canonical overlay findings while the derived index is stale, use mod_context.py detail <record-id> --section current-findings; installed live verification log 6981b9b58eb241f7a0c1b47905e6e30c and summary aaa83a0f6d714bd19abc2fbe610430a3.

2026-12-15 additional staged integration checkpoint: The staged quarantine status would previously make the source-only merger, legacy source merger and README phase fail as an unknown state. Staged copies under .tmp/candidate-conditional-recovery-stage/ now recognize it as waiting, never as completed research. These changes are not installed. Isolated tests passed: source-only regression 6b0c87e463a7471ea5e2a8e36dc1647e and quarantine tests 6f28fd1d98f540fdac7b913992332c57; README and legacy quarantine tests 388a83d5e42746ed97c100b9360e524f; existing README regression f93ada800c574730816680742eb569ca. All log names are under .cache/agent/logs/ with .log extension. The two NVIDIA review requests failed, so these changes still need independent verification and a safe quiescent handoff; do not deploy or reset uncertain claims automatically. The NVIDIA batch driver last reported seven completed bounded batches and a further active batch; confirm current state and process identity. These batches remain unverified drafts and cannot finish the full index on their own.
2026-12-15 staged recovery correction: With a conditional quarantine marker, a rights-held candidate can be omitted from snapshot_jobs; the old staged scanner could then return scanned and report final completion despite the unresolved quarantine. A simulated hidden-record regression reproduced the issue (10ff3b30dcf944489a671fcfddd0513b; that run also used the wrong coordinator fixture). The staged scanner now keeps the final state quarantined whenever the marker exists, including when records are hidden. All six correctly configured isolated recovery tests passed (3d31de6e084742e6844dd2d011cd0ee1), as did the 29 candidate queue regression tests (3e078b1eb3464095a2cc5f69bf96b958). The earlier candidate staged SHA in this notebook is superseded: 2434bb4a32adb1872ada2a98dc7fd3291d7d50fa6e802458e223215c64a0f08a. This remains staged and uninstalled; the historical-child limitation remains unresolved. A bounded focused NVIDIA review was started as PID 16820 at 2026-12-15 17:28:45 local, output under .cache/agent/candidate-recovery-review/focused-launch.stdout.log and the same directory; verify its process identity and result. It may have read the staged diff before this correction; do not interpret its response as review of the current bytes.
The focused NVIDIA recovery review ended without a review: both tasks reported NVIDIA_ALL_KEYS_FAILED (empty responses and/or connection timeout), as recorded in .cache/agent/candidate-recovery-review/focused-99c4290f8c384194a5515e3d5aaa24c2.json. It did not approve any staged code. At the subsequent observation the separate NVIDIA research supervisor and its current child were alive; the prior batch recorded 14 candidate_unverified and two deferred, while the active batch reported eight candidate_unverified, one pending and seven started. These are drafts, not validated mod research. Recheck live processes and checkpoints before acting.
2026-12-15 controlled import handoff: The saved supervisor PID 6976 was reused by IdleScheduleEventAction.exe; Windows denied OpenProcess, so the first read-only preview safely stopped at process_live_or_unknown and no import state changed (diagnostic 2348124c438c4fb4b8b064bd702e09ed, identity test 9424f453489e4333a9498ce4afbc5d54). All three workers were restarted. CIM reports the new process creation at 2026-12-15T19:59:37.666946Z, later than the transcript-attested old supervisor creation at 18:58:21.9370016Z. The installed reconciliation tool now accepts an unambiguously newer CIM PID creation time as supplemental proof, never a failed/empty/same/older query; it still requires all original process, baseline, code and quiescence guards. Installed tests passed: PID proof ae2bc6eb18154302bf709295462dc4bd; full reconciliation suite 29bc62cd8c5548658be24c4cc7161957; live PID check 7b956132ff3747b19d028f268de12b39. Code and baseline precheck passed de63b2ebe9f44da6bdbc391caa474119; preview with workers active correctly stopped at related_process_live_or_unknown b245fcae6002435b82c292559e6092ed. A second cooperative pause was requested so reconciliation can be previewed and applied only after workers actually stop; then restart the NVIDIA supervisor and both waiting workers. Do not probe shared locks while workers are live. Original historical-child uncertainty and the separate candidate coordinator blockage remain.
2026-12-15 17:50 -03:00 import reconciliation: After the recorded workers stopped, the reviewed guarded procedure quarantined manifest:000005 without retrying it (operation a1573a276b5c234cf052ea0a3df34d2dfb297ebf26aaed0c8cc793c6db4d6435; apply log 9df6dcc35e78465e9cbd98239c2c6ce2). The receipt preserves its one attempt and explicitly does not establish the historical outcome. The research-findings overlay remained SHA-256 923d7c43f28fe54b0444814fdf3aa74113805d0dd1783343e33f087cf243aea8 at verification. A bounded one-record queue run completed (a53d02c5f8b44ba1a40238d883919a46); manifest:000003 was recorded retryable after a lookup timeout, and no overlay change was observed. Static importer supervisor started PID 23844 at 17:53:05 local with up to 16 bounded cycles, log tag 8e48cfb863e7488689d64da7558cb757 under .cache/agent/restart-20261215/; its first checkpoint reported snapshot_retryable/rights_gate_busy. Inspect current process identity, journal and circuit status; do not assume it will finish. The NVIDIA supervisor restarted PID 24244 and its resumed child PID 23572; nine batches were complete at restart. The source-only and README waiting workers were restarted through 7200-second bounded wrappers PIDs 19304 and 11896, respectively, log tag 6dd70d5fb167496f9a01bb0304a459aa. These PIDs are historical; verify current identity before acting.

The documented reconcile CLI originally caused its process census to count its own command line because an archive argument contained static_import_queue.py. The installed tool now accepts a bounded project-local JSON argument array via --arguments-json, with --apply separately explicit; all original guards remain. Tests ff303634d34a4367acc80a90952e53b7 and f3406813be8447728f929c4c43973761 passed. Full fresh-shell preflight postdates neither this change nor the current workers and must be repeated under appropriate quiescence. The candidate research-slice coordinator and separate JAR scan remain blocked; the complete index and actual gameplay compatibility are not verified.
2026-12-15 later static-import checkpoint: The importer encountered repeated rights-gate contention while the NVIDIA research job was active. A read-only rights-guarded diagnostic itself timed out (0e967c4c106f456ca90d079e2b63e3d3); this shows contention at that observation, not the exact cause of every prior child failure. A cooperative stop was requested to avoid consuming more saved retries. Before it stopped, the supervisor entered reconciliation_required on manifest:000012, diagnostic TimeoutError/import_prepare_initial; pending fingerprint ac3699b5ba1b837cebdd6b54708cd41fbe69efc6e2e3a7aecf1c082f9731a355 and baseline 923d7c43f28fe54b0444814fdf3aa74113805d0dd1783343e33f087cf243aea8. The queue stop marker remains. The mutable diagnostic label and unchanged overlay do not prove historical non-publication or that no immutable output was created or removed. Preserve the pending ledger entry, supervisor journal, child lease and evidence. The old manifest:000005 quarantine and its receipt remain intact. Static importer must not be restarted until this new claim is safely reconciled; NVIDIA was still running independently with ten completed bounded batches at the last check.

For future cases, .tmp/initial-prepublication-stage/ contains staged importer, adapter and queue changes that return a distinct in-memory sentinel only when the initial prepare raises an exact TimeoutError before publication. The queue accepts only the matching diagnostic and retains the existing two-attempt bound; later-stage failures remain ambiguous. All 41 isolated focused and regression tests passed (1c2b42a0865746d3b9a05e552617bb44). This fix is not installed and does not establish the historical outcome of manifest:000012. Staged SHA-256 values: importer 55d27ecca7d1b0199fc260d68e8635b154d748d63de6e86880487d91b617d968; adapter 8efa0ed6662208e02798b276a059a6f45408e7af1fab152e34bd2038751f4e6d; queue b9c216cefdd418939e89d78820184b347addb8011c77173ba39d3166c7b9fc2c. A separate staged supervisor change handles exhausted rights-snapshot retries with bounded cooldown only after confirming no pending claim or child; focused tests b5567388b9b34792afc58affb2ac66b4 and regression 2484d558bdbf49e28a6c376c90adfb2d passed. It is also not installed and does not fix the existing pending claim. Review all pinned-code and historical-attestation effects, and use a safe quiescent handoff before deployment. Existing exact-case reconciliation tooling is scoped to manifest:000005 and must not be reused for another record by merely relabeling it.
2026-12-15 18:21 -03:00 static importer recovery: manifest:000012 was quarantined with its attempt preserved (operation 5eba50a3e48f5c736691f74737d8bb85116e39f92638cead14d7115a84180bd6; preview 0664d002c9214e4b95dcefa2c122a2eb, apply b8203a693f80411fa144a7972aad2dc2). Its supervisor PID 23844 was required to be absent; the recorded start time is a one-second lower bound, not an exact identity. Historical loaded bytes, removed output and actual failure point remain unproven. The older manifest:000005 quarantine remains. Installed importer/adapter/queue now distinguish an exact initial pre-publication timeout using an in-memory token; later or subclass timeouts remain ambiguous. The supervisor treats exhausted rights-snapshot retries as a cooldown only after checking no pending claim and a dead previous adapter, within its finite cycle budget. Earlier source files and their timestamps are preserved in .tmp/static-import-prior-installed-20261215/. Both historical code-pin checks passed da43d0c065e14da590f782afe17854d8; installed focused test logs d0617510cb904757b70113953f7074ae, d8d154945bfb467b84de61e0709fa1f4, 38caff10ecb8488c9487abcbf8baa4f9, ee7a35e5e87d452d8f04eddfb2bc6d37. Full preflight still needs rerunning when worker coordination permits.

A quiet-window one-record run completed with no pending claim and imported source-linked static evidence for manifest:000006 (24ebc90b723343d8849a594dcc3bb8ed); overlay SHA-256 immediately afterward was bce189efc1d4ee853afe5d72bcaffef38258a9c4cff4b42577d4347cdfa7d670. Static evidence is not runtime compatibility, and the derived index remains stale. At restart the NVIDIA supervisor PID 19304, its child PID 20080 and eleven completed batches were observed; the static importer supervisor PID 2012 and its queue child PID 32684 were running. Source-only and README workers were started via bounded wrappers PIDs 15272 and 18164. All four were started 2026-12-15 18:21:19 local with log tag 586a7021a8894e6d882c989a9e4f4864 under .cache/agent/restart-20261215/. PIDs and progress are point-in-time observations: verify process creation and current journal before acting. The importer has 16 bounded supervisor cycles and may still stop on ambiguity or contention; the other two wrappers expire after 7,200 seconds. The separate JAR scan coordinator, non-Modrinth analysis, complete validated index and readiness remain unfinished.
2026-12-15 18:36 -03:00 static audit timeout update: While the NVIDIA workload was active, a rights-guarded diagnostic timed out (34bd509096dc446bb51ec9d65cfbcb9f); this observation does not prove the cause of earlier audit child exits. The installed snapshot auditor now emits exit 75 only for an exact TimeoutError and emits no exception text in that case. The importer propagates that precise temporary condition before publication; ordinary child failures and timeout subclasses stay guarded. Existing deferred records and spent attempts were not reset. Installed timeout tests passed 5ab3d3e058ba4670a8bdee4722b601fa; snapshot regression c4706c40610d48258f0d482b7df3cdfd; historical reconciliation suites bfd555659b73464989cd810a24bc8961 and 4d716f5370254d3090cf63cdd36c864b; both historical pin checks de6f4a5163ca4c67911aed0ce43cd4f5. The old installed files remain under .tmp/before-audit-timeout-upgrade-20261215/. The files were atomically replaced with the importer stopped; NVIDIA workers were not stopped. The full preflight still needs an appropriate quiescent run.

A bounded one-record check alongside the NVIDIA workload imported static evidence for manifest:000008 and cleared its pending claim (c14fdad42f874f51bd401134aa17ffd4). Overlay SHA-256 at a subsequent point-in-time observation was a26077db7b0eb79b1f7e61fa1dab2e9d820aea508f347b1d7500c4dd7487c552; it can change while the importer runs. The static-import supervisor was restarted with 16 bounded cycles as PID 26092 and child PID 23420 at 18:36:07 local, log tag 1918879d5dfe429d821bbffb17c506dd under .cache/agent/restart-20261215/. NVIDIA supervisor PID 19304 and child PID 33500 were observed alive with twelve completed batches. These are point-in-time observations, not proof of future completion; check live identities, saved checkpoints and any new deferrals. The static scan coordinator and full validated index remain incomplete.