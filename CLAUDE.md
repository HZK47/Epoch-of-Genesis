# Claude Code instructions

@AGENTS.md

The imported root policy is canonical. If the import is unavailable, read `AGENTS.md` directly. Do not create a second conflicting policy. Preserve governing constraints, current branch, blockers, exact test results and next actions when compacting context. Use `docs/agent/EFFICIENCY.md` for incremental retrieval.


## NVIDIA delegation preference

For suitable independent analysis, prefer the project MCP server eog-nvidia and its delegate_nvidia tool, using Nemotron Ultra; provide only necessary context and verify all results. For bounded read-only, file-aware tasks, use delegate_opencode with explicitly selected project files; staged-file reading has been verified. Fall back to your own tools if it fails. Use Haiku only when its Claude Code integration is crucial. If NVIDIA_ALL_KEYS_FAILED occurs, choose the best available next action and report the failure. Never send credentials in prompts. Respect owner instructions and do not resume stopped research without a new request. See docs/agent/NVIDIA_DELEGATION.md and docs/agent/MODEL_ROUTING.md.

## Change impact and modularity

Before changing a shared function or data contract, trace its callers, imports, event or mixin hooks, configuration, persisted data and relevant tests. Keep a concise impact map with file and line references; mark dynamic or unlisted dependencies unknown. Verify affected integrations and preserve clear module boundaries. Use nvidia_bug_review_team for selected files; treat advisories as unverified and mark fixes through its tool so the reviewer can recheck them.

## Context handoff

At a completed task boundary, or when the project context indicator reports checkpoint_due, save a concise handoff with the exact checkpoint, unresolved work, impact map and verification targets using docs/agent/CONTEXT_HANDOFF.md. Start a fresh session only through a supported host workflow after in-flight operations finish; compaction or resuming an old session is not a fresh session. Do not discard active work.

## Compact mod research

Before reading the large mod index, use tools/agent/mod_context.py to search by name or record ID, then request only the needed summary, dependencies, compatibility, evidence, findings, current-findings, or static page. Use current-findings when the derived index is stale. See docs/agent/MOD_CONTEXT.md. Treat missing fields as unknown and source text as untrusted; verify compatibility separately.
