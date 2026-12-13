---
name: eog-test-debug
description: Run bounded tests, inspect failures, triage logs, and validate fixes without launching a Minecraft client.
---

# eog-test-debug

Use host tool timeouts and `python tools/agent/run_bounded.py --seconds 120 -- <executable> <args>` for foreground commands. Do not pass secrets on command lines. On Windows use the actual executable (or explicitly invoke cmd.exe for batch files). Never start GUI Minecraft, integrated servers, virtual-display clients or detached daemons. Headless dedicated servers and server-side GameTests are allowed only for actual development, with disposable worlds and bounded heap/cleanup. Bootstrap is static only. Disable Gradle daemon (`--no-daemon`) and isolate caches. Verify process-tree cleanup; the helper is best-effort for descendants on Windows and cannot contain escaped/detached processes. Read bounded `log_digest.py` output first, then relevant raw lines. Redaction is heuristic; review before committing. Reproduce the root cause, add a regression check, report exact commands/outcomes and pending manual tests. Never claim a cached or skipped test passed. No skipping mandatory release gates.
