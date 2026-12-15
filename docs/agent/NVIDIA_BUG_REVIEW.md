# NVIDIA code-review team

After the reviewed bridge and tool are installed and the Claude MCP session is reconnected, use the `nvidia_bug_review_team` tool. It sends the selected source files and bug-list context to NVIDIA. Select only project source files appropriate to share: the tool blocks common private paths and credential patterns, but these checks cannot prove that source contains no secrets. The selected paths must be project-relative forward-slash paths, with at most 20 files.

For example, tell Claude to invoke `start` with `files` such as `tools/agent/example.py` and `tests/agent/test_example.py`. Use `status` to see progress and partial role completion, `stop` to request a graceful stop, and `resume` to continue the saved configuration. Use `advisories` to see unverified hypotheses. Ask Claude to call `mark_patched` with a `bug_id` after a fix; the reviewer can remove a supported patched finding only after a fresh verification. Stop requests persist until an explicit resume.

To change the selected files, request `stop`, wait until `status` reports the worker has exited, and call `set_files` with the complete new explicit list. The action validates the new scope, takes the worker/control locks and preserves the prior configuration and reports. Status reports the scope as pending, with `completed=false`, until a review of the new scope completes; earlier reports remain historical. Call `resume` to begin the new scope. It will not change a running watcher or clear the stop request. An interrupted configuration mismatch fails closed and needs reconciliation before resume.

The active shared list is `docs/agent/bug-reports.json`. The tool creates an empty list only if absent, preserves existing entries, and uses a cooperative lock, hash check, atomic replacement and transaction history. Claude must mark patches through the tool. A direct editor that ignores the lock can race the final replacement.

The two independent crawlers request `none` reasoning with an output cap of 2,048 tokens. The risk assessor and reviewer request medium reasoning with an output cap of 8,192 tokens. Four roles use four of the 16 shared agent leases; request starts use the shared bridge's global and per-key limits. A non-stop, empty or incomplete response is deferred. Each role has a bounded deadline, and each exact input has a bounded request budget.

The watcher checks the selected files every 30 seconds and waits for 10 seconds of stability before a new round. The most recent completed snapshot, prompt, model, bridge contracts and role settings are cached; reverting to an older snapshot may require another round. Reports, history, advisory snapshots and checkpoints are under `.cache/agent/nvidia-bug-review/`. A status report can refer to a historical snapshot after a later edit.

Successful individual role results are cached for the exact source, board, prompt, model, role settings and bridge contracts. If a peer fails, a retry reuses valid completed roles and preserves the existing per-role request budgets. `status` shows sanitized per-role failure categories; a corrupt cache or stale source is deferred. These cached role outputs are unverified model data, not confirmed bugs.

Only reproducible Python and JSON parser errors are automatically added as confirmed bugs. The reviewer examines existing cards and may remove a supported patched finding after independently checking the updated source; it does not receive a separate crawler-hypothesis agreement round. Java and other logical hypotheses appear only in `advisories` as unverified, source-hash-bound items. This version has no external-proof confirmation API. Claude must investigate those hypotheses independently. The impact map covers only selected files and static clues; dynamic and unlisted relationships remain unknown.

Known held canonical paths and hashes are checked before use. The current snapshot, hold policy and bug-list context are rechecked for each attempted request. Unknown same-byte aliases are identifiable only after reading, and a policy change during an already-started transfer cannot undo those bytes.

## Offline checks

From PowerShell in the project folder, after installing the tool and reasoning-capable v2 bridge, run:

```powershell
& .\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe -I -B .\tools\agent\run_bounded.py --seconds 90 -- .\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe -I -B .\tests\agent\test_nvidia_bug_review.py
& .\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe -I -B .\tools\agent\run_bounded.py --seconds 40 -- .\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe -I -B .\tests\agent\test_bug_review_v2_interface.py
```

The bridge-interface fixture disables sockets and substitutes a synthetic provider response; it does not make an NVIDIA request. The project-local Python installation and activation instructions are in `docs/agent/PYTHON_LOCAL.md`.
