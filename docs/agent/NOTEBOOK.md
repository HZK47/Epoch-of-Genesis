# Successor notebook — bootstrap checkpoint

- Project root: `C:\EoG`; authorized origin: `https://github.com/HZK47/Epoch-of-Genesis`; current branch: `task/mod-research-index`, based on verified bootstrap commit `054cca82379c7d9fb9ea7eee0f54512159708302653f930686daa2aeeb28b9d5`. The earlier tested bootstrap commit `8ebf9f7f151dd41b44f9a5fd1d9ebaca7f81c2e0c6affb0f3add615608fcd7b6` was pushed and its remote SHA verified. Run `git rev-parse HEAD` for the current research checkpoint; a commit cannot contain its own SHA.
- **Bootstrap preflight passed:** the final fresh-shell full gate exited 0; verify the current pushed commit with `git rev-parse HEAD` and `git ls-remote --heads origin task/mod-research-index`. Initial Go telemetry was moved reversibly into ignored project-local recovery; scoped Go configuration now remains inside the project. A bounded future headless workflow is configured but hard-disabled pending authorized runtime verification. See `READINESS.md`.
- Host observed: Windows x64, Python 3.13.17 with SQLite FTS5, JDK 21.0.13.1, Git 2.56.1, Node 24.24.0, Claude Code 2.1.334. Project-local Go 1.27.5, pinned Packwiz, NeoForge 21.1.268 and Gradle 9.2.1. Exact sources and hashes: `tools/toolchain/lock.json`.
- Full compile and pure JUnit passed; canonical empty Packwiz metadata, fixture refresh/export and pinned installer acquisition passed. Final full preflight passed, including 17 agent and five format tests. No Minecraft runtime, gameplay implementation, release package or interactive Claude session was launched. LOC-001 is a recorded decision only; Phase 0.1 remains pending.
- Latest owner language rule: English only, `en_us` for current scope; preserve OD-008 as history and apply OD-009. The EOG resource pack should have a distinct original look and eventual item-wide coverage; preserve the installed original appearance as a separate fallback. Visual references and coverage limits: `skills/eog-textures/STYLE_GUIDE.md`.

## Mod research index checkpoint

- `docs/research/mod-index.jsonl` contains 2,216 separately identified source-list rows: 1,378 manifest research entries, 619 excluded rows and 219 reserve rows. It preserves atlas details, dependency/connection/system evidence, source references and clearly labeled possible design-text mentions. It does not approve or install mods.
- `docs/research/mod-index.sources.json` records LF-canonical source hashes and coverage; `docs/research/mod-index-unresolved.jsonl` records 373 references requiring review. The supplied atlas has 602 manifest rows without main-feature details and 100 without summaries/licenses; 96 manifest rows lack provider links. These are unknowns, not proof of absence. The historical snapshot does not verify exact artifacts; separately catalogued candidate hashes have been checked. No live compatibility or runtime behavior was verified.
- Additional research remains **incomplete**: `docs/research/research-findings.jsonl` has 256 in-progress source-list records (158 manifest, 39 excluded, 59 reserve), 442 actual attempts and 696 sourced findings; 1,960 entries have no fresh research. No entry is marked failed or exhaustively researched. Preserve candidate identity conflicts rather than guessing a project.
- `docs/research/compatibility-watchlist.jsonl` contains 23 source-linked leads. Twenty-five creator-source JAR candidates for 23 entries are cached locally and catalogued with hashes and static declarations in `docs/research/artifact-catalog.jsonl`; do not commit or install these binaries. FTB Quests 2101.1.33 declares FTB Library >=2101.1.35, so the inspected 2101.1.28 candidate falls below that bound; an alternative 2101.1.35 candidate meets this particular bound. This is static evidence, not a pack runtime test.
- Artifact acquisition: `docs/research/FETCH.md`; bounded static inspection: `python tools/agent/jar_audit.py <local.jar> --source-url <url> --record-id <id>`. Inspector caps can skip classes, and reports show the exact limits; `--max-classes 10000` scanned all outer classes of AE2, Mekanism core and the Create development candidate. `python tools/agent/artifact_compat.py --check` and `python tools/agent/artifact_baseline.py --check` verify candidate and development-baseline comparisons. `python tools/agent/artifact_resources.py --check` verifies resource overlaps only while the matching local JAR cache exists. These reports do not select mods, resolve nested dependencies or test runtime behavior. The independently checked JEI Maven candidate declares a Minecraft range excluding 1.21.1; the separate CurseForge file is not known to be byte-identical or runtime-tested. Create 6.0.10-280 is a development candidate, not a verified player-release JAR. Tests: `python -m unittest discover -s tests/mod_index -v` (16 passed), `-s tests/jar_audit -v` (31 passed), and `-s tests/research_fetch -v` (7 passed). Continue resolving and inspecting exact artifacts for every source-list entry; do not turn excluded research into pack installation.
- Resume with pending entries across all three lists. Record real source visits and concise source-linked findings; never declare failure before ten distinct definitive-negative leads, and do not count blocked or repeated requests. Provider restrictions and rate limits apply; exact artifact, version, licensing and runtime checks remain open. See `docs/research/README.md` for the schema and merge procedure.
- Run `python tools/agent/mod_index.py build --check`, `python -m unittest discover -s tests/mod_index -v`, and `python tools/agent/mod_index.py find "Mekanism" --limit 3 --summary`. Row-position IDs may change if the source lists are reordered.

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

1. Verify the current branch and remote checkpoint; run the index regression suite and `build --check` after any source changes.
2. Review the unresolved references and identity collisions against authoritative sources; do not treat optional or external dependencies as confirmed missing mods.
3. Research missing feature, provider and license details and resolve exact approved artifact IDs, hashes, sides and lawful delivery before treating any candidate as installed.
4. Start the first development version branch from this tested checkpoint or integrate it; continue Phase 0.1 only when its actual criteria pass, and preserve the two requested visual appearances.
