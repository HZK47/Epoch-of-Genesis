# Claude Code instructions

@AGENTS.md

The imported root policy is canonical. If the import is unavailable, read `AGENTS.md` directly. Do not create a second conflicting policy. Preserve governing constraints, current branch, blockers, exact test results and next actions when compacting context. Use `docs/agent/EFFICIENCY.md` for incremental retrieval.


## Delegation

Use available project tools for appropriately scoped work and verify delegated results.

## Change impact and modularity

Before changing a shared function or data contract, trace its callers, imports, event or mixin hooks, configuration, persisted data and relevant tests. Keep a concise impact map with file and line references; mark dynamic or unlisted dependencies unknown. Verify affected integrations and preserve clear module boundaries.

## Context handoff

At a completed task boundary, or when the project context indicator reports checkpoint_due, save a concise handoff with the exact checkpoint, unresolved work, impact map and verification targets using docs/agent/CONTEXT_HANDOFF.md. Start a fresh session only through a supported host workflow after in-flight operations finish; compaction or resuming an old session is not a fresh session. Do not discard active work.

## Mod downloads

The original mod lists are under docs/spec/csv; downloaded candidates and receipts are under .cache/mod-research. Use `python tools/agent/mod_downloads.py search NAME` or `detail RECORD_ID` for compact lookup. Preserve rights holds and source/checksum provenance.
