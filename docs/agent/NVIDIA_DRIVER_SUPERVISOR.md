# Finite NVIDIA driver supervisor

This optional supervisor runs separately bounded invocations of the installed NVIDIA batch driver, one completed batch per child. It never calls a provider itself and does not change the existing shared NVIDIA limiter, model, agent or request caps. The child driver and its scheduler are bound to reviewed project-local revisions. The Git attributes must preserve exact driver bytes (`/tools/agent/nvidia_batch_driver.py -text`). The supervisor verifies the driver revision before launch and immediately before authorizing its gated child. The child reads at most 1 MiB once, verifies the same pinned SHA-256 and executes those exact bytes; a changed or oversized file fails closed.

A durable journal records launch intent and the child PID plus Windows creation time before the private start byte. The child belongs to a kill-on-close Job. Unexpected exit, timeout, malformed output, missing progress, or a supervisor crash leaves the pending claim and requires reconciliation; do not erase the claim or blindly repeat a send. The supervisor does not inspect or reset the driver's active job, blocked state, request budgets, stop marker or existing claims. A stopped, blocked or already-active driver is never automatically resumed.

`--max-cycles` bounds completed child invocations from 1 to 100, default 8. `--max-seconds` bounds the supervisor invocation from 1 to 86,400 seconds, default 86,400. Each child is bounded to the smaller of 10,800 seconds and the remaining invocation budget. A budget expiry during a child kills its Job and deliberately leaves an ambiguous pending claim for review. Status and journal stay project-local under `.cache/agent/nvidia-driver-supervisor`.

`--stop` persists a supervisor stop request but does not issue a global driver stop. A stop acknowledged before the private authorization gate prevents the child from executing; an already-authorized child continues until its existing bounded invocation ends, avoiding interruption of another driver's work. This can take up to the child timeout. Future children do not start. After a clean stop, `--resume` clears only the supervisor's own marker, and only when no supervisor claim is pending and the driver is neither stopped, blocked nor active. If the driver has its own stop or blocked state, follow its independently reviewed explicit recovery procedure first; the supervisor never clears it.

Use only after independent review and installation. From C:\EoG, use the project-local tagged Python. The outer bounded launcher should allow enough time for the chosen finite budget plus process cleanup:

    $p='.\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe'
    & $p -I -B .\tools\agent\run_bounded.py --seconds 7200 -- $p -I -B .\tools\agent\nvidia_driver_supervisor.py --work --max-cycles 1 --max-seconds 7000
    & $p -I -B .\tools\agent\run_bounded.py --seconds 30 -- $p -I -B .\tools\agent\nvidia_driver_supervisor.py --status
    & $p -I -B .\tools\agent\run_bounded.py --seconds 30 -- $p -I -B .\tools\agent\nvidia_driver_supervisor.py --stop

A successful pass processes only that bounded source-backed queue segment. It does not complete the research index, verify model claims, inspect all JARs, or establish compatibility. Source cursor wrapping, provider holds, further reviews and live runtime testing remain separate concerns. The supervisor can observe a stale external stop or noncooperating writer and fail closed; it does not provide atomic coordination with programs that ignore the shared locks.
