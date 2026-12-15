> Current status: this legacy scheduler remains stopped pending a reviewed source-bound replacement; its evidence path does not yet enforce the newer transitive rights and request-time guards. Do not start it based on the historical instructions below.

# Nemotron research scheduler

This scheduler makes a single resumable pass over a snapshot of the mod research index, with up to eight independent NVIDIA Nemotron requests. It uses the existing project-local `tools/agent/nvidia_mcp.py` bridge and its configured key list and shared 40-reservations-per-rolling-minute limiter. Guarded requests may start later; at most eight delayed slots yield a conservative bound of 48 actual starts per rolling minute, assuming a stable clock and no bypassing clients. The bridge is project-local; the private key file and machine-local tools remain outside Git. Other applications using the keys do not participate in this limiter.

For Modrinth-linked records it obtains fresh, bounded project metadata and up to three provider-tagged 1.21.1 NeoForge versions, and supplies the attributed excerpts to Nemotron. Project/version metadata and model outputs are untrusted. A parseable result is **not** evidence that its claims are accurate, that an artifact is usable, or that the mod's research is finished. Source claims must be checked independently before any manual merge into `docs/research/research-findings.jsonl`. The default pass does not download or inspect JARs, resolve all compatibility issues, or perform gameplay testing. Its non-Modrinth-linked records are explicitly deferred; the separate enrichment pass below researches eligible non-Modrinth sources and inspects cached JARs. Rights-held records and known aliases are skipped.

Default-pass tasks have a 360-second worker deadline; enrichment workers have 480 seconds, or 900 seconds when waiting for provider rate limits. Provider requests have bounded retries, and the bridge tries configured keys in order. The complete queue has no clock deadline; it stops after the finite queue is processed, when a stop is requested, or after repeated service failures. It writes checkpoints after each record and will not launch a second scheduler while the first holds its lock. Partial provider snapshots include response hashes but not complete response bytes; hashes cannot independently prove those snapshots.

From PowerShell in `C:\EoG`:

```powershell
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py --status
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py --stop
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py --retry-failed
```

Stop waits for up to eight active workers to finish or reach their individual deadlines. The normal start resumes records without saved results. `--retry-failed` additionally retries eligible failed records once; previous results are preserved in the history directory. Do not run either start command while the existing scheduler is running. The queue is a snapshot and progress notes if the index had changed at startup; a changed index requires explicit reconciliation before a fresh queue is created. The scheduler does not automatically follow later additions.

Progress, output files and logs live under `.cache/agent/nemotron-research/`; these files are ignored by Git. Check the process as well as the progress timestamp: an unexpected shutdown can leave a stale `running` status. Do not delete lock files while a worker is active.


## Source and cached-JAR enrichment pass

`--enrich` runs a separate resumable queue over a fresh snapshot of the canonical index. It reuses eligible first-pass provider metadata, fetches up to two explicitly linked GitHub/CurseForge source excerpts per record, and examines at most one source-linked cached JAR per record using the bounded static auditor, reusing a matching complete outer audit when possible. It passes concise attributed excerpts and lexical bytecode/mixin indicators to Nemotron as untrusted data. It does not download missing JARs or execute mod code. Reports have scan limits; the existing path-based JAR auditor has a residual file-replacement race and does not prove that every runtime code path is understood. Minecraft is not launched.

```powershell
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py --status-enrich
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py --stop
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py --enrich
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py --enrich --retry-failed
```

The initial pass uses up to eight workers. Once complete it automatically makes one serial, rate-aware pass over provider-rate deferrals and one bounded pass over worker/model failures; any newly deferred provider lookups then get their remaining provider retry. Active workers have bounded deadlines, with longer finite deadlines for source waits. Provider and worker/model retry budgets are separate. Previous attempts are saved in history and require a fresh rights check before anyone reads their evidence. `--enrich --retry-failed` retries failures once; rerun normal `--enrich` afterward to process any provider deferrals left by that retry. Sources blocked by HTTP 403, unknown identity, rights holds and missing artifacts remain explicitly unresolved. Do not count retries as independent negative leads.

A result marked `reviewed_unverified` is not a finished mod research record and is not automatically merged into the canonical index. `queue_exhausted` means the finite pass ended, not that research is complete. Results, audit reports, logs and source excerpts remain project-local and Git-ignored. `queue_identity_changed` requires queue reconciliation. If the canonical index changes, `source_index_changed` reports the mismatch at startup or phase completion. A new queue requires explicit reconciliation; never discard earlier results or history.
