# Successor notebook — bootstrap checkpoint

- Project root: `C:\EoG`; authorized origin: `https://github.com/HZK47/Epoch-of-Genesis`; branch: `bootstrap/agent-workspace`. The tested bootstrap commit `8ebf9f7f151dd41b44f9a5fd1d9ebaca7f81c2e0c6affb0f3add615608fcd7b6` was pushed and its remote SHA verified. Run `git rev-parse HEAD` for the current evidence-only successor commit; a commit cannot contain its own SHA.
- **Bootstrap preflight passed:** the final fresh-shell full gate exited 0; verify the final pushed commit with `git rev-parse HEAD` and `git ls-remote --heads origin bootstrap/agent-workspace`. Initial Go telemetry was moved reversibly into ignored project-local recovery; scoped Go configuration now remains inside the project. A bounded future headless workflow is configured but hard-disabled pending authorized runtime verification. See `READINESS.md`.
- Host observed: Windows x64, Python 3.13.17 with SQLite FTS5, JDK 21.0.13.1, Git 2.56.1, Node 24.24.0, Claude Code 2.1.334. Project-local Go 1.27.5, pinned Packwiz, NeoForge 21.1.268 and Gradle 9.2.1. Exact sources and hashes: `tools/toolchain/lock.json`.
- Full compile and pure JUnit passed; canonical empty Packwiz metadata, fixture refresh/export and pinned installer acquisition passed. Final full preflight passed, including 17 agent and five format tests. No Minecraft runtime, gameplay implementation, release package or interactive Claude session was launched. LOC-001 is a recorded decision only; Phase 0.1 remains pending.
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

1. Verify the current pushed branch SHA, then run the full preflight from the prepared checkout; see `READINESS.md` for the containment recovery and evidence.
2. From the tested bootstrap checkpoint, create the first real `version/` branch under the constitution; use the task selector and complete Phase 0.1 only when its actual criteria pass.
3. Obtain authoritative exact-version item registries and approved pack entries, then use `tools/agent/item_coverage.py` to plan the two appearances. Do not treat the fixture as completed art.
4. Resolve exact approved mods and legal acquisition/side metadata incrementally; do not bulk-install the unpinned research inventory. Continue with the selected next plan step and task-specific context.
