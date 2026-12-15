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


2026-12-15 live scheduler: first eight-record static slice ended with seven audited and one deferred (BlockUI, `rights_identity_unverified`), then research round 2 restarted with all three managed PIDs live. Static checkpoint: 24 audited, 1 deferred, next index 25 of 1803, plus 3 predeferrals. Competing phases can delay static, and aggregate freshness is not a per-worker heartbeat. The reviewed static import adapter is installed and its eight synthetic tests passed (log 2c292351f92442f588ecef1f580a813c); no live canonical import has been verified. The compact lookup now fails closed if owner identity inputs change and reports index-input freshness; its live findings and static views passed (logs e395f9199f4b40069e1e48b150d19b98 and 1c71aa4c35e44b2180df505a1a67d7f4).

2026-12-15 import checkpoint: `static_import_queue.py` and its diagnostic adapter passed 26 and four focused offline tests (logs 2693dff5a5e0402994254ce4d69c785f and 688ed122acdb4d05aa46318b335bbfc0); the queue has not run live. A real one-record adapter preview succeeded (d46edfa65a124ecaafa57a0b8191ed3d); its later guarded merge returned `merge_outcome_unverified` (a32f36eb1cc5460b8c9e7dcce0ecd361). The research overlay remains byte-identical to saved baseline SHA 23932184bf37612b855a800ff28dc636f60c27c5b71778fb670af4127f31dbdc; immutable batch/provenance files were created and must be preserved. One reviewed instrumented retry also deferred with `research_lock`/`ValueError` (18ad54e244a14e0dabd4f26d28a4ac3f); overlay remained at the same baseline. A subsequent diagnostic identified Windows access denied during the overlay replacement (PermissionError, WinError 5; log d904234b086c4a8691fff52b859ec52c). The OS error does not identify the holder or distinguish sharing contention from an ACL. Do not blindly retry; reconcile preserved batches and test any coordination fix first. A successful overlay merge does not automatically refresh the derived index.

Failure-label safeguard: `mod_index.py` now rejects new `failed` transitions through its canonical merge until a receipt-backed verifier of ten genuinely distinct leads is implemented; historical failures are preserved, not certified. Focused installed tests passed (logs 53df4af95084422db2647453ba4c1b29 and c76c1c08852b49438e71809cb24a47c2). Long-lived processes loaded before this change need a coordinated restart before the guard applies to them; direct external edits remain outside the guard. See `FAILURE_GUARD.md`.


2026-12-15 NVIDIA batch checkpoint: The reviewed bounded scheduler was installed and pushed in 2dac18c; six installed offline suites passed 70 tests (log c15bdd4499504cefbcf6fa49385ac434). It does not itself provide continuous operation. The separately reviewed driver is installed and passed 12 offline tests (log 4d23ac7d84d84c889ff3ef37141a69fa); it has not been launched. The legacy scheduler was cooperatively stopped while waiting for phase locks; its stop marker and checkpoint are preserved (log ea3fd37a67264b889cae4c1f41aa9e88). A coordinated handoff is needed before a live pilot. Import diagnostics were pushed in 93c52b7.


2026-12-15 import checkpoint update: The reviewed Windows sharing fix passed installed offline tests (log 3d89ddd50ab64261be0fcdd534c00f3b). A subsequent guarded live attempt deferred before publication with rights_or_evidence_unavailable (log 3df86768a4374a4981c8a7a10fd668dd); the overlay remained SHA 23932184bf37612b855a800ff28dc636f60c27c5b71778fb670af4127f31dbdc. The exact cause is being diagnosed. The reviewed static supervisor is installed but not started. A derived-index refresh prototype is NO-GO: independent tests demonstrated external-writer overwrite and mixed-generation reader races. Do not use it live.
