# Modrinth source-candidate merge coordinator

`tools/agent/modrinth_source_merge_coordinator.py` is a separate, finite source-merge worker. It is not started by installation or by the source-candidate watcher. It makes no provider or model requests. It waits without an overall deadline for the real candidate-watcher, source-capture, JAR-import coordinator and NVIDIA scheduler locks. It requires capture status `queue_exhausted`, a subsequent watcher final scan, a JAR coordinator checkpoint in `finished` state with no pending transaction, an inactive scheduler, and a bounded JAR scan showing no unprocessed results. It then holds all four locks for the entire finite merge session, preventing a producer from restarting mid-merge. While waiting it releases unavailable producer locks and honors its own stop request. Stopped, circuit-broken, paused or crashed producers do not count as complete.

The worker binds the watcher queue and exact per-record result bytes, then processes at most ten candidates per batch. It reruns the candidate builder against retained response bytes, immutable receipts, current rights, record identity, project and version IDs, and Minecraft 1.21.1 / NeoForge declarations. The freshly built payload must exactly equal the saved candidate. Known per-record stale, rights, identity, integrity or status problems are quarantined with allowlisted reason codes, candidate hash and exact watcher-result SHA-256; they are not merged or marked researched or failed. A pending record changes to `in_progress` only if its actual candidate observations merge; otherwise each research status is preserved. A malformed or deferred watcher result is also retained as a digest-bound quarantine. Unexpected verification errors retry up to three times and stop; no infinite per-operation retry is used.

Before any batch or overlay write, the worker records a pending journal containing the exact IDs, candidate hashes and expected overlay baseline. A bounded child acquires the cooperative research lock, independently revalidates every candidate twice, writes an immutable batch and provenance record, merges against the expected baseline, and records the post-merge hash while still locked. The parent checks that hash and runs bounded rebuild/index/coverage checks before completing the ledger and clearing pending. Any ambiguous merge, hash drift, or derived-check error leaves the transaction pending for separate manual reconciliation. The JAR-import reconciliation tool is not interchangeable with this source-merge journal.

Quarantines are in `.cache/agent/modrinth-source-merge/processed.json`; the status checkpoint is `progress.json` in the same folder. A changed queue or changed result requires review, rather than silently treating an old quarantine as resolved. Watcher final-scan freshness is conservatively checked using file modification times because its existing checkpoint does not bind a capture-progress hash; equal or stale timestamps remain waiting and may require a new watcher run. These timestamps are not cryptographic identity. The process does not assert runtime compatibility, select releases, or import model conclusions or source instructions. Captured hashes establish local byte consistency, not source authenticity or rights to redistribute. Noncooperating policy/source writers can still race individual checks. It performs one index and coverage refresh per batch, so a full queue can still take substantial time.

The finite queue has no overall wall-clock deadline by design; each verification, merge and check has its own deadline. If a separately authorized launch is desired, a hidden background process can be started from `C:\EoG` with `Start-Process`, using the project Python and `--work`; retain stdout/stderr inside the project. Do not launch it until the tests and independent review pass. For a finite status or stop command:

```powershell
Set-Location C:\EoG
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 30 -- .\.tools\venv\Scripts\python.exe tools\agent\modrinth_source_merge_coordinator.py --status
```

To request a stop separately:

```powershell
Set-Location C:\EoG
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 30 -- .\.tools\venv\Scripts\python.exe tools\agent\modrinth_source_merge_coordinator.py --stop
```

`--resume` explicitly clears the stop request only after confirming no pending transaction; it must be launched separately. Inspect any pending journal and immutable provenance before deciding how to recover. Tests use temporary fixtures only: `.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 120 -- .\.tools\venv\Scripts\python.exe -m unittest discover -s tests/agent -p test_modrinth_source_merge_coordinator.py -v`.
