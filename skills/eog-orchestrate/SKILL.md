---
name: eog-orchestrate
description: Select ready work, coordinate independent subagents, assign model effort, and avoid overlapping file edits.
---

# eog-orchestrate

Run `python tools/agent/tasks.py --limit 5`. It reports dependency-ready candidates, not proof of readiness; check nonnumeric prerequisites and owner policy. Use task_state.json only for actual step status and evidence; requirements.csv remains the requirement authority. Pick one coherent task or a few independent tasks. Prefer fast models for inventory, parsing and narrow edits; capable coding models for implementation; stronger models for architecture, ambiguity and adversarial reviews. At most three concurrent workers initially. Delegate with precise file ownership, requirement IDs, output contract and finite test budget. Use the tool's supported subagents, not fake parallelism; do not launch external paid agents or modify machine-wide settings. Lead controls shared files, integration, Git and release. Merge only reviewed work. Sequential fallback is valid.
