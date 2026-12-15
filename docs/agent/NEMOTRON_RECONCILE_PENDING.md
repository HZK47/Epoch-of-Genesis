# Pending static-import reconciliation

`tools/agent/nemotron_reconcile_pending.py` is a conservative, explicit recovery command; it is **not** run automatically. It acquires the coordinator singleton lock and requires the enrichment scheduler's actual lock to be held. It accepts a valid pending journal only when the current research overlay's SHA-256 equals that journal's baseline, and refuses any journal that already records a different post-merge hash. It independently runs the existing bounded index and artifact-coverage `--check` commands, then rechecks scheduler liveness, journal bytes and overlay under the cooperative research-write lock before clearing `pending_transaction`.

Before the checkpoint is changed, the exact original journal bytes are saved under `.cache/agent/nemotron-research/import-coordinator/reconciliations/` using a content-addressed immutable filename. A separate immutable receipt records that backup, hashes, record IDs and checks. Existing static-import batch and provenance files, research data, generated index and coverage reports are never modified by this command. Any mismatch, unavailable lock, failed check or write failure stops; do not force-clear the journal. A backup or receipt can remain after an interrupted unsuccessful recovery and is safe to retain.

Equality with the baseline proves only that the overlay's current bytes match, not that bytes were never changed and later restored. Noncooperating external writers can race the checks; this command is not a filesystem compare-and-swap or proof of runtime compatibility. If the overlay differs, a later post-merge hash differs, or a check fails, leave the journal pending and perform a separate review of the backup, source evidence, and derived outputs.

For a deliberately authorized invocation only, from a fresh PowerShell:

```powershell
Set-Location C:\EoG
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 900 -- .\.tools\venv\Scripts\python.exe tools\agent\nemotron_reconcile_pending.py
```

The outer bounded runner provides a whole-process-tree deadline. The result and runner log identify success or a safe failure category without printing raw journal content. Reconciliation does not restart the coordinator. Inspect the receipt before separately deciding whether to resume it.

Offline tests use temporary fixtures and do not touch the live journal: `.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 120 -- .\.tools\venv\Scripts\python.exe -m unittest discover -s tests/agent -p test_nemotron_reconcile_pending.py -v`.
