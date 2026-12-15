# Modrinth candidate-only queue

This separate one-worker queue watches the existing Modrinth capture queue and invokes `modrinth_source_candidates.py` on captured items. The builder rechecks rights, source identity, retained provider bytes, exact IDs, labels, receipts and current inputs; it emits unmerged source-declaration candidates and sidecar provenance, not canonical research facts or a release selection. No NVIDIA calls, network requests or JAR access are made by this queue.

The watcher binds itself to the prepared capture queue's raw SHA-256 and modification timestamp, rejects a changed binding, and checks each capture result's complete item identity. It ignores progress and results older than the bound queue. The capture producer's existing progress file does not itself contain a signed queue digest; timestamp ordering plus matching item identity is a local stale-file safeguard, not cryptographic attestation of that progress file. The independent candidate builder validates capture receipts and current rights/identity. A prepared but never started capture queue leaves an unlocked lock file; the watcher requires a current progress checkpoint as well. After the capture process exits, it holds that process's actual lock while doing two final passes, so another capture worker cannot race the final scan. A later restart of the capture queue needs a separately reviewed follow-up candidate scan.

Results and progress are atomic project-local checkpoints. Only `input_changed_during_build` receives one bounded retry; other reasons, including rights and identity deferrals, remain visible for review. Each builder subprocess has a 180-second deadline, streamed 64 KiB combined-output cap and bounded process-tree cleanup. The overall finite queue has no wall-clock deadline. Stop is checked between items; an active build may finish or time out. If no current capture run starts, the watcher waits until one starts or a stop is requested. Existing output candidates remain unmerged.

After review, start the capture queue before starting this watcher. Example commands from `C:\EoG`:

```powershell
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 60 -- .\.tools\venv\Scripts\python.exe -m unittest discover -s tests/agent -p test_modrinth_candidate_queue.py -v
$candidateLogDir = 'C:\EoG\.cache\agent\modrinth-candidate-queue'
New-Item -ItemType Directory -Force -Path $candidateLogDir | Out-Null
$candidateRunId = [guid]::NewGuid().ToString('N')
Start-Process -FilePath 'C:\EoG\.tools\venv\Scripts\python.exe' -ArgumentList @('C:\EoG\tools\agent\modrinth_candidate_queue.py','--work') -WorkingDirectory 'C:\EoG' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $candidateLogDir "$candidateRunId.stdout.log") -RedirectStandardError (Join-Path $candidateLogDir "$candidateRunId.stderr.log") -PassThru
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 30 -- .\.tools\venv\Scripts\python.exe tools/agent/modrinth_candidate_queue.py --status
```

Use bounded `--stop` from another shell to request a stop; `--resume` explicitly clears that request while retaining attempt history and the capture-queue binding. Final completion here means only that this run has scanned the completed capture queue, not that all mods were researched or any candidate was merged.
