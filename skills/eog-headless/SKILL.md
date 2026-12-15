---
name: eog-headless
description: Plan and run bounded, isolated dedicated-server and server-side GameTest checks during authorized EOG development.
---

# eog-headless

The owner currently prohibits every Minecraft runtime, including clients, integrated servers and dedicated servers. Treat these checks as blocked until the owner later explicitly authorizes the relevant runtime. If authorized, first read the current constitution and task-specific tests, then inspect actual pinned Gradle task names and arguments; never launch a graphical client or integrated server without separate owner authorization. Use a disposable project-local world, loopback-only networking, bounded heap, startup/test/shutdown timeouts and verified process-tree cleanup. Do not reuse a live world. Capture sanitized logs, command, exact revision, duration and exit code. Triage with `python tools/agent/log_digest.py` and read the relevant raw lines when needed. A pure unit test is not a GameTest, and a headless pass is not a client/manual pass. Escalate runtime or external client checks only within owner policy; report missing prerequisites without claiming a pass.
