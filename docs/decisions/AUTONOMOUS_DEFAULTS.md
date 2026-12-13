# Epochs of Genesis — Autonomous Defaults and Decision Preview

Effective 2026-12-13. Read with `AGENTS.md` and `docs/DEVELOPMENT_CONSTITUTION.md`.

## Decision status

The owner delegated ordinary project decisions to the AI. The following defaults allow development to continue without waiting for approval. Unless marked OD/owner-confirmed, they are **agent operating defaults**, not a claim that the owner has explicitly approved each answer. The AI may refine reversible decisions when evidence warrants it, documenting changes in `docs/decisions/LOG.md`. Original owner Final decisions remain constraints. Gameplay-dependent proposals remain unverified until applicable headless or external client/manual evidence exists.

The owner's latest explicit rules take precedence. The owner decisions in `OWNER_DECISIONS.md` are confirmed (OD-001–009): Epochs of Genesis; headless servers and GameTests only; quality/compatibility over mod count; lightweight automatic-download ZIPs; custom core replacements when needed; content over numeric performance goals; GitHub only; and English only for this scope. OD-009 supersedes the second-language portion of OD-008. The MIT, containment, timeout, notebook, subagent and GitHub checkpoint rules remain mandatory.

## 1. Existing handoff: 16 original questions (2 owner-resolved, 14 delegated defaults)

The initial answers below come from `docs/spec/csv/open_questions.csv` (13 December 2026 snapshot). Keep them unless a better evidence-backed delegated decision is documented. No new gameplay proof is implied. Q-007 and Q-010 are explicitly owner-resolved and recorded in the live CSV Answer column. Other defaults remain delegated; record adoption when used.

| ID | Decision | Autonomous default | Qualification |
|---|---|---|---|
| Q-001 | Add thirst? | No. | Temperature and food variety already cover survival; avoid redundant upkeep. |
| Q-002 | Which victory unlocks 75% Armour Ceiling? | First authentic realm-dragon victory (Era V). | Preserve the existing 60% and Primordial 90% steps. |
| Q-003 | Benchmark hardware and protocol? | 8-core 2020+ CPU, NVMe, 32 GB RAM, Medium preset, second/subsequent launch; three runs and median under T-012. | Preserve the master timing definitions. Server benchmarks may run headlessly; graphical client benchmarks remain external. Record exact hardware and lockfile; numerical targets are nonblocking. |
| Q-004 | Apply Heat to defence gadgets? | Yes. | Same Heat framework, as written. |
| Q-005 | Gadget Belt slots? | 4; 5 for Artificer; at most 3 defence slots. | Do not increase stacking without evidence. |
| Q-006 | Discipline counter ring? | Use the proposed ring. | Keep balance provisional until applicable headless and external duel tests. |
| Q-007 | Distribution platforms? | **GitHub only (OD-007; owner-confirmed).** | Use CurseForge/Modrinth only as lawful upstream dependency sources or import formats. No external pack publication. |
| Q-008 | JEI or TooManyRecipeViewers behind EMI? | EMI + JEI plugin compatibility, as proposed. | Do not install the excluded TMRV while it remains excluded. Any proposed replacement requires the applicable exclusion policy and owner constraint to be respected. |
| Q-009 | Server reference hardware? | 8+ cores, 16–24 GB RAM, NVMe. | A planning estimate, not a proven minimum. Record lower-resource optimization opportunities separately. |
| Q-010 | Languages? | **English only for this scope (OD-009; owner-confirmed).** | `en_us` only; use externalized localization keys; defer `pt_br`. |
| Q-011 | Other weapon-family proficiency unlocks? | One signature move at level 20, 30 and 40 per family. | Design consistent with existing weapon roles; data-driven, provisional until applicable headless and external balance tests. |
| Q-012 | Enchantment caps? | Keep master specification §4.9 values. | E.g. existing Breach VI, Fortune V proposals. No automatic cap increases. |
| Q-013 | Free FTB Essentials player teleports? | Disable /home, /warp, /spawn, /back, /tpa and /rtp for ordinary players. | Preserve administrative recovery controls and progression travel rules. |
| Q-014 | Keep GregTech CEu Modern? | Retain the pinned compatible build initially; replace only for a demonstrated blocker. | Test headlessly; consider the handoff fallback, Modern Industrialization, subject to audit; implement an original replacement if no adequate compatible option preserves required functionality (OD-005). |
| Q-015 | Gadget battery ladder? | 10 MFE, 1 GFE, 50 GFE. | Configurable and provisional pending applicable headless or external balance evidence. |
| Q-016 | Permission handler? | LuckPerms. Remove FTB Ranks only after confirming that the relevant FTB integrations support the selected permission API. | No two competing handlers; verify permissions against pinned code and retain runtime test pending. |

## 2. Additional autonomous defaults proposed for this repository

These are engineering policies introduced for autonomous operation, not statements extracted from the earlier design handoff. All remain subject to higher-priority constraints.

| ID | Decision the agent is likely to face | Recommended autonomous default | Alternatives / when to revise |
|---|---|---|---|
| P-001 | Public name spelling | **Epochs of Genesis (OD-001).** | Preserve registry IDs and repository slug. |
| P-002 | Runtime testing | **Headless servers and GameTests only (OD-002).** | No AI-launched client or integrated server; require external evidence for client/manual checks. |
| P-003 | Distribution packages | **Lightweight client/server ZIPs with automatic downloads (OD-004).** | Exact pins, hash verification, legal provider access and correct sides; fail clearly if a dependency cannot be obtained. |
| P-004 | What does `main` represent? | Latest integrated source and matched ZIP pair with applicable static and headless gates passed. | Not failed/incomplete experiments; keep latest stable identity separately from development versions. |
| P-005 | Version numbering | Start `v0.1.0-dev.1` if no existing version; unique development branch and tag for every published increment. | Use semantic major/minor/patch when feature scope and compatibility justify it; never recycle versions. |
| P-006 | How many mods? | **Quality and compatibility first (OD-003).** | 1,378 is a baseline, not an exact count or minimum. No padding; audit every change and preserve gameplay coverage. |
| P-007 | Performance vs breadth | **Prioritize content over performance (OD-006).** | Retain five presets and numeric goals as optimization targets, document misses and optimize without automatic content cuts; required stability/correctness remain hard gates. |
| P-008 | Dependency and version changes | Pin exact 1.21.1 / NeoForge 21.1.x / Java 21 versions; minimal compatible upgrades only. | No unapproved platform migration, wholesale automatic updating or unpinned downloads. |
| P-009 | Missing mechanics / incompatible core mod | **Develop a custom replacement when necessary (OD-005).** | First verify exact incompatibility and compatible alternatives; preserve required features, original licensing, migration and tests. |
| P-010 | Source layout | Single repository, single packwiz source root, one custom companion module with feature-oriented packages. | Split modules only when concrete maintainability or isolation benefits justify the cost. |
| P-011 | Subagent concurrency | Initially 3 independent workers, task-dependent model strength; lead owns shared lockfiles and release integration. | Adjust using actual RAM/I/O, host concurrency limits and available models; if no subagent capability, execute sequentially. |
| P-012 | Updates and saved worlds | Preserve registry IDs, data schemas, and upgrade/migration paths wherever possible. | Incompatible changes require explicit version/changelog warnings, backup instructions and migration tests; no destructive reset of existing worlds by AI. |
| P-013 | Costs and distribution rights | No new paid services, LFS quota spending, token exposure or unlicensed redistribution. | Document narrow blockers and keep independent development going; owner may authorize specific additional resources. |
| P-014 | Multiplayer authority | Server owns game-state-changing rules, permissions, validation and anti-exploit enforcement; client handles presentation. | Deviate only where the pinned API demands it, with documented security reasoning and tests. |
| P-015 | Documentation, output and localization | **English only for this scope (OD-009).** | `en_us` only; externalize text and verify localization keys and parameters; defer `pt_br`. |
| P-016 | AI continuity and data provenance | Git-tracked rolling notebook, append-only checkpoint summaries, source citations/links and reproducible evidence. | Do not depend on proprietary chat history or private reasoning logs. |
| P-017 | Build reproducibility | Pin build tools, dependencies, artifact identity and checksums; deterministic archive creation as practical. | Document nondeterminism rather than claim byte-identical builds without a test. |

## 3. Owner decision status and remaining defaults

All eight owner-preview questions have been answered (OD-001–008); OD-009 supersedes the second-language portion of OD-008. Do not ask them again. Follow `OWNER_DECISIONS.md` and the decision log for the governing decisions.

The remaining 14 handoff questions have delegated defaults above. Q-003 and Q-009 reference hardware is still provisional; use available resources and report the exact environment instead of assuming it is a measured minimum. If a routine design issue arises, select a reversible evidence-backed solution and log it. Escalate only a concrete legal, security, credential, cost or irreversible blocker; continue unrelated tasks.
