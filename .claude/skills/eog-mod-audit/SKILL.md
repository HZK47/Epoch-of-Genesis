---
name: eog-mod-audit
description: Audit exact mod versions, dependencies, excluded mods, side flags, licensing and legal download delivery.
---

# eog-mod-audit

Retrieve only the relevant manifest/atlas/exclusion rows and requirements. Treat inherited dependency_audit.py and atlas as research, not an exact lockfile. Resolve project IDs, exact files, hashes, target loader/MC version, dependencies, side flags and rights using authoritative upstream metadata. Verify pinned artifacts, including CurseForge-only mods. Cache response data under .cache with exact request identity, fetch date and invalidation; do not cache credentials. No invented pins, scraping of protected download URLs or unauthorized redistribution. Log substitutions, preserve required functionality, develop custom replacements when necessary. Test changed dependency closure and required gates; retain provenance.

## Local research index

Use `python tools/agent/mod_index.py find "Mekanism" --limit 3 --summary` for concise matches, then query the exact record ID without `--summary` for cited evidence. Check existing attempts before investigating. The project release-cue report `docs/research/artifact-release-cues.jsonl` provides navigational leads from hash-matched provider notes; lexical matches are not verified defects or runtime evidence. Check the report against its cached inputs with `python tools/agent/release_signal_index.py --check` before relying on its currency. For the current full-mod research task, require at least ten distinct genuine negative leads before recording research failure; retries, blocked access, successful sources and a single unavailable artifact are not negative leads or a mod-level failure. Cite exact source, version, date when known and scope; do not invent unsuccessful attempts.

Before opening a candidate JAR for inspection, enforce the current artifact-rights policy, verify its exact hash and use the existing bounded archive guard. Preserve rights holds, exclusions and unselected alternatives; do not infer a selected version. Record dependencies, sides, mixins, resources, configuration, integration and compatibility risks where supported. Separate static leads, historical reports and runtime-confirmed behavior; attach reproduction conditions and limits. See `docs/research/README.md` for the existing guarded tools, source records and reports. Run `python tools/agent/mod_index.py build --check` after updating the derived index.
