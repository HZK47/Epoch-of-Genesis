# Non-Modrinth GitHub discovery canary

This is a separate one-record, candidate-only discovery run. Preparation selects the first currently allowed non-Modrinth or blank-source record and persists its exact row identity and an enforced `record_limit` of one. Search is name-based, so a returned repository is an unconfirmed lead, not proof of the original mod's identity. The canary does not download JARs, call a model, merge the index, choose mods, mark failure or establish compatibility.

The worker checks current identity, rights and applicable phase locks around protected reads and before/after requests. It releases those locks for the HTTP transfer, uses the shared GitHub limiter, rejects redirects and bounds response size, request timeout and retries. The raw mixed search response is discarded; filtered candidate metadata and allowed repository/release response receipts are retained under `.cache/agent/nonmod-github-discovery-canary/`. A policy change during an already-started transfer cannot undo the bytes sent or received.

An attempt is durably claimed immediately before the first HTTP request, after the pre-request checks and rate wait. Lock contention before that claim does not consume an attempt. A crash after the claim is treated conservatively as an interrupted attempt even if no request actually left: it blocks further work until explicit reconciliation. A failure to persist the provider circuit also leaves that durable claim in place and blocks on restart. The record has at most two durable attempts. HTTP 403 or 429 from search, project metadata or releases immediately opens the durable provider circuit before more requests; no automatic bypass or reset occurs. Other transient provider failures are bounded. A real-lock smoke test covers one contention scenario, but Windows locks are not FIFO and do not guarantee fairness. Monitor the one-record run and inspect status and evidence before any recovery; no automatic reconciliation is provided.

From PowerShell in the project folder, run the desired action under a finite process-tree bound. The first queue was already prepared and started; check status before running prepare or work again:

```powershell
$p = '.\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
& $p -I -B .\tools\agent\run_bounded.py --seconds 120 -- $p -I -B .\tools\agent\nonmod_github_canary.py --prepare
& $p -I -B .\tools\agent\run_bounded.py --seconds 2400 -- $p -I -B .\tools\agent\nonmod_github_canary.py --work
& $p -I -B .\tools\agent\run_bounded.py --seconds 30 -- $p -I -B .\tools\agent\nonmod_github_canary.py --status
& $p -I -B .\tools\agent\run_bounded.py --seconds 30 -- $p -I -B .\tools\agent\nonmod_github_canary.py --stop
```

`--resume` clears an explicit stop under the worker lock and retains the queue, claims and circuit. The outer timeout can interrupt a run; it does not reset an existing claim. The current first canary checkpoint is recorded in NOTEBOOK.md.
