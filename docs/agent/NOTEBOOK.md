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

NVIDIA: reviewed bounded scheduler and driver passed offline suites, including 70 scheduler tests (log c15bdd4499504cefbcf6fa49385ac434) and 12 driver tests (log 4d23ac7d84d84c889ff3ef37141a69fa). Bounded pilot run 0c16a639b01e4d52adc3253c3303c5e0 completed with 14 unverified candidates and two generic guarded_worker_failed deferrals; zero started claims remained. After three completed batches, the supervisor was stopped at a clean boundary for an importer update, restarted as PID 30476 and later PID 3600, bounded to 100 cycles and 24 hours. Another supervisor stop was requested after the current batch so pending-claim recovery can run without overlapping workers; preserve that marker and resume only after the child has settled. Inspect .cache/agent/nvidia-driver-supervisor/journal.json, driver journal, job progress and actual process identities; waiting is not model activity. The old waiting job was cooperatively stopped and its marker preserved. The coordinator's paused drain deadline was extended with the reviewed hash-guarded recovery (log a25ebd0705f6489da1e7cd29f746f4ec), preserving original checkpoint freshness. It resumed PID 4936, completed a static slice and returned to research, then exited in round-8 draining with candidate_checkpoint_unverified (stderr .cache/agent/research-slice-coordinator/335fbd4fb12f47bca5c4399cbff5e9e9.stderr.log). The candidate worker had previously exited on a resource-wait timeout; its stale running checkpoint is not proof of a clean stop. A coordinator stop was subsequently requested and must be preserved until candidate claims and identities are reconciled. Journal snapshot SHA-256 4a082de7671613de3b2275a47b6b8af8cf80ae7eb68cd6a64b949b9fabf4d8e7, STOP SHA-256 a063512e128147fd662ff566179e3528906b4e9f929fa31313a9d1c7a1427a68. The NVIDIA supervisor was stopped at a clean batch boundary and restarted as PID 3600; verify its current process identity and journal. Inspect real process identities and current hashes, use guarded drain extension if needed, and resume only owned stops. README is running; source-only remains stopped to preserve the exact overlay baseline for pending-claim reconciliation. Inspect current journals and process identities rather than relying on these point-in-time PIDs. A non-Modrinth canary has an old interrupted_requires_reconciliation checkpoint and must not be reset.

Fresh-shell full preflight passed 228 isolated shards and all listed build, packaging, tooling and pixel-workflow checks at the then-current checkpoint (log 18c8070a8dc44ea29848cc2ccddc52c1; summary .cache/toolchain/preflight-test-runs/5b662fa5e9794ce6b54b5d74a8c23433/summary.json). Later import diagnostic changes passed five installed focused suites but postdate that full run. Claude live discovery, authentication, actual gameplay compatibility and complete mod research remain unverified.

Failure-label safeguard: mod_index.py rejects new failed transitions through its canonical merge until a receipt-backed verifier of ten genuinely distinct leads is implemented. Historical failures are preserved, not certified. Old processes need coordinated restart before the guard applies; external edits remain outside it. See FAILURE_GUARD.md. For current canonical overlay findings while the derived index is stale, use mod_context.py detail <record-id> --section current-findings; installed live verification log 6981b9b58eb241f7a0c1b47905e6e30c and summary aaa83a0f6d714bd19abc2fbe610430a3.
