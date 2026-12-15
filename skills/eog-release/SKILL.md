---
name: eog-release
description: Prepare validated version branches, commits, GitHub pushes, matching client/server ZIPs and release evidence.
---

# eog-release

Read constitution §8 and actual repository state. Verify authorized origin and Git credentials without leaking secrets. Use unique version branches and bounded commands, no force pushes. Tested changes get committed and pushed; failing checkpoints stay off main. Before version promotion verify required gates, source revision, lockfile, legal exact-pin download paths, both side-filtered lightweight ZIPs and release metadata/checksums. The owner currently prohibits Minecraft runtime: mark required headless checks blocked and do not promote a version requiring them until later explicit authorization and successful checks. Keep GitHub-only publication. Respect branch protections and known client/manual pending evidence. Bootstrap tooling alone is NOT a pack version: push a separate `bootstrap/agent-workspace` branch without a release or main promotion; do not fabricate ZIPs. Record blockers if credentials or packages are missing.
