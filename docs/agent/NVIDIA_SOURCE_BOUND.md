# Source-bound NVIDIA research candidates

`tools/agent/nvidia_source_bound_scheduler.py` processes a finite, provisional plan of distinct research records with verified original Modrinth project receipts and useful public project text. Default source-bound mode waits for current source and candidate queues to finish. The separately reviewed concurrent batch mode can use already captured source while those queues continue, subject to its bounded phase and rights guards. Both use common phase locks and reject pending JAR transactions before planning; see NVIDIA_BATCH_DRIVER.md and NVIDIA_DRIVER_SUPERVISOR.md for batch operation. It never marks a mod researched, promotes model output to the canonical index, launches Minecraft, or proves compatibility. Non-Modrinth and missing-evidence records remain open for separate research.

Each source-backed job has a project-wide scheduler singleton and at most eight worker processes; that job limit is separate from the bridge-wide ceiling. Current cooperating v2 clients share 16 agent leases and 16 in-flight request slots, with at most 80 local request starts per rolling minute across keys and 40 per key. The provider may enforce stricter limits. Ordered keys remain in ignored project-private configuration. Old in-memory clients and external applications may not use the v2 limiter; they consume provider quota outside these shared counts. See [NVIDIA delegation](NVIDIA_DELEGATION.md) for key order, cooldowns and reconnect requirements.

The immutable job plan bounds total sends to three per enrolled record, with a durable three-attempt record cap across jobs and receipts. The child validates the exact receipt and source, current rights, prompt hash and phase lease before sending and after waits; model responses are local unverified candidates. Source text is untrusted and may contain instructions; this workflow gives the model no tools and does not establish semantic truth. A policy change during an already-started request cannot undo bytes already sent. Each child has a 900-second process bound; the waiting finite job has no arbitrary overall deadline.

From `C:\EoG`, substitute the persisted run ID from `.cache/agent/nvidia-source-bound/active-run.json`:

```powershell
$jobId = '<32-lowercase-hex-run-id>'
$python = 'C:\EoG\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
& $python tools/agent/run_bounded.py --seconds 30 -- $python tools/agent/nvidia_source_bound_scheduler.py --run-id $jobId --status
& $python tools/agent/run_bounded.py --seconds 30 -- $python tools/agent/nvidia_source_bound_scheduler.py --run-id $jobId --stop
# Resume in the background only after checking state and preserved claim history.
$logDir = 'C:\EoG\.cache\agent\nvidia-source-bound'
Start-Process -FilePath $python -ArgumentList @('C:\EoG\tools\agent\nvidia_source_bound_scheduler.py','--run-id',$jobId,'--resume') -WorkingDirectory 'C:\EoG' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir ($jobId+'.resume.stdout.log')) -RedirectStandardError (Join-Path $logDir ($jobId+'.resume.stderr.log')) -PassThru
```

`waiting_for_phase_locks` means no model work has started. An unknown/live orphan is a deliberate stop until its identity and exit are reconciled; a crash before a worker PID is durably recorded cannot be assumed safe to retry. The current job has no automatic process-restart supervisor. Keep private keys, source bodies, model output and job caches out of Git. Do not run the old `nemotron_scheduler.py` evidence path until separately repaired.

## Single-record concurrent canary

The reviewed canary mode processes at most one guarded source record with one worker without waiting for the entire source and candidate queue. Invoke the scheduler with --canary --work --run-id followed by a unique 32-character lowercase hexadecimal identifier. It uses the shared NVIDIA limiter and per-record budget, and may defer after bounded source-gate contention. Its output is a candidate_unverified source draft, not JAR or runtime verification. See NOTEBOOK.md for the observed result. Do not reuse a run ID for a different plan. Existing live workers retain their loaded configuration until restarted.
