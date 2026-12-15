# Static import supervisor

The optional supervisor runs successive, individually bounded static-import queue processes. Each queue pass admits at most 16 adapter attempts and watches for at most 3,600 seconds; each adapter has its own 1,200-second bound, and the supervisor bounds the entire queue child to 5,100 seconds. A maximum of 1,000,000 cycles is accepted. The supervisor itself makes no model or network calls and never clears the queue stop request.

An exclusive supervisor lock allows only one supervisor. Each child launch has a journaled intent, unique checkpoint token, and PID plus creation time persisted before a private gate authorizes work. A kill-on-close Windows Job owns the child. The supervisor starts another pass only after a matching token-bound terminal checkpoint and either a successful child exit or the specific bounded snapshot-contention exit. For contention it also verifies that no queue claim is pending and the prior adapter child is dead, then cools down before the next bounded pass. An unknown child, timeout, stale checkpoint, failure or an interrupted launch leaves the durable pending claim and stops for reconciliation. Do not delete that claim, process lease or stop marker to force progress.

After separate review and installation, start from the project root. The command returns the supervisor's process ID; each child and the total number of cycles remain bounded. An explicit queue stop causes the current child to finish at a safe boundary and prevents later passes:

    $p='.\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
    $proc=Start-Process -FilePath (Resolve-Path $p) -ArgumentList '-I','-B','.\tools\agent\static_import_supervisor.py','--work' -WorkingDirectory (Get-Location).Path -WindowStyle Hidden -PassThru
    $proc.Id
    & $p -I -B .\tools\agent\run_bounded.py --seconds 30 -- $p -I -B .\tools\agent\static_import_queue.py --stop

A machine shutdown or supervisor crash may interrupt a child and require reconciliation; no promise of automatic recovery or full research completion is made. A verified merge updates the research overlay and provenance, not the derived mod index. Stop and investigate before any rerun if `supervisor-state.json` contains a pending claim.

The snapshot auditor returns a distinct temporary status only for an exact resource timeout. The importer propagates that status before publication so its existing bounded retry rules apply; ordinary audit errors and timeout subclasses remain evidence deferrals or ambiguous outcomes. Previously saved deferred records and exhausted attempts are preserved and are not automatically reset by this change.