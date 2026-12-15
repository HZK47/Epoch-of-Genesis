# Cached JAR static-evidence batches

This workflow inspects only project-local, source-linked catalog candidates with current permitted identity and rights checks. It performs no JAR execution, archive extraction, Minecraft launch, provider request, model call or canonical index write. The immutable snapshot auditor enforces exact record ID, expected SHA-256, canonical cache filename and a 128 MiB snapshot cap. A report contains scoped static observations and is not evidence of runtime compatibility, complete behavior or release selection.

Queue preparation retains distinct catalog candidates, places manifest records before reserve and excluded records, and records unsupported or ambiguous rows as predeferrals. Each audit rechecks the exact catalog entry, row/source-linked evidence and receipt. Held, unverified, missing, oversized, changed or otherwise unsupported candidates remain explicit deferrals; the lists and rights policy are not changed. Reports and hash-bound evidence stay under `.cache/agent/static-jar-evidence-pass/` for a separately reviewed provenance importer. No automatic merge is provided.

`--batch` advances at most 16 queue entries by default, configurable from 1 to 64 with `--batch-size`. The completed-prefix checkpoint is bound to the queue hash. Repeating batches resumes the next prefix; a crash before checkpoint advancement causes that batch to be reconsidered, with already-produced results revalidated. Counts describe historical candidate observations at scan time, not the current bytes of every artifact. Each child attempts at most 4,096 classes, up from the earlier 1,024; a 1,742-class archive fits the count limit, but byte, per-class and time bounds may still cause partial results. Check `class_scan.skipped_due_to_limits` and the retained report before characterizing coverage. There is no full-scan continuation in this version. The strict per-child deadline is 120 seconds. The systemic circuit stops repeated infrastructure failures. `--stop` requests a stop and `--resume-batch` clears that request under the worker lock.

**Precondition:** the installed batch uses the shared phase/orphan barrier. Source and candidate workers hold phase locks for their lifetimes, so a static batch requires a coordinated graceful drain and later restart of the active research workers. Merely changing files on disk does not update already-running processes. Check process identities and child leases; do not bypass the barrier or clear an unknown lease.

The first queue is already prepared. Inspect its status and active child before considering another run. Project-root commands use the tagged local Python under finite wrappers:

```powershell
$p = '.\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
& $p -I -B .\tools\agent\run_bounded.py --seconds 2400 -- $p -I -B .\tools\agent\static_jar_batch.py --batch --batch-size 16
& $p -I -B .\tools\agent\run_bounded.py --seconds 30 -- $p -I -B .\tools\agent\static_jar_batch.py --status
& $p -I -B .\tools\agent\run_bounded.py --seconds 30 -- $p -I -B .\tools\agent\static_jar_batch.py --stop
```

An outer timeout can interrupt a batch and does not reset its claims or circuit. The batch does not download missing artifacts or prove compatibility, and `queue_exhausted` covers only this static candidate queue. The first static pilot and current queue checkpoint are recorded in NOTEBOOK.md.
