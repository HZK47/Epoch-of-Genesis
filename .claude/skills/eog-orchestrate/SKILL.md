---
name: eog-orchestrate
description: Select ready work, coordinate independent subagents, assign model effort, and avoid overlapping file edits.
---

# eog-orchestrate

Run `python tools/agent/tasks.py --limit 5`. Results are dependency-ready candidates, not proof of readiness; check other prerequisites and owner policy. Keep step status and evidence in `docs/agent/task_state.json`; `requirements.csv` remains the requirement authority. Decompose only work that benefits from bounded tasks, recording dependencies, affected paths, acceptance checks and expected outcomes.

Prefer an existing deterministic tool, then direct execution for trivial work. When models and agent-specific settings are available and authorized, use Haiku for bounded discovery or routine edits, Sonnet Medium for standard implementation and review, Sonnet High for difficult debugging, and Opus High for difficult architecture or demonstrated reasoning failures. Fable requires explicit authorization. Do not assume model access or route purely by output size.

Delegate only independent tasks, initially at most three workers. Give each a compact objective, requirement IDs, exact file ownership, relevant evidence, acceptance checks and timeout; return concise results rather than transcripts. Use isolated project-local worktrees for concurrent writes when needed, preferring supported native isolation; do not create them for read-only work or delete unmerged changes. Use supported subagents, not simulated parallelism. Do not change machine-wide settings or launch external paid agents without explicit authorization. The lead checks returned work and controls shared files, integration, Git and release. Sequential fallback is valid.
