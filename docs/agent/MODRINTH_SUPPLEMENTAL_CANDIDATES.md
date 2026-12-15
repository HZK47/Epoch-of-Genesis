# Supplemental source-candidate watcher

This separate one-worker watcher follows the actual supplemental source-capture worker lock and progress. It treats each matching captured receipt's resolved project/version IDs as untrusted leads and calls `modrinth_source_candidates.py` in a bounded child process. The builder independently rechecks current identity, rights, captured source bytes, receipts, and exact target labels. Results are project-local, unmerged source-declaration candidates; the watcher does not call a model, download JARs, select mods, change research statuses, or merge anything. Producer deferrals remain in the producer receipts and are counted separately.

The watcher binds to the prepared supplemental queue's bytes and timestamp, checks whole-item equality, and ignores older progress or result files. The existing producer progress does not include a signed queue fingerprint: timestamp ordering and item equality are local stale-file safeguards, not authenticated progress provenance. A prepared queue alone is not evidence of a started producer. After a producer exits, the watcher holds its actual worker lock for two final scans, with at most one retry for `input_changed_during_build`. Each builder invocation uses the existing candidate wrapper's 180-second deadline, bounded process-tree cleanup and 64 KiB streamed-output limit. Other deferrals remain recorded. The finite work queue has no overall wall-clock deadline; stop is checked between bounded child calls. If the producer never starts, the watcher waits until stopped.

**The primary Modrinth source merger does not consume supplemental candidates.** This watcher does not merge them either. A separately reviewed merger or adapter must establish provenance, rights and current index baseline before any canonical changes; completion here means only the supplemental producer was scanned.

After review, from `C:\EoG`, run offline tests and inspect status with finite commands:

```powershell
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 60 -- .\.tools\venv\Scripts\python.exe -m unittest discover -s tests/agent -p test_modrinth_supplemental_candidates.py -v
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 30 -- .\.tools\venv\Scripts\python.exe tools/agent/modrinth_supplemental_candidates.py --status
```

Only after review, start the finite watcher with hidden `Start-Process` and separate project-local stdout/stderr logs as shown in `MODRINTH_CANDIDATE_QUEUE.md`, substituting `modrinth_supplemental_candidates.py`. Use bounded `--stop` to request a stop; `--resume` explicitly clears that request while retaining attempt history and the queue binding. If the producer is later resumed after the watcher has finished, run a separately reviewed follow-up watch; final completion applies to the observed producer run only.
