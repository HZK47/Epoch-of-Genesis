---
name: eog-test-debug
description: Run bounded tests, inspect failures, triage logs, and validate fixes without launching a Minecraft client.
---

# eog-test-debug

Use host tool timeouts and `python tools/agent/run_bounded.py --seconds 120 -- <executable> <args>` for foreground commands. Do not pass secrets on command lines. On Windows use the actual executable, or explicitly invoke cmd.exe for batch files. Never start GUI Minecraft, integrated servers, virtual-display clients or detached daemons. Headless dedicated servers and server-side GameTests are allowed only for actual development, with disposable worlds and bounded heap and cleanup. Bootstrap is static only. Disable the Gradle daemon (`--no-daemon`) and isolate caches. Verify process-tree cleanup; the helper is best-effort for Windows descendants and cannot contain escaped or detached processes.

Read bounded `log_digest.py` output first, then relevant raw lines; redaction is heuristic and must be reviewed before committing. Reproduce the failure, test the root-cause hypothesis and verify the repair. After two unsuccessful evidence-based repairs, reassess the hypothesis and seek help when needed rather than repeating an unchanged approach. Add a regression test when it materially protects a defect or integration boundary; avoid redundant tests for trivial changes.

Run focused checks during work and broader required gates at integration. Reuse a result only for matching code, dependencies and environment; invalidate it after relevant changes. Report exact commands, results and pending manual tests. Never claim a cached or skipped test passed, and never skip mandatory release gates.
