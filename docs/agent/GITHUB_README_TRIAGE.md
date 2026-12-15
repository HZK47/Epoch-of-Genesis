# Offline GitHub README triage

This finite, resumable workflow examines only retained README captures whose current record and repository pass the rights and identity gates. It makes no network or model calls, does not inspect JARs, and does not modify the canonical research index. A repository may be related to a record without being that record's project; every output keeps the original identity scope and remains an unverified candidate.

From `C:\EoG`, use a fresh PowerShell shell:

```powershell
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 7200 -- .\.tools\venv\Scripts\python.exe tools\agent\github_readme_triage.py --work
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 60 -- .\.tools\venv\Scripts\python.exe tools\agent\github_readme_triage.py --status
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 60 -- .\.tools\venv\Scripts\python.exe tools\agent\github_readme_triage.py --stop
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 7200 -- .\.tools\venv\Scripts\python.exe tools\agent\github_readme_triage.py --resume
```

`--stop` requests a graceful stop after the current bounded operation. `--resume` clears only that stop marker while holding the triage singleton lock; it does not delete prior results. The outer 7,200-second process bound is not a research deadline: if reached, use `--resume`. Existing candidates are rebuilt against their retained evidence before reuse.

Progress and candidate-only outputs are under `.cache/agent/github-readme-triage/`. `queue_exhausted` means this finite pass ended; it does not mean research is complete. Held, identity-unverified, changed, unavailable or malformed evidence remains deferred and is not a failed mod.

Each output identifies the captured response and receipt hashes, Git blob ID, repository, identity scope and bounded literal keyword or project-root link occurrences with line hashes. These are search leads, not verified semantic claims or evidence of absence. A later consumer must independently revalidate and rebuild the retained source before promotion or model transmission. Known related repositories linked by any transitively held record are blocked for reading without being promoted to identity aliases; unknown links remain unknown.


`--work` and `--resume` run through the README phase coordinator. It waits for the exact source queue's exhausted checkpoint and its later queue-bound candidate final checkpoint, then acquires the source supervisor, candidate, source, JAR coordinator, research scheduler and NVIDIA global scheduler locks without blocking other workers while waiting. An intentionally stopped or not-yet-started JAR pipeline is allowed if it has no pending transaction; a pending transaction requires reconciliation. `--status` shows both the phase checkpoint and triage progress when available. This ordering prevents README triage from starving source capture or overlapping the deferred NVIDIA phase.

The phase checks the NVIDIA scheduler's persisted job checkpoints while holding its global lock. It waits if an earlier child is live or its liveness is unknown. If job directories exist but the scheduler's orphan-checking code is unavailable or its checkpoint is malformed, it defers explicitly instead of assuming the child exited. Malformed existing source or candidate checkpoints also defer; missing or nonterminal checkpoints remain in a visible waiting state.
