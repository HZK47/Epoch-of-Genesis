# Epochs of Genesis — Owner decisions

**Effective:** 2026-12-13 · **Authority:** explicit owner instructions, superseding earlier defaults and conflicting provisions of the handoff. These are decisions, not implementation or test evidence. The owner has delegated ordinary project decisions to the agents; do not request routine approval.

| ID | Owner decision | Operational interpretation |
|---|---|---|
| OD-001 | Official spelling: Epochs of Genesis | EOG; keep `cdg_core`, `cdg:` and repository slug unchanged. |
| OD-002 | Automated runtime testing: Allow headless server and GameTests only | Isolated non-GUI dedicated servers and headless server-side GameTests permitted for AI, subagents and CI. No Minecraft client launch, virtual-display client, integrated server, or agent-driven GUI playtest. |
| OD-003 | Mod count objective: Prioritize quality and compatibility | 1,378 is a researched baseline, not a fixed inventory size or minimum. Add, remove or substitute only with audited justification; preserve intended gameplay and never install excluded mods. |
| OD-004 | Client and server ZIP format: Lightweight packages with automatic mod downloads | Both committed ZIPs derive from one pinned lockfile; automatic, legal, hash-verified downloads, correct side filtering, clear installer errors. No unauthorized bundled binaries. |
| OD-005 | If a core mod is incompatible: Develop a custom replacement when necessary | Prefer a compatible existing solution when adequate; if no adequate solution exists, implement an original, modular replacement that preserves required functionality. Record requirements, migration, dependencies, licensing and tests. |
| OD-006 | Performance versus content: Prioritize content over performance | Retain gameplay content and original optimization targets, but a numerical RAM/load-time miss alone is not grounds for cutting meaningful content or blocking a release. Record misses and justified exceptions; actual stability, functional correctness and resource safety remain required. |
| OD-007 | Publishing platforms: GitHub only | Publish exclusively to the authorized GitHub repository and its Releases. CurseForge/Modrinth may be upstream dependency sources or supported import formats, not publishing destinations. |
| OD-008 | Supported languages: English first, Brazilian Portuguese second | Canonical source language `en_us`; second localization `pt_br`. Externalize text from the start, use English fallback, track translation completeness. |
| OD-009 | English only for this scope | Use English for documentation, prompts, agent output, code/comments, tests/logs, asset names and game text. Ship `en_us` only and defer `pt_br`; externalize localization keys. OD-009 supersedes the second-language portion of OD-008. Preserve proper names and upstream historical evidence. This decision is not implementation or testing evidence. |
| OD-010 | CurseForge-sourced pins: allow, review later (2026-12-16) | The installer may fetch the 64 CurseForge-pinned mods through the public CurseForge download endpoint. Their licence and third-party-distribution flags remain unverified (no API key) and stay marked review in the rights matrix and release notes. |
| OD-011 | Rights-held mods: ship installer-only (2026-12-16) | Incendium Legacy, Nullscape, Structory, Structory: Towers and Terralith may ship as installer-downloaded mods like the others: never bundled, and the research-read hold (agents do not read their contents) stays in force. |
| OD-012 | Same-day version ties: newest upload (2026-12-16) | For Deeper and Darker: Spellbooks, Trail&Tales Delight and LNE Wizards Add-On, pin the most recently uploaded file and record it as a decision-log entry. |
| OD-013 | Runtime testing authorized: headless server and client (2026-12-16) | Minecraft runtime testing is authorized for disposable root-local worlds, with finite timeouts, bounded heap and process-tree cleanup; both a headless dedicated server and a client boot are allowed. This supersedes the AGENTS.md prohibition for those runs only. Record exact commands and results; claim no more than what ran. |

## Scope of override

- The live requirements, plan and open-question ledgers reflect these decisions. The original design Markdown and extracted historical decision/design tables remain a provenance snapshot; newer OD entries override only conflicting provisions. `docs/decisions/LOG.md` records adoption.
- Performance: preserve the 60/40/20 s and 5 GB Lite goals and five presets as optimization targets. Measure where allowed; document honest hardware recommendations and tradeoffs. Content priority is not permission to ship known crashes, unsafe resource usage, corrupting behavior or broken dependency graphs. Keep actual applicable correctness and stability gates.
- Runtime: headless testing is now authorized, not already executed. Use isolated disposable worlds under the checkout; finite timeouts, bounded heap, verified process-tree cleanup and sanitized logs. Verify applicable server boot, GameTests and server-side integration. Client-side UI, actual client load/join, graphics and human playthrough evidence must still come from an authorized external tester unless later explicitly authorized otherwise.
- Release: required applicable static and headless gates must pass before promotion. Missing client/manual evidence remains explicitly pending; publish only an appropriately labeled prerelease until all required functional acceptance is proven. Numeric performance targets may be missed with a recorded content-priority exception; never call them passed if missed.
- No changes to the remote repository, source implementation, executable release artifacts or actual game-test results are supplied by this policy update.

## OD-014 Mojang EULA accepted (2026-12-16)

The owner stated in chat: "All EULA terms accepted." `eula=true` was set in the disposable `.tmp/prod-server/eula.txt` only. The owner also asked the agent to decide ordinary questions itself and ask fewer questions.
