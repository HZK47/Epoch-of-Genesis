# Nemotron research scheduler

This scheduler makes a single resumable pass over a snapshot of the mod research index, with up to eight independent NVIDIA Nemotron requests. It uses the existing project-local `tools/agent/nvidia_mcp.py` bridge and its configured key list and shared 40-starts-per-rolling-minute limiter. The bridge is a machine-local prerequisite and may not be tracked in Git; other applications using the keys do not participate in this limiter.

For Modrinth-linked records it obtains fresh, bounded project metadata and up to three provider-tagged 1.21.1 NeoForge versions, and supplies the attributed excerpts to Nemotron. Project/version metadata and model outputs are untrusted. A parseable result is **not** evidence that its claims are accurate, that an artifact is usable, or that the mod's research is finished. Source claims must be checked independently before any manual merge into `docs/research/research-findings.jsonl`. This scheduler does not download or inspect JARs, resolve all compatibility issues, or perform gameplay testing. Non-Modrinth-linked records are explicitly deferred. Rights-held records and known aliases are skipped.

Each task has a 360-second worker deadline, provider requests have bounded retries, and the existing bridge tries configured keys in order. The complete queue has no clock deadline; it stops after the finite queue is processed, when a stop is requested, or after repeated service failures. It writes checkpoints after each record and will not launch a second scheduler while the first holds its lock. Partial provider snapshots include response hashes but not complete response bytes; hashes cannot independently prove those snapshots.

From PowerShell in `C:\EoG`:

```powershell
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py --status
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py --stop
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py
.\.tools\venv\Scripts\python.exe .\tools\agent\nemotron_scheduler.py --retry-failed
```

Stop waits for up to eight active workers to finish or reach their individual deadlines. The normal start resumes records without saved results. `--retry-failed` additionally retries eligible failed records once; previous results are preserved in the history directory. Do not run either start command while the existing scheduler is running. The queue is a snapshot and progress notes if the index had changed at startup; a changed index requires explicit reconciliation before a fresh queue is created. The scheduler does not automatically follow later additions.

Progress, output files and logs live under `.cache/agent/nemotron-research/`; these files are ignored by Git. Check the process as well as the progress timestamp: an unexpected shutdown can leave a stale `running` status. Do not delete lock files while a worker is active.
