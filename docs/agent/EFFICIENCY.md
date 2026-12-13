# EOG agent efficiency — operational guide

Use English everywhere (source, documentation, prompts, logs, responses and game text); en_us only. Keep localization keys for possible future translation; do not build pt_br in the current scope. The latest owner instruction supersedes OD-008's second-language portion. Preserve historical snapshots as history and record OD-009 in live governance.

## Session budget
- Canonical root AGENTS.md: concise invariant rules; target <5 KB if practical, without removing owner constraints. Full constitution is a reference. First onboarding once: read owner decisions and master spec, record their hashes/revisions. Subsequent sessions: notebook, Git state, changed owner policies and task-specific retrieval. Do not automatically import the full constitution, metrics, atlas or skill bodies into every prompt. Do not force reload if hashes are unchanged.
- Use `python tools/agent/context.py index` once after import; each search refreshes changed file hashes. Search 3–6 results, ~4–8k characters by default, with exact ID and path prefix. Read cited source lines; broaden only when necessary. Index is rebuildable under `.cache/agent/`, not tracked. Avoid generated/binary files, caches and logs in the index. Source snapshots remain authoritative. No vector DB, API, embeddings or external service required.
- `python tools/agent/tasks.py --limit 5` reads the plan and explicit step state. Phase wildcard dependencies include all steps in that phase. Other prerequisites still need review. `task_state.json` records step status/evidence; never duplicate requirement status in multiple ledgers or infer success from ordering.
- `python tools/agent/run_bounded.py --seconds 120 -- git status --short` is a foreground helper; set host command timeout too. Full logs remain under .cache/agent/logs, use `log_digest.py` for first-pass triage. Never share raw credentials; redaction is heuristic. Disable detached jobs and verify cleanup, especially Windows. Use the verified toolchain setup/repair wrapper for tool installations; all downloads and subprocesses must be bounded. Do not launch Minecraft during bootstrap or a graphical client at any time. Prefer no network except legitimate pinned dependencies/GitHub when needed. Use root-local caches and exact dependency identities.
- Use targeted tests for feedback, full applicable gates for integration and publication. Store fingerprints of source/dependencies/environment beside evidence to avoid rerunning unchanged research; never skip required checks or assume stale results validate new code. Use fast models on routine work and strong models on integrations; avoid multiple agents rereading the same entire context. Use three workers max initially, with disjoint file ownership. Keep one lead responsible for Git and shared state.
- Notebook: compact current checkpoint, evidence paths, next tasks. Reuse prior decisions; record rationale and rollback in decision log. Do not store verbose reasoning transcripts. Compaction should preserve active IDs, file changes, tests, git state, blockers, owner constraints and next steps.

## Portable skills
Canonical sources in `skills/eog-*/`. `python tools/agent/sync_skills.py` copies them to `.agents/skills/` and `.claude/skills/` (project-local Codex/Claude Code discovery). `--check` verifies exact copies. If drift occurs, review and reconcile deliberately; tool never overwrites edited skill files. Keep skills short, descriptions specific, detailed references on demand. Start a new Claude Code session from root after setup. No global installation.

## Measurement
Record index build and unchanged refresh time, file count, query output size, smoke-test duration, and actual available agent usage/time telemetry. Compare like-for-like tasks with/without retrieval before claiming token or latency savings. Characters are not tokens. No synthetic speedup percentages, no forced token quota, no new external model dependency. Do not introduce a second scheduler, embeddings service, mandatory MCP server or complex agent framework unless measured need warrants it.

## Toolchain continuity
Use `docs/agent/TOOLCHAIN.md` and the generated root-local preflight. Consult the exact toolchain lock before adding dependencies; repair only failed probes. Keep dependency downloads and build caches local, and record reproducible version/hash/source evidence. Do not repeat successful setup in every session.

## Pixel workflow
Original native-grid source can be edited as palette-and-row JSON and rendered or previewed with `tools/agent/pixel_workflow.py`; see the texture skill. Fixture generation is not aesthetic approval. Animation metadata checks do not verify game rendering or model resolution.

## Bootstrap observations — 2026-12-13

The first index covered 69 files and 11,404 chunks in 6.357 s; the unchanged refresh took 0.658 s with no changed files. A filtered PKG-001 response contained 1,474 characters. Later integration indexing covered 88 files and 11,461 chunks, with a 0.11 s unchanged refresh. These are host-specific measurements, not tokens or speedup claims; no comparable token-usage telemetry was available. `ONBOARDING.md` records the bootstrap lead's source hashes, not a successor's reading. The tested bootstrap checkpoint and final gate evidence are in `NOTEBOOK.md` and `READINESS.md`.
