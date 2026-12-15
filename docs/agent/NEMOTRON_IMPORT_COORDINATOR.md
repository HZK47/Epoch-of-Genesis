# Verified static import coordinator: recovery notes

The coordinator imports bounded, re-audited static JAR declarations only. It does not establish runtime compatibility, complete research, or authorize distribution. It never calls NVIDIA. Its checkpoint and ledger are under `.cache/agent/nemotron-research/import-coordinator/`. An unfinished transaction requires reconciliation; do not clear its checkpoint or force a restart.

## Quarantine and investigation

An evidence rejection is recorded as `quarantined_evidence` against the SHA-256 of the exact enrichment-result bytes that were scanned and parsed. The ledger records the record ID, digest, allowlisted categories and observation time. The suspect evidence is not merged. This is **not** a failed or researched mod: its canonical research status remains unchanged and the underlying question remains open. A changed result digest is eligible for a fresh review; an unchanged result is not retried merely because a rights policy changes.

`progress.json` reports `quarantine_total` (current quarantined ledger entries), `consecutive_quarantines` and `last_quarantine`; `processed.json` retains each exact digest and categories. A batch can merge independently verified records while quarantining another record. Its pending journal records the batch IDs, result digests and deferred outcomes before merging; ledger outcomes are committed only after the merge and derived checks succeed. Any unfinished transaction still requires reconciliation before restart.

The importer retries a transient Windows evidence-sharing denial only for `PermissionError` with Windows error 5 or 32, up to three total attempts, checking the exact result digest before each retry. It does not retry or override rights holds, invalid formats, hash mismatches or other integrity failures. Persistent evidence I/O errors remain visible quarantine categories.

Three consecutive quarantines open a persistent circuit breaker in `processed.json` under `__quarantine_control__`. A successfully verified merge resets the consecutive count; benign deferrals alone do not. The circuit blocks a new run until investigated and reconciled. A result that contains an audit error, such as a strict JSON parser rejecting a commented Mixin file, remains unresolved: that parser error alone does not establish a malformed runtime file, a crash, or incompatibility.

To investigate, first stop or wait for the coordinator and verify that no transaction is pending. Inspect the progress and ledger, then compare the affected result file's SHA-256 with its ledger entry:

```powershell
Set-Location C:\EoG
Get-Content .cache\agent\nemotron-research\import-coordinator\progress.json -Raw
Get-Content .cache\agent\nemotron-research\import-coordinator\processed.json -Raw
Get-FileHash .cache\agent\nemotron-research\enriched-results\manifest-000099.json -Algorithm SHA256
```

Replace the example filename with the actual record. Inspect the named audit report and receipt under the current rights policy; preserve their hashes and original evidence. Correct the underlying tool or obtain a fresh, properly verified result, then review it independently. The next scan reconsiders changed result bytes; it does not silently reinterpret the old quarantine. For an open circuit, preserve a uniquely named backup of the ledger, acquire the coordinator lock, verify `pending_transaction` is false, document the investigation and resolution, and only then reset `__quarantine_control__.consecutive` to `0` while retaining all per-record quarantine entries. Recheck the current policy, result digests and checkpoint before a deliberate restart. Never clear a pending journal or delete quarantine entries to force progress; changes from non-cooperating writers are not excluded by the lock.

## Reconsidering rights deferrals

Ledger entries are keyed by the enrichment result's content hash. A change to the rights policy alone does **not** reconsider an unchanged result, and it does not mean a prior deferral has been resolved. A refreshed result also triggers reconsideration. The following command affects only legacy `deferred_rights_held` entries, not `quarantined_evidence`. To reconsider those legacy entries after an authorized policy change, run the following from a fresh PowerShell in `C:\EoG`. This procedure obtains the same exclusive coordinator lock, refuses an unfinished transaction, and retains an exact uniquely named ledger backup. It does not change rights policy, the research scheduler, any other outcome, or the enrichment results. If the coordinator is running, the command fails; wait until it has stopped, then retry. A subsequent coordinator run remains subject to all current rights, snapshot, baseline, and source checks. It can only be run while the scheduler is active; otherwise it exits without importing.

```powershell
Set-Location C:\EoG
New-Item -ItemType Directory -Force -Path .tmp | Out-Null
@'
import json, sys, uuid
from pathlib import Path
sys.path.insert(0, str(Path.cwd() / 'tools/agent'))
import nemotron_import_coordinator as c

for path in (c.COORD, c.PROGRESS, c.LEDGER):
    c.require_project_path(path)
with c.coordinator_lock():
    progress = json.loads(c.PROGRESS.read_text(encoding='utf-8')) if c.PROGRESS.exists() else {}
    if progress.get('pending_transaction'):
        raise SystemExit('Unfinished transaction: reconcile before reconsidering entries.')
    if not c.LEDGER.is_file():
        raise SystemExit('Ledger not found; nothing was changed.')
    raw = c.LEDGER.read_bytes()
    if len(raw) > 2 * 1024 * 1024:
        raise SystemExit('Ledger exceeds the coordinator limit; nothing was changed.')
    ledger = json.loads(raw)
    if not isinstance(ledger, dict):
        raise SystemExit('Invalid ledger; nothing was changed.')
    ids = [rid for rid, entry in ledger.items()
           if isinstance(entry, dict) and entry.get('outcome') == 'deferred_rights_held']
    if not ids:
        print('No rights deferrals to reconsider; ledger unchanged.')
    else:
        backup = c.COORD / ('processed-before-rights-reconsideration-' + uuid.uuid4().hex + '.json')
        with backup.open('xb') as out:
            out.write(raw)
            out.flush()
            import os
            os.fsync(out.fileno())
        for rid in ids:
            del ledger[rid]
        c.atomic(c.LEDGER, ledger)
        print('Queued for reconsideration:', len(ids), '; backup:', backup)
'@ | Set-Content -Encoding utf8 .tmp\reconsider_rights_deferrals.py
.\.tools\venv\Scripts\python.exe tools\agent\run_bounded.py --seconds 60 -- .\.tools\venv\Scripts\python.exe .tmp\reconsider_rights_deferrals.py
```

This only resets the coordinator's local processing cursor; it does not change any mod's research status. Inspect the bounded runner's log and verify its exit code before restarting. If there is a pending transaction or the lock is held, leave the files intact and investigate instead of overriding either condition.
