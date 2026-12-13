# Epochs of Genesis — AI workspace index

Source snapshot: 13 December 2026; owner policy update OD-001–009, including the English-only override. This is a routing guide, not an additional gameplay specification. Root `AGENTS.md` and `DEVELOPMENT_CONSTITUTION.md` govern autonomous operation.

## Context loading

- Every session: root `AGENTS.md`, `agent/NOTEBOOK.md`, latest relevant checkpoint, `PROJECT_METRICS.md`, and Git state.
- Initial onboarding: read `decisions/OWNER_DECISIONS.md`, `DEVELOPMENT_CONSTITUTION.md` and `spec/01 Master specification.md` in full. `spec/02 Implementation plan.md` is the original architecture and sequence; use the updated live plan CSV; split exits into static, authorized headless, and external client/manual portions. `decisions/AUTONOMOUS_DEFAULTS.md` resolves known questions without blocking on routine owner approval.
- Use `agent/EFFICIENCY.md` for incremental source indexing and task-specific retrieval; preserve onboarding records keyed by governing file hashes and re-read changed policy. Do not assert that an agent has read documents it has not read.
- For each task: query `spec/csv/plan.csv`, `requirements.csv`, `tests.csv`, `decisions.csv`, `open_questions.csv`, and `risks.csv` by step, requirement, decision or test ID. Consult `decisions/LOG.md` for later autonomous decisions. Retrieve only relevant parts of large design files.
- Gameplay authority: master specification and Final owner decisions → requirements and decisions → `spec/03 Structure doc.md` → `spec/04 Pack design doc.md` → manifest → atlas. Higher-priority latest owner instructions and logged delegated changes override only the affected provisions. Do not silently edit historical decisions.
- Before changing mod inventory: `spec/csv/mod_manifest.csv`, `mods_excluded.csv`, `mods_reserve.csv`, relevant dependency data and `tools/dependency_audit.py`. The inherited script is preliminary; add exact-pin verification and separate CurseForge-only checks. Run isolated headless server/GameTests where applicable; never launch the client. Use the current audited manifest rather than a fixed count.
- Mechanics: search `spec/csv/design_items.csv`, `spec_tables.csv`, `custom_content.csv`, `config_changes.csv` and corresponding design sections.
- Cross-mod research on demand: `spec/csv/atlas_mods.csv`, `atlas_connections.csv`, `atlas_dependencies.csv`, `atlas_system_members.csv`, `gaps.csv`, `mod_changes.csv`, `glossary.csv`. Do not ingest all rows every session.
- `spec/README.md` retains the original handoff with a supersession notice and describes the original paths/Excel files; the curated CSV exports are present here, the redundant workbooks and historical review are not. Retrieve original archive only if workbook-specific metadata is needed.

For mod-specific research, `research/mod-index.jsonl` consolidates source rows and relationships. Use `python tools/agent/mod_index.py find "MOD NAME" --summary` for concise matches, then query the exact record ID for full evidence. `research/mod-index-unresolved.jsonl` lists references that could not be joined safely; `research/mod-index.sources.json` records source hashes and data gaps. The index is historical research, not an approved mod lockfile.

## Task packet and evidence

Use requirement IDs, explicit scope, relevant sources, file ownership, decisions, test plan and timeout budget. Update the single requirements ledger in `spec/csv/requirements.csv`. Record test evidence in `evidence/`, material decisions in `decisions/LOG.md`, and continuation state in `agent/NOTEBOOK.md` plus journal checkpoints. All file paths inside the project root. Verify Git push and package status; do not mark runtime gates passed without the applicable headless or external client/manual evidence. See the constitution for full release workflow, model selection and decision authority.
