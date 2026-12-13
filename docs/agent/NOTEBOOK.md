# Successor notebook — bootstrap checkpoint

- Project root: `C:\EoG`; authorized origin: `https://github.com/HZK47/Epoch-of-Genesis`; branch: `bootstrap/agent-workspace`. The checkout began at `a84ab8b1385667ba5d0cf3eaf0c90f9fd77ac1cf5b69a7af202b3bff092341f3`. Run `git rev-parse HEAD` for the current checkpoint; a commit cannot contain its own SHA. See the latest journal and `READINESS.md` for push status.
- **BLOCKED:** do not treat the workspace as ready until `tools/toolchain/readiness.json` and the full fresh-shell preflight pass. Initial Go telemetry was written outside the root and needs owner review; the Git checkpoint also needs verification. A bounded future headless workflow is configured but hard-disabled pending authorized runtime verification. See `READINESS.md`.
- Host observed: Windows x64, Python 3.13.17 with SQLite FTS5, JDK 21.0.13.1, Git 2.56.1, Node 24.24.0, Claude Code 2.1.334. Project-local Go 1.27.5, pinned Packwiz, NeoForge 21.1.268 and Gradle 9.2.1. Exact sources and hashes: `tools/toolchain/lock.json`.
- Full compile and pure JUnit passed; canonical empty Packwiz metadata, fixture refresh/export and pinned installer acquisition passed. Final preflight passed 17 agent and five format tests but exited 1 for containment and Git blockers. No Minecraft runtime, gameplay implementation, release package or interactive Claude session was launched. LOC-001 is a recorded decision only; Phase 0.1 remains pending.
- Latest owner language rule: English only, `en_us` for current scope; preserve OD-008 as history and apply OD-009. The EOG resource pack should have a distinct original look and eventual item-wide coverage; preserve the installed original appearance as a separate fallback. Visual references and coverage limits: `skills/eog-textures/STYLE_GUIDE.md`.

## Commands

```powershell
cd C:\EoG
pwsh -NoProfile -File .\tools\toolchain\setup.ps1
pwsh -NoProfile -File .\tools\toolchain\preflight.ps1 -Full
# After every required check passes, the owner may start Claude:
pwsh -NoProfile -File .\tools\toolchain\start-claude.ps1
```

Project skills are authored in `skills/` and synchronized to `.agents/skills/` and `.claude/skills/`; run `python tools/agent/sync_skills.py --check`. Claude startup prompt: `docs/agent/CLAUDE_START_PROMPT.txt`. Do not claim interactive skill discovery or authentication without testing it in the owner's session.

## Next actions

1. Resolve the containment and Git blockers in `READINESS.md`; rerun full preflight from a fresh shell, update evidence and verify the pushed branch SHA.
2. From the tested bootstrap checkpoint, create the first real `version/` branch under the constitution; use the task selector and complete Phase 0.1 only when its actual criteria pass.
3. Obtain authoritative exact-version item registries and approved pack entries, then use `tools/agent/item_coverage.py` to plan the two appearances. Do not treat the fixture as completed art.
4. Resolve exact approved mods and legal acquisition/side metadata incrementally; do not bulk-install the unpinned research inventory. Continue with the selected next plan step and task-specific context.
