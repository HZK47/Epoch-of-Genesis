# Source-backed NVIDIA batch driver

`tools/agent/nvidia_batch_driver.py` coordinates finite batches over currently captured,
rights-allowed source receipts. It pins the reviewed scheduler and uses its shared 16-agent,
80-per-minute overall and 40-per-key local limits. Each batch plans at most 16 records, scans
at most 128 source identities and runs at most eight workers. Model drafts remain unverified;
they do not mark mods complete or establish compatibility. Other research paths remain separate.

The driver persists the exact batch run ID before admission, validates the immutable mode and
terminal checkpoint before advancing its cursor, and waits at least 120 seconds between
batches. A full scan wraps to the beginning so later-arriving earlier records are considered.
The cooldown gives other phases an opportunity to use shared locks; it does not guarantee
fair scheduling. A single `--work --max-batches N` invocation processes at most N completed
batches or scan segments, with at most 100 allowed; invoking it again continues the journal.
There is no automatic process-restart supervisor.

From a fresh PowerShell shell:

```powershell
Set-Location C:\EoG
$p='.\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
& $p -I -B .\tools\agent\run_bounded.py --seconds 60 -- $p -I -B .\tools\agent\nvidia_batch_driver.py --status
```

For a background run, create unique project-local output paths and retain the process identity:

```powershell
$runTag=[guid]::NewGuid().ToString('N')
$out="C:\EoG\.cache\agent\nvidia-batch-driver\$runTag.stdout.log"
$err="C:\EoG\.cache\agent\nvidia-batch-driver\$runTag.stderr.log"
New-Item -ItemType Directory -Force -Path 'C:\EoG\.cache\agent\nvidia-batch-driver' | Out-Null
$proc=Start-Process -FilePath $p -ArgumentList @('-I','-B','C:\EoG\tools\agent\nvidia_batch_driver.py','--work','--max-batches','16') -WorkingDirectory 'C:\EoG' -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err -PassThru
$proc | Select-Object Id,StartTime
```

Use the same bounded status command with `--stop` or `--resume` in place of `--status`.
An explicit `--stop` writes a driver stop and requests that the active batch stop. It can leave
an in-flight claim requiring reconciliation. `--resume` clears only the driver's own exact child
stop after exclusive idle proof; external stops, started claims, unknown leases and ambiguous
state block. Do not delete, reset or guess at a claim, lease, budget, stop or journal. If a
network request may have been sent before interruption, HTTP exactly-once delivery cannot be
proven; inspect the existing receipts, result cache and process identities before any recovery.

`budget_reached` means the invocation's batch limit was reached, not that research is complete.
`blocked` includes a sanitized journal reason and may require explicit reconciliation. See
`docs/agent/NVIDIA_SOURCE_BOUND.md` for source and rights scope and `docs/agent/RESEARCH_SLICES.md`
for the separately managed source/static coordinator.