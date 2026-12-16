---
name: eog-memory
description: Resume EOG work or update its notebook, decisions and reusable technical findings after a checkpoint.
---

# eog-memory

Read the current checkpoint at the top of `docs/agent/NOTEBOOK.md` and current Git HEAD and worktree status; consult historical journal entries only when relevant; use targeted context search before repeating a prior investigation. A handoff references existing task state rather than creating a second task database.

At a tested checkpoint or session transfer, record the active task, relevant file paths, revision, verified commands and results, unresolved issues, blockers and the next 3–5 actionable tasks. Keep the notebook under roughly 120 lines and replace stale summaries, not history. Store detailed sanitized evidence in the journal and material rationale in the decision log; do not copy source files, conversation transcripts or private reasoning. Include source and dependency hashes where they determine validity. Invalidate cached conclusions when relevant inputs change, and never treat a cached success as evidence for a different revision. Update task step state only with acceptance evidence.
