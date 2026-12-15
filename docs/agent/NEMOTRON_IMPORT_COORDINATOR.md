# Verified static import coordinator: recovery notes

The coordinator imports bounded, re-audited static JAR declarations only. It does not establish runtime compatibility, complete research, or authorize distribution. It never calls NVIDIA. Its checkpoint and ledger are under `.cache/agent/nemotron-research/import-coordinator/`. An unfinished transaction requires reconciliation; do not clear its checkpoint or force a restart.

## Reconsidering rights deferrals

Ledger entries are keyed by the enrichment result's content hash. A change to the rights policy alone does **not** reconsider an unchanged result, and it does not mean a prior deferral has been resolved. A refreshed result also triggers reconsideration. To reconsider all entries labeled `deferred_rights_held` after an authorized policy change, run the following from a fresh PowerShell in `C:\EoG`. This procedure obtains the same exclusive coordinator lock, refuses an unfinished transaction, and retains an exact uniquely named ledger backup. It does not change rights policy, the research scheduler, any other outcome, or the enrichment results. If the coordinator is running, the command fails; wait until it has stopped, then retry. A subsequent coordinator run remains subject to all current rights, snapshot, baseline, and source checks. It can only be run while the scheduler is active; otherwise it exits without importing.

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
