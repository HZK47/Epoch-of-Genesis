# Modrinth candidate-only queue

This separate one-worker queue watches the existing Modrinth capture queue and invokes `modrinth_source_candidates.py` on captured items. The builder rechecks rights, source identity, retained provider bytes, exact IDs, labels, receipts and current inputs; it emits unmerged source-declaration candidates and sidecar provenance, not canonical research facts or a release selection. The watcher makes no NVIDIA calls or JAR reads. If an older capture lacks the required version-to-project attestation, it can invoke the guarded provider capture once to refresh that evidence; the network refresh is journaled and shares the provider limiter.

The watcher binds itself to the prepared capture queue's raw SHA-256 and modification timestamp, rejects a changed binding, and checks each capture result's complete item identity. It ignores progress and results older than the bound queue. The capture producer's existing progress file does not itself contain a signed queue digest; timestamp ordering plus matching item identity is a local stale-file safeguard, not cryptographic attestation of that progress file. The independent candidate builder validates capture receipts and current rights/identity. A prepared but never started capture queue leaves an unlocked lock file; the watcher requires a current progress checkpoint as well. After the capture process exits, it holds that process's actual lock while doing three final passes, so another capture worker cannot race the final scan. A later restart of the capture queue needs a separately reviewed follow-up candidate scan.

Results and progress are atomic project-local checkpoints. Legacy attempts remain in place; a separate guarded journal durably claims up to two initial local builds, one source refresh and one post-refresh build. Interrupted or failed work that exhausts its phase budget remains visibly deferred. Rights and identity checks run again on every attempt. Each builder subprocess has a 180-second deadline, streamed 64 KiB combined-output cap and bounded process-tree cleanup. The overall finite queue has no wall-clock deadline. Stop is checked between items; an active build may finish or time out. If no current capture run starts, the watcher waits until one starts or a stop is requested. Existing output candidates remain unmerged.

After review, start the capture queue before starting this watcher. Example commands from `C:\EoG`:

```powershell
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 60 -- .\.tools\venv\Scripts\python.exe -m unittest discover -s tests/agent -p test_modrinth_candidate_queue.py -v
$candidateLogDir = 'C:\EoG\.cache\agent\modrinth-candidate-queue'
New-Item -ItemType Directory -Force -Path $candidateLogDir | Out-Null
$candidateRunId = [guid]::NewGuid().ToString('N')
Start-Process -FilePath 'C:\EoG\.tools\venv\Scripts\python.exe' -ArgumentList @('C:\EoG\tools\agent\modrinth_candidate_queue.py','--work') -WorkingDirectory 'C:\EoG' -WindowStyle Hidden -RedirectStandardOutput (Join-Path $candidateLogDir "$candidateRunId.stdout.log") -RedirectStandardError (Join-Path $candidateLogDir "$candidateRunId.stderr.log") -PassThru
.\.tools\venv\Scripts\python.exe tools/agent/run_bounded.py --seconds 30 -- .\.tools\venv\Scripts\python.exe tools/agent/modrinth_candidate_queue.py --status
```

Use bounded `--stop` from another shell to request a stop; `--resume` explicitly clears that request while retaining attempt history and the capture-queue binding. A final watcher scan can follow a stopped or circuit-broken producer; downstream work must separately verify that the capture producer reached `queue_exhausted`. Neither checkpoint means all mods were researched or any candidate was merged.
