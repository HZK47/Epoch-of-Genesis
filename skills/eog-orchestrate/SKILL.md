---
name: eog-orchestrate
description: Select ready work, coordinate independent subagents, assign model effort, and avoid overlapping file edits.
---

# eog-orchestrate

Run `python tools/agent/tasks.py --limit 5`. Results are dependency-ready candidates, not proof of readiness; check other prerequisites and owner policy. Keep step status and evidence in `docs/agent/task_state.json`; `requirements.csv` remains the requirement authority. Decompose only work that benefits from bounded tasks, recording dependencies, affected paths, acceptance checks and expected outcomes.

Prefer deterministic tools for trivial work. For independent analysis, use the authorized NVIDIA delegate when the task fits: it cannot browse, inspect files or edit, so supply minimal relevant evidence and verify its output. For bounded file-aware read-only work, use the OpenCode delegate if available, and verify its results. Use Haiku only when Claude Code integration is crucial; use Sonnet for harder implementation, review or debugging and Opus for difficult architecture or demonstrated reasoning failures. Do not assume model availability or rank models universally.

For the current Nemotron model, cooperating-agent limits, ordered keys, 429 handling and role reasoning settings, consult `docs/agent/NVIDIA_DELEGATION.md`; the shared local caps do not establish provider quota and old or external clients can bypass them.

Delegate only independent tasks, initially at most three workers. Give each a compact objective, requirement IDs, exact file ownership, relevant evidence, acceptance checks and timeout; return concise results rather than transcripts. Use isolated project-local worktrees for concurrent writes when needed, preferring supported native isolation; do not create them for read-only work or delete unmerged changes. Use supported subagents, not simulated parallelism. Do not change machine-wide settings or launch external paid agents without explicit authorization. The lead checks returned work and controls shared files, integration, Git and release. Sequential fallback is valid.
