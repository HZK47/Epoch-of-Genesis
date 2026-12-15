# Source-only Modrinth merge

`tools/agent/modrinth_source_only_merge.py` waits for the exact current source queue to be exhausted and its bound candidate watcher to complete. Under the shared phase locks it independently revalidates each eligible candidate and merges only literal, source-attributed provider observations. It does not claim JAR analysis, model research, release selection, compatibility, or the full index is complete. The legacy supplemental merger is not yet adapted to this separate source-only checkpoint.

The coordinator keeps its own queue binding, progress, processed ledger and pending transaction in `.cache/agent/modrinth-source-only-merge/`. It requires no pending JAR transaction and checks for NVIDIA orphans, but does not manufacture or require a legacy JAR-completion receipt. Immutable sidecars identify the source-phase hash and limited provenance. An interrupted pending transaction requires inspection and reconciliation before resume; do not delete its journal.

```powershell
$python = 'C:\EoG\.tools\venv-python-3.13.17-local\Scripts\python.exe'
& $python tools/agent/run_bounded.py --seconds 30 -- $python tools/agent/modrinth_source_only_merge.py --status
& $python tools/agent/run_bounded.py --seconds 30 -- $python tools/agent/modrinth_source_only_merge.py --stop
# Start/resume a reviewed waiting phase in the background, preserving its ledger.
$dir = 'C:\EoG\.cache\agent\modrinth-source-only-merge'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Start-Process -FilePath $python -ArgumentList @('C:\EoG\tools\agent\modrinth_source_only_merge.py','--resume') -WorkingDirectory 'C:\EoG' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $dir 'resume.stdout.log') -RedirectStandardError (Join-Path $dir 'resume.stderr.log') -PassThru
```

The production tests exercise isolated source/phase fixtures, real Windows rights-lock fixtures and a separate parent-to-worker crash protocol with simulated provider/rights/index adapters. They do not demonstrate runtime compatibility or a completed real pack. Respect current rights holds and retain all owner lists and exclusions.
