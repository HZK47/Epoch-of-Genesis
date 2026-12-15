---
name: eog-test-debug
description: Review relevant diffs, run bounded tests, triage failures, and validate fixes without launching a Minecraft client.
---

# eog-test-debug

Use host tool timeouts and `python tools/agent/run_bounded.py --seconds 120 -- <executable> <args>` for foreground commands. Do not pass secrets on command lines. On Windows use the actual executable, or explicitly invoke cmd.exe for batch files. The owner currently prohibits all Minecraft runtime, including clients and dedicated servers; mark runtime checks blocked until later explicit authorization. Do not start arbitrary detached daemons. The owner-authorized finite-queue research scheduler may run in the background without an overall clock deadline when individual operations and retries are bounded, progress is resumable and observable, and a stop mechanism exists. Disable the Gradle daemon (`--no-daemon`) and isolate caches. Verify process-tree cleanup; the helper is best-effort for Windows descendants and cannot contain escaped or detached processes.

Read bounded `log_digest.py` output first, then relevant raw lines; redaction is heuristic and must be reviewed before committing. Reproduce the failure, test the root-cause hypothesis and verify the repair. After two unsuccessful evidence-based repairs, reassess the hypothesis and seek help when needed rather than repeating an unchanged approach. Add a regression test when it materially protects a defect or integration boundary; avoid redundant tests for trivial changes.

For a requested or risk-warranted review, start with the changed diff and affected callers; report actionable behavior regressions with file references and evidence. Expand the scope only when findings justify it.

Run focused checks during work and broader required gates at integration. Reuse a result only for matching code, dependencies and environment; invalidate it after relevant changes. Report exact commands, results and pending manual tests. Never claim a cached or skipped test passed, and never skip mandatory release gates.
