# Non-Modrinth receipt-lead ledger

Status observed 2026-12-15 11:19 UTC: the installed ledger is `tools/agent/nonmod_lead_ledger.py` SHA-256 `85aba28b525d4ff9a34883c1a8c39c1f3e5716a6c5aa27a4dba3e26ce1d5e843`. Its state directory `.cache/agent/nonmod-lead-ledger` did not exist, so it had not been prepared or started. The existing README capture checkpoint reported `queue_exhausted`, 127 total jobs, 39 captured unverified sources, four deferred and 84 predeferred. These are observed checkpoint counts, not completed mod research. Recheck current state before acting.

## Commands

From a fresh PowerShell shell in `C:\EoG`, using the independently prepared project-local Python. `--status` creates the state directory if needed, but does not prepare or start a queue.

```powershell
Set-Location C:\EoG
$EogPython = 'C:\EoG\.tools\venv-python-3.13.17-local\Scripts\python.exe'
& $EogPython tools\agent\nonmod_lead_ledger.py --status
& $EogPython tools\agent\nonmod_lead_ledger.py --prepare
& $EogPython tools\agent\nonmod_lead_ledger.py --work
```

`--prepare` snapshots identities from the existing README capture queue and refuses to replace an existing ledger queue. Use `--work` only after preparation. It waits without an overall deadline while prerequisite phases or locks are busy; each lock acquisition is nonblocking and the stop flag is checked between waits and records. In a second shell, request a graceful stop or inspect progress:

```powershell
& 'C:\EoG\.tools\venv-python-3.13.17-local\Scripts\python.exe' C:\EoG\tools\agent\nonmod_lead_ledger.py --stop
& 'C:\EoG\.tools\venv-python-3.13.17-local\Scripts\python.exe' C:\EoG\tools\agent\nonmod_lead_ledger.py --status
```

After the prior worker has exited, resume the same queue and clear its stop request under the singleton lock:

```powershell
& 'C:\EoG\.tools\venv-python-3.13.17-local\Scripts\python.exe' C:\EoG\tools\agent\nonmod_lead_ledger.py --resume
```

Do not delete a queue, claim or checkpoint to force a restart. A changed queue, invalid checkpoint, unknown identity or unsafe path must be investigated; the command reports a blocked/deferred state rather than silently rebuilding history.

## Prerequisites and interpretation

- The Modrinth source queue and its candidate watcher must have the exact, fresh completion checkpoints verified by `github_readme_phase.source_complete()`. The ledger also requires the README capture worker to have exited with a fresh `queue_exhausted` checkpoint matching the bound queue and count. It reads capture receipts directly, so completion of the separate README triage output is not required.
- The ledger shares the source, candidate, JAR coordinator, legacy research scheduler and NVIDIA global locks in the existing order. It checks the shared NVIDIA orphan guard. A busy phase causes waiting; a current held or unverified record remains deferred without opening its per-record evidence.
- Queue, status, per-record ledgers and opaque outcome events are under `.cache/agent/nonmod-lead-ledger/`. The source queue is immutable input for that run. A lead ID is normalized by repository plus README; multiple receipts for the same ID are observations of one lead, not multiple distinct leads.
- A linked receipt is **unreplayed metadata**. The tool does not read the README response body, call a provider, inspect a JAR, invoke a model, select a mod, or write the canonical research index. `distinct_verified_source_reads` remains zero for this receipt-only pass. Repository/list association, rights, exact release, behavior and compatibility remain unverified.
- `queue_exhausted` means this finite receipt-accounting pass reached the end of its input; it does not mean every mod was researched. The ledger never marks a mod as a research failure, including when fewer than ten distinct actual leads have been investigated.

## Before installing the static-audit shared orphan checker

The static JAR evidence pass and the revised shared scheduler checker are separate staged work and must not be launched or installed into an active process tree without the coordinated transition below. Merely replacing a module on disk does not change code already imported by a running waiter.

1. Inventory every NVIDIA, README, source-only, ledger and other waiter or worker using the shared scheduler/orphan checker, including their actual child processes. Request each active job's documented graceful stop and wait for its process tree to exit. Do not change job IDs, budgets, queues or checkpoint files.
2. Confirm source-only and JAR import `pending_transaction` journals are false, or reconcile them explicitly before proceeding. Check NVIDIA job checkpoints and use the existing PID-plus-creation-time liveness proof to rule out live or unknown workers. Establish that no earlier non-lease static auditor remains; a missing new lease alone cannot prove that.
3. Only after all old processes are gone, independently review and install the matching shared checker and static-pass revisions together. Confirm each later phase calls the updated `global_orphan_exists()` while holding the same global lock, including the direct-child static lease. A malformed, unknown or live lease must block.
4. Restart required waiters using their existing job IDs and supported `--resume` commands; preserve all attempt claims and do not reset budgets. Verify the new processes actually loaded the new code and observe their checkpoints before authorizing any static work.

This document does not stop a process or authorize a live static-audit run.
