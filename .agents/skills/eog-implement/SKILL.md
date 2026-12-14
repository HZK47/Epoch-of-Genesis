---
name: eog-implement
description: Implement bounded gameplay, Java, KubeJS, recipes, configs, quests and integration changes from EOG requirements.
---

# eog-implement

Find exact requirements and owner decisions through targeted search or `python tools/agent/context.py search`. Prefer existing mechanisms, small modular units and clear interfaces; isolate pure logic from loader adapters. Search existing code before adding an abstraction, and record material architecture decisions once. Do not redesign a working system without a concrete benefit.

Use English only and externalize player strings in en_us. Preserve identifiers, save compatibility and meaningful content. Put balance values in validated configuration; avoid unbounded tick work and global scans. Do not invent APIs: inspect pinned upstream source or documentation. Use focused tests first or alongside implementation when behavior or risk warrants them; reuse existing fixtures and avoid redundant tests for trivial edits.

Review the relevant diff for correctness and regression risks when requested or warranted by risk; use one reviewer by default and additional independent review only when justified. Run targeted tests and required full gates before promotion. Update the requirement ledger, evidence and notebook, then commit and push according to AGENTS.md.
