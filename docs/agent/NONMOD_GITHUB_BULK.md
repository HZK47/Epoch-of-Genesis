# Non-Modrinth GitHub discovery queue

This finite queue preserves all rows whose original source is non-Modrinth or blank. It processes manifest rows first, then reserve and excluded rows, preserving original order within each group. A row's position is research priority only: no mod is selected, removed, failed or declared complete. Held or identity-unverified rows remain explicit deferrals. Search results are unconfirmed namesake candidates, not authenticated project identities.

The coordinator uses the separately reviewed `nonmod_github_canary.py` for each exact record, with a shared bulk queue hash, provider circuit, receipts and result state under `.cache/agent/nonmod-github-discovery-bulk/`. It does not modify the standalone canary state. Work waits for the standalone canary's worker lock and uses one bounded child at a time. A persisted standalone provider-denial circuit stops bulk requests; an interrupted or unverified standalone claim instead defers that exact row and allows unrelated rows to continue. It does not infer that an ambiguous claim was a denial or retry it. A direct child PID and creation time are durably recorded before authorization; after a crash, a live or unprovably dead child blocks a new launch. An interrupted bulk claim is preserved and deferred for that record once the child is proven exited and no provider circuit is open; unrelated records can continue. A provider circuit or failure to persist one stops the queue globally. Interrupted claims still require explicit reconciliation and are never automatically reset. The waiting finite queue has no overall deadline, but each child has a 2,400-second bound and process-tree cleanup.

Each child uses current identity and rights checks, the shared GitHub limiter, bounded requests and the canary's durable circuit and record-attempt rules. HTTP 403 or 429 from any endpoint stops the queue. No JAR is downloaded or executed, no model is called and no canonical index is merged. A `queue_exhausted` status means this discovery pass observed or deferred each row; it does not mean the mod research is complete. Source/API content is untrusted, mixed search bodies are not retained, and unknown project associations remain unresolved. Windows lock fairness is not guaranteed. Status can be stale after an unexpected process exit; check process liveness and the active-child lease.

Bulk coordinator checkpoint replacements retry a Windows sharing/access denial at most twice after confirming the prior bytes have not changed. Other errors remain visible and block. This does not change the canary child's own write behavior; a child write failure can still interrupt the batch and require inspection. The check coordinates project writers; an uncooperative writer can race between the check and replacement.

The first queue is already prepared and has been started. Inspect its status and actual worker liveness before considering a restart from PowerShell in the project folder:

```powershell
$p = '.\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
& $p -I -B .\tools\agent\run_bounded.py --seconds 30 -- $p -I -B .\tools\agent\nonmod_github_bulk.py --status
```

To run the finite queue in the background after checking existing state, use a hidden project-local process and project-local logs:

```powershell
$root = (Get-Location).Path
$logDir = Join-Path $root '.cache\agent\nonmod-github-discovery-bulk'
$python = Join-Path $root '.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
$worker = Join-Path $root 'tools\agent\nonmod_github_bulk.py'
Start-Process -FilePath $python -ArgumentList @('-I','-B',$worker,'--work') -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput (Join-Path $logDir 'worker.stdout.log') -RedirectStandardError (Join-Path $logDir 'worker.stderr.log') -PassThru
```

Request a graceful stop with `--stop` under the same 30-second bounded wrapper as `--status`. `--resume` clears the stop under the worker lock but does not clear attempts, circuit, queue or child lease. Do not delete a circuit, result or lease to force progress. The exact queue checkpoint and any interrupted claims are recorded in NOTEBOOK.md; preserve them.
