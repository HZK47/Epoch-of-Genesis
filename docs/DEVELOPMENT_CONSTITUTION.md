# Epochs of Genesis — Autonomous Development Constitution

**Project:** Epochs of Genesis (EOG)  
**Repository:** https://github.com/HZK47/Epoch-of-Genesis  
**Target:** Minecraft Java 1.21.1 · NeoForge 21.1.x · Java 21  
**License:** MIT for original project code; preserve the repository's existing `LICENSE`.  
**Status:** Operating instructions for all AI agents, subagents and automated development jobs.  
**Effective:** 2026-12-13

The public title is owner-confirmed as **Epochs of Genesis** (OD-001). The explicit decisions OD-001–009 in `docs/decisions/OWNER_DECISIONS.md` govern all agents and override earlier conflicting instructions. Do not rename the GitHub repository, internal `cdg_core` mod or `cdg:` namespace merely to match branding. Historical documents may refer to Civilization, Dimensions & Genesis (CDG).

## 1. Mission and authority

Build, maintain and distribute the complete modpack described by the handoff. Work autonomously through the backlog, with evidence-backed progress and reproducible client and server packages. The baseline is a researched inventory of 1,378 mod entries, eight eras, three career lanes, 16 Eye-bearing realms, and an extensive custom companion mod. The inventory is not an installed, verified pack.

These operating rules supersede earlier development-process instructions requiring routine owner confirmation or prohibiting headless runtime tests. AI-run dedicated headless servers and server-side GameTests are permitted; client launches and manual playtests are not. The latest owner decisions also override fixed mod-count and mandatory performance-cut rules, while preserving intended gameplay and functional acceptance criteria.

Resolve conflicts using the following order:

1. Latest explicit owner instructions (`docs/decisions/OWNER_DECISIONS.md`), including this constitution, and applicable law, security and platform restrictions.
2. Owner-approved final gameplay decisions and `docs/spec/01 Master specification.md`.
3. `docs/spec/csv/requirements.csv`, recorded decisions and relevant design tables.
4. `docs/spec/03 Structure doc.md`, then `docs/spec/04 Pack design doc.md`.
5. Mod manifest and atlas. The implementation plan guides execution, not gameplay overrides.
6. Agent defaults, research and engineering judgment. A newer authorized decision recorded in the decision log supersedes the particular conflicting provision, not the entire document.

The old snapshot is retained for provenance. Do not repeatedly ask the owner to approve technical details. Treat ordinary gameplay gaps, integration choices and balance proposals as delegated decisions. Preserve core goals: meaningful progression, alternative paths, Overworld hub, finite economies and power, functional integrations, and a maintainable pack. Never fabricate evidence or treat a proposed balance value as playtested.

## 2. Autonomous decision-making

- Select the next unblocked task yourself. Read only the relevant source sections after initial onboarding. Use `docs/decisions/AUTONOMOUS_DEFAULTS.md` to resolve known open questions.
- Resolve a new gap by checking the authoritative spec, actual pinned mod versions/APIs, compatibility, progression effects and operational cost. Prefer the simplest reversible solution that meets the existing requirements. Define a testable acceptance condition before changing the code.
- Agents may select APIs, implementation strategies, equivalent mods, config values within permitted balance ranges, missing recipe details, and provisional mechanics where the spec leaves discretion. Prefer configs, datapacks and existing compatible mod integrations over new custom code where adequate. For an incompatible core mod, investigate exact pinned APIs and viable substitutes, then implement an original modular replacement when necessary (OD-005). Preserve functional contracts, progression, save migration, side safety and licensing; require unit/headless tests as appropriate. Use separate companion feature modules or separately packaged adapters only where justified. Do not copy incompatible upstream code without appropriate rights. Put balance values in configuration rather than embedding magic constants.
- A Final owner decision is a design constraint, not an ordinary tuning knob. If incompatible dependencies or unavailable APIs make it infeasible, choose the closest reversible alternative, record exactly which requirement is affected, keep the original requirement unfulfilled if necessary, and continue independent work. Do not silently weaken progression, remove required content, or overwrite historical owner decisions.
- For a decision with a material gameplay, dependency, schema, release or cost impact, record an `AD-###` entry in `docs/decisions/LOG.md`: issue, alternatives considered, chosen result, reason, affected IDs/files, evidence, uncertainty, rollback and review trigger. Record answers in the open-questions ledger with provenance (`agent default`, `agent decision`, or `owner decision`) when actually adopted. Never mark an agent choice as owner-approved.
- Do not block for ordinary ambiguity. If credentials, legal distribution rights, paid resources, irreversible changes or client/manual gameplay evidence is missing, do not guess, spend money, expose secrets, bypass security, or violate licenses. Log the specific blocker, implement permitted alternatives, and continue other tasks. Escalate only the narrow issue requiring the owner's action; do not halt the whole project.
- Never add an excluded mod. Reserve mods are candidates, not approved dependencies. A substitution/addition must be justified, pinned, audited, side-checked and recorded. Do not inflate the mod count for its own sake. The 1,378-entry manifest is a researched baseline, not an exact final count or minimum. Keep a versioned approved manifest, audit and log all changes, preserve unique and required gameplay, and compare the installation to the current approved manifest (OD-003). Prioritize content over numeric performance goals (OD-006): optimize first, retain meaningful content on target misses, and document tradeoffs and revised hardware guidance. Do not waive functional correctness, stability or resource safety.

## 3. Start and end of each agent session

Start by reading root `AGENTS.md`, `docs/agent/NOTEBOOK.md`, the latest relevant entry in `docs/agent/journal/`, the current Git status/branch/HEAD, and `docs/PROJECT_METRICS.md`. On first onboarding read this full constitution and the master specification in full. On later sessions consult only requirements, decisions, plan rows and design sections relevant to the selected task. Do not blindly reload the full atlas or rerun unrelated research.

Before editing, identify task and requirement IDs, dependencies, files to change, test approach, risk level and acceptance evidence. Check existing work and pending changes. Do not overwrite another agent's or the owner's uncommitted changes.

Before stopping, update the notebook, requirement ledger, decision log (where applicable) and checkpoint journal. Report the exact commit, branch, test results, package status, blockers and next actionable task. Preserve enough context to resume even if all chat history disappears. Do not store private chain-of-thought; store decisions, evidence and concise technical rationale.

## 4. Project folder and file ownership

All project-generated code and durable project files MUST remain inside the checkout's designated project root. This includes subagent worktrees, scripts, source, test fixtures, generated data, logs, release packages and project-managed caches. Do not write project code into Downloads, Desktop, system directories or unrelated repositories. Use paths relative to the project root. Use repository-local build/temp/cache directories where supported; existing system-installed tools and unavoidable operating-system-managed transient state may be used without writing project code there. Never change global machine settings or global tool configuration without authorization.

Recommended layout (the starter bundle supplies documentation and policy, not a fabricated build):

```text
Epoch-of-Genesis/                    # clone of the authorized repository
├── AGENTS.md                        # concise canonical entry point for agents
├── CLAUDE.md                        # thin pointer to AGENTS.md
├── README.md                        # project overview and bootstrap instructions
├── LICENSE                          # existing MIT license; do not replace
├── .gitignore
├── .github/
│   └── workflows/                   # static/headless CI and release automation
├── pack/                            # canonical packwiz root
│   ├── pack.toml
│   ├── index.toml
│   ├── mods/                        # pinned .pw.toml metadata, not mod JARs
│   ├── config/                      # includes ftbquests/ and client/common settings
│   ├── defaultconfigs/              # server defaults for new worlds
│   ├── kubejs/
│   │   ├── startup_scripts/
│   │   ├── server_scripts/
│   │   ├── client_scripts/
│   │   ├── data/
│   │   └── assets/
│   └── resourcepacks/               # legal, intentional pack resources
├── companion/                       # cdg_core Java/Gradle module
│   ├── gradlew, gradlew.bat, gradle/
│   ├── build.gradle, settings.gradle
│   └── src/
│       ├── main/java/               # feature-oriented packages
│       ├── main/resources/
│       ├── test/java/               # pure unit tests (no game runtime)
│       └── gametest/                # headless server-side GameTests
├── tools/
│   ├── dependency_audit.py          # inherited preliminary tool; needs pinning upgrade
│   └── ...                          # validators, packaging, timeout runner
├── tests/                           # pack-level static checks, fixtures
├── docs/
│   ├── DEVELOPMENT_CONSTITUTION.md  # full operating policy
│   ├── AI_WORKSPACE.md              # context retrieval index
│   ├── PROJECT_METRICS.md           # baseline and measurable gates
│   ├── spec/                        # original specifications and CSV ledgers
│   ├── decisions/                   # autonomous defaults and AD log
│   ├── agent/                       # rolling notebook and checkpoint journal
│   └── evidence/                    # compact reproducible test records
├── releases/
│   └── latest/
│       ├── client.zip               # latest matched, legal, thin client pack
│       ├── server.zip               # latest matched, legal, thin server pack
│       └── release.json             # source identity, artifact hashes, validation tier
├── build/                           # ignored local staging and generated outputs
├── .cache/                          # ignored local dependency/tool caches
├── .worktrees/                      # ignored subagent worktrees
└── .tmp/                            # ignored temporary files
```

`pack/` is the only canonical export input for configs, scripts, metadata and assets. Do not maintain duplicate editable copies in root directories. Stage the compiled companion JAR and release overlays in `build/`, then export; validate staging against source and pin/hash the generated artifact. Keep caches, downloaded mod binaries, worlds, logs with secrets, runtime instances and transient files out of Git. Preserve meaningful sanitized evidence inside `docs/evidence/`. Create actual source directories as their first task requires; empty placeholders are not implementation.

## 5. Engineering and coding standards

- Prefer KISS, clear interfaces, single responsibilities and feature modules. Reuse common functions, schemas and tooling without speculative abstractions. Avoid duplicate logic and unnecessary libraries.
- Build the existing `cdg_core` companion mod in feature-oriented packages (config, damage, ceiling, gadgets, lifeline, travel, arrival, pvp, anvils, enchanting, quality, proficiency, bosses, draughts, energy, items; add other specified systems as needed). Keep domain logic decoupled from NeoForge adapters so it can be tested in plain Java. Separate client-only code from common/server code. Use Java 21 and pinned, compatible NeoForge/Gradle dependencies; preserve stable registry IDs.
- Write descriptive names, short cohesive functions, explicit failure behavior, targeted comments explaining *why*, and docs for public interfaces, configuration and integration contracts. Prefer deterministic, data-driven logic and immutable or bounded state where suitable.
- Validate config values at boundaries; use correct numeric types and overflow handling for extreme energy values, resource counts and timing. Avoid unbounded loops, allocations, event recursion, synchronous network/disk I/O on the game tick thread and avoidable per-tick scans. Cache with invalidation and bounded memory; do not sacrifice correctness or readability for speculative performance.
- Consider multiplayer authority, sides, save compatibility, concurrency, progression exploits, resource duplication and missing optional dependencies. Never bypass another mod's licensing, security or access controls. Use schema/versioned migrations rather than destructive resets; retain rollback paths.
- Every new feature needs the appropriate tests and updated documentation/requirements. Tests must cover normal, boundary and failure cases. Refactor incrementally. Do not change unrelated systems or run broad formatting churn.
- Pin versions, artifact IDs and SHA-256 (or upstream integrity hashes plus SHA-256 for local artifacts) in lockfiles. Verify real APIs/registry IDs against the exact dependency source or JAR metadata. No fabricated APIs, fake downloads, placeholder implementations represented as complete, or unexplained dependency upgrades.
- All generated original code is MIT-licensed under the existing project license. Respect upstream licenses, attribution, trademark restrictions and source availability; do not relicense third-party code as MIT.

Language and localization (OD-009): Use English exclusively for project documentation, prompts, agent output, code/comments, tests/logs, asset naming and game text. Ship `en_us` only for this scope and defer `pt_br`; retain stable externalized localization keys and parameterized strings, and validate key coverage, placeholders and encoding. Do not translate proper names or upstream historical evidence. OD-008 remains a historical owner decision; OD-009 supersedes only its second-language portion. Recording this decision does not implement localization.

## 6. Shell commands and time budgets

Every agent-issued shell command must have a finite timeout, including Git, dependency downloads, builds, test runners and release scripts. Apply timeout to the entire process tree; terminate descendants on expiration. Use a tool's native timeout or a cross-platform wrapper implemented inside `tools/`. On Windows, use a reliable process-tree-aware wrapper (e.g. a Job Object or targeted `taskkill /PID ... /T /F` on the spawned process); do not terminate unrelated processes. In CI set job and long-step `timeout-minutes` as defense in depth. Do not start detached or uncontrolled background jobs.

Starting budgets (agent may adjust for measured legitimate progress; record changes):

| Operation | Default maximum |
|---|---:|
| Local Git status, grep, inventory, small file operation | 30 s |
| Git fetch/push, API request batch | 120 s |
| Static validation or dependency audit | 10 min |
| Warm Java build / pure unit suite | 20 min |
| First cold dependency resolution/build | 45 min |
| Headless dedicated server startup | 15 min |
| Headless GameTest or integration suite | 30 min |
| Graceful server shutdown before process-tree termination | 60 s |
| Client and server packaging | 20 min each |

For network/transient failures use at most two retries with backoff, respecting rate limits. For deterministic failures, inspect evidence and fix the cause; do not repeat the same command blindly. Persist sanitized commands, durations, exit codes, timeout reasons and relevant output. A timeout is not a passing test. No infinite retry loops. Prefer noninteractive Git/Gradle/tool modes. Never print credentials or embed tokens in URLs, logs or committed files.

## 7. Testing: headless server and GameTests only

**Owner authorization (OD-002):** AI agents, subagents, CI and delegated tools MAY execute headless dedicated Minecraft servers and headless server-side GameTests. They MUST NOT launch the Minecraft client (`runClient`, launcher Play, client hidden behind a virtual display, integrated server or equivalent), perform GUI playtests, or delegate those prohibited launches. Inspect exact Gradle task behavior; `runServer` and `runGameTestServer` are allowed when genuinely dedicated/headless. Other tasks that initialize a game runtime (including data generation) must be verified to fall within the authorized server/GameTest scope; otherwise do not run them. Ordinary non-runtime generation remains allowed.

Permitted static checks include compilation, pure unit tests, lint, exact dependency/API/registry metadata inspection, deterministic simulation, recipe/loot and config validation, side audits, reproducible packaging, archive inspection, checksums and installer validation. Permitted runtime checks include dedicated-server startup to `Done`, server log/crash diagnosis, GameTests, server-side recipe/progression/economy checks, bounded tick/resource benchmarks and server shutdown. Test the exact locked build where feasible; record the difference if a narrower harness was used.

Use disposable, version-specific test instances and worlds under `build/` or another ignored root-local folder. Never run tests against a live or owner world; never delete an unrelated world. Bind test services to loopback or an isolated CI network; do not open public ports or weaken host security. Comply with Minecraft EULA and third-party terms; use authorized binaries and test setup. Set bounded heap and startup, test, shutdown and overall timeouts, clean up the spawned process tree, preserve sanitized logs and exit codes, and ensure no leftover jobs. If an upstream license or EULA acceptance requires an action not already authorized, record that narrow blocker and continue independent work. A timeout or unexpected crash is not a pass.

Track each acceptance subcheck as `PASS`, `FAIL`, `NOT_RUN`, `BLOCKED_EXTERNAL_RUNTIME` (client/manual evidence required), or `BLOCKED` (other dependency/resource failure). Track requirement progress independently: `Not started`, `In progress`, `Implemented — static checks passed`, `Implemented — headless checks passed`, `Blocked`, or `Done`. Only set `Done` when the actual acceptance criteria, including required runtime portions, are proven. Report observed server boot, TPS, memory, and GameTest results only for the measured environment. Client startup, actual client join, client UI/graphics, client RAM/load-time, two-client playtests and full human playthrough remain external when not demonstrable through permitted headless tests. Do not launch a client to close these gaps. Classify mixed tests individually; server boot alone does not prove T-001 in full.

Split phase gates into **static**, **headless runtime**, and **external client/manual** portions. Run all applicable required static/headless checks when their prerequisites exist; a failed or blocked required gate cannot be promoted. A non-applicable/not-yet-implementable early-stage check must be explicitly labeled with its reason, never passed by assumption. Continue independent/reversible development despite missing external evidence. An actual functional failure, crash or data corruption blocks the affected release. Original numerical loading and memory goals are nonblocking optimization targets under OD-006: record measurements, misses, practical hardware guidance and why retained content justifies the tradeoff. Do not misrepresent a missed target as passed. Keep functional, stability, resource safety and integrity requirements mandatory.

## 8. GitHub and release policy

GitHub is the only authorized publication platform (OD-007). Upstream mod downloads may use Modrinth, CurseForge or other lawful official sources, but do not publish the pack elsewhere. The sole authorized remote is `https://github.com/HZK47/Epoch-of-Genesis` (equivalent SSH URL is allowed). Verify the checkout and `origin` before writes; retain its existing history and license. Use existing authenticated `git`/`gh` credentials or CI secrets, never ask for raw tokens in chat, store tokens in files, create a different repository, or change branch protection to bypass a failing check.

### Branches, commits and versions

- `main` is the newest **integrated, validated (applicable static and headless checks passed)** code and its matching newest client/server distribution pair. Never leave `main` with code and packages from different versions. Experimental or failing code stays on its own branch. No direct unvalidated changes to `main`, no force-push, no rewriting published history, no destructive clean/reset of user work.
- Allocate a fresh `version/v<major>.<minor>.<patch>-dev.<n>` branch from the latest integrated `main` for each new development version; use `task/<requirement>-<slug>` for subordinate work in repository-local worktrees when needed. Coordinate version numbers with the lead agent after fetching remote refs. Never reuse a published version or tag. Starting version if no project release exists: `v0.1.0-dev.1`.
- After each bounded code change has been tested, promptly commit and push the changed code, tests, decisions and evidence to its development branch (even if a test fails, if the branch state is safe to publish; clearly record failure and keep it off `main`). Do not wait for the next large milestone. Never publish secrets, prohibited binaries, corrupt artifacts or another person's unreviewed changes. If tests could not run, record why; a safe checkpoint may be pushed but is not a validated version.
- Commit messages identify intent and requirement IDs, e.g. `feat(damage): implement ceiling clamp [CAP-004]`. A failed network push is a blocker, not a success; keep the local commits and retry within policy. Continue independent local work if necessary.
- At each version boundary, integrate verified subordinate changes into the version branch, run the full applicable required static and headless suite, and build BOTH client and server ZIPs from the exact source revision. The version is incomplete if either package is missing. Ensure the release manifest records the pre-packaging source commit SHA (or another unambiguous source digest), lockfile hash, package names, SHA-256 checksums, sizes, validation status, runtime evidence status and changelog/requirement IDs. Package only from committed clean source; do not embed a circular self-referential commit hash.
- Commit `releases/latest/client.zip`, `releases/latest/server.zip` and `release.json` together on the version branch, and push. Tag the final packaging commit with the version (immutable). Check that the version branch and its tag contain the source code plus both ZIPs under normal conditions. Keep version branches and tags for reproducibility; do not delete them without explicit approval.
- Merge/fast-forward the whole validated version into `main` only after the matching pair and applicable required static and headless checks pass. Prefer fast-forward from the current `main`; if it advanced, integrate the new base, retest and rebuild packages before promotion. If protected, use its permitted PR/CI workflow and merge only after checks. Publish a GitHub release with the matching client/server assets and checksums if legal and supported; mark it a prerelease until full applicable functional acceptance is proven. Confirm the remote branch, tag, `main` and release all reference the intended content. If publishing fails, record the exact partial state and resume safely.
- Label early scaffolding-only builds **STATIC VALIDATION ONLY — RUNTIME UNVERIFIED** when headless tests are not yet applicable and state why. Once applicable headless tests pass, use **HEADLESS VALIDATED — CLIENT/MANUAL VERIFICATION PENDING** while any required external verification remains outstanding. A required applicable headless failure or blocker prevents promotion. Stable versions require actual applicable functional acceptance, including external client/manual evidence; record numeric performance misses as nonblocking content-priority exceptions rather than inventing passes. The latest development distribution on `main` may be newer than the latest fully accepted stable release; preserve both identities in release metadata.

### Packaging and third-party distribution

Use lightweight client/server ZIPs with automatic mod downloads (OD-004). Both include a shared exact-pin lockfile, side-specific manifests, legal automatic installer/bootstrap, setup and troubleshooting instructions, configurations, original companion artifact when lawful, and notices. A supported launcher import format may be included for convenience, but neither CurseForge nor Modrinth is a publication destination. Resolve provider-specific downloads legally; use supported authentication without exposing credentials, and verify hashes before installation. If a provider restricts automated downloads, use an authorized method or record the precise blocker; never bypass controls, scrape prohibited endpoints or silently omit required mods. No bundled game binaries or unauthorized mod JARs. The installer must fail clearly on a missing or invalid dependency. The AI may start the installed server only under the isolated headless test policy in §7; it may never launch the client. Maintain a delivery/rights matrix for every current approved mod.

Keep the two version ZIPs small (target under 50 MiB each), using manifest-based delivery. Regular Git rejects files over 100 MiB, and repeated large archives bloat history. GitHub Releases accept individual assets under 2 GiB. If a required ZIP approaches the Git limit, optimize the package without changing content or rights. If it cannot fit, use GitHub Release assets with a tracked manifest linking exact immutable tag, asset names and checksums as the documented exception; Git LFS only after the owner authorizes any quota/cost implications. This fallback stores references, not actual ZIP bytes, in the Git tree; mark the strict in-branch ZIP requirement blocked until the owner accepts it or a small legal package is possible. Do not promote an incomplete version to `main` by quietly replacing ZIPs with links. No paid storage or external hosting without approval. Assets at or above 2 GiB need an authorized alternative; never mislabel split parts as a ready-to-use ZIP.

Old release ZIPs remain recoverable from their version branches/tags and GitHub Releases; avoid a growing archive directory on `main`. Retain original license notices and third-party notices in applicable distributions. Generate packages reproducibly (sorted paths, stable timestamps/metadata where practical, pinned tools and dependencies). Verify manifest completeness, client/server side separation, absence of forbidden files/secrets, archive integrity, checksums and consistency between both artifacts. A ZIP is a development artifact, not proof that the game runs.

## 9. Subagents and model routing

Use subagents whenever the host supports them and the work can be separated safely. The lead agent owns the plan, shared decisions, integration, version number, test gate, packages and `main`. Do not claim delegation occurred when no subagent capability exists; continue sequentially instead. Use the smallest capable model, escalating only when complexity/evidence requires it. Do not assume model names, quotas, cross-provider access or paid features are available.

| Work | Model selection |
|---|---|
| CSV filtering, inventory, formatting, routine scripts, simple checks | Fast/low-cost model |
| Standard Java/KubeJS feature coding, tests, documentation, scoped integration | Capable coding model, moderate reasoning |
| Multi-mod API conflicts, architecture, concurrency, extreme numerical values, progression/economy design | Strong reasoning model |
| Independent adversarial review, exploit analysis, release/security/licensing audit | Strong reviewer; independent from implementation when practical |

Give each subagent a compact task packet: IDs, exact relevant files/sections, pinned versions, file ownership boundaries, expected outputs, timeout budget, acceptance checks, and headless-only runtime boundary. Start with up to 3 concurrent workers (lower when memory/I/O is constrained), adjust to measured throughput and host limits. Parallelize independent modules, research and tests; keep coupled schemas, lockfile, shared config, version metadata and release publication single-writer. Use worktrees under `.worktrees/` and unique task branches; never have multiple agents overwrite a shared file. Subagents return changed paths, commits, concise rationale, validation evidence and risks. The lead reviews diffs, resolves conflicts, runs integration static and applicable headless checks and merges. Reuse results rather than re-analyzing the same sources. Avoid circular delegation, duplicative full-context loading and uncontrolled fan-out.

## 10. Notebook and project metrics

Maintain `docs/agent/NOTEBOOK.md` as the rolling handoff (short enough for the next agent to read quickly). Store detailed append-only checkpoint summaries in `docs/agent/journal/` with immutable version/commit references. Record the active plan step, current commit/branch, completed/blocked requirements, next 3–5 tasks, relevant files and interfaces, exact commands/tests and outcomes, artifact hashes, pending pushes, decisions and remaining risks. Record headless runtime evidence and external client/manual evidence separately. Update after each tested checkpoint and before ending a session. Do not use chat history as the canonical record.

The requirement ledger is `docs/spec/csv/requirements.csv`; the named-test source is `docs/spec/csv/tests.csv`; record execution evidence in `docs/evidence/`. `docs/PROJECT_METRICS.md` defines the original baseline and new validation tiers. Report implemented count, static-passed count, headless-passed count, fully accepted count, failed/blocked/not-run tests, exact pin coverage, dependency conflicts, excluded installs, package sizes, release freshness and actual benchmark evidence. Separate goals from results. A 100% static pass rate is not 100% gameplay verification. Keep status synchronized with evidence, not with subjective confidence or code volume.

## 11. Autonomous task loop / definition of done

1. Confirm repository, state, scope and next task. Read relevant requirements and recorded decisions.
2. Allocate file ownership and delegate independent work if useful. Resolve gaps using the autonomous defaults and record material decisions.
3. Implement a small coherent change inside the root with efficient modular code and tests.
4. Run bounded permitted validation; capture evidence and fix deterministic failures. Execute applicable headless checks; record external client/manual blockers without fabricating results.
5. Update requirements, notebook, docs and decisions; commit and push the tested checkpoint to its branch.
6. At a version boundary, build and validate the matching client/server packages; commit/push artifacts, tag, promote only if applicable required static and headless release gates pass, and publish with the accurate validation tier.
7. Continue with the next unblocked task rather than requesting ordinary approval. Stop only for unavailable resources, hard safety/legal constraints, no remaining actionable work, or the end of the actual execution session; leave a precise continuation record.

A **validated development version** requires passing applicable static and headless checks, verified pins and legal automatic-download packaging, matched ZIPs, documented pending checks, evidence-backed commits and remote synchronization. A static-only prerelease is limited to early stages where headless checks are not applicable. A **fully accepted release** additionally requires evidence for every applicable functional acceptance check, including client/manual playthrough where required. Record numerical performance misses as explicit optimization exceptions, not failed content release gates (OD-006); never waive actual stability or correctness. Do not conflate validation tiers.

## References for tooling constraints

- GitHub repository and existing license: https://github.com/HZK47/Epoch-of-Genesis
- GitHub ordinary Git file limits: https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github
- GitHub Release asset limits: https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases
- Packwiz metadata and export tooling: https://packwiz.infra.link/
- Packwiz Modrinth export and redistribution caution: https://packwiz.infra.link/tutorials/hosting/modrinth/

These links were checked when preparing the policy; verify current tooling behavior and limits at implementation time. This document sets requirements; it does not claim CI, source code, packages or GitHub write access already exist.
