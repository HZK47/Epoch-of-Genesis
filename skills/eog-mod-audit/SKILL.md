---
name: eog-mod-audit
description: Audit exact mod versions, dependencies, excluded mods, side flags, licensing and legal download delivery.
---

# eog-mod-audit

Retrieve only the relevant manifest/atlas/exclusion rows and requirements. Treat inherited dependency_audit.py and atlas as research, not an exact lockfile. Resolve project IDs, exact files, hashes, target loader/MC version, dependencies, side flags and rights using authoritative upstream metadata. Verify pinned artifacts, including CurseForge-only mods. Cache response data under .cache with exact request identity, fetch date and invalidation; do not cache credentials. No invented pins, scraping of protected download URLs or unauthorized redistribution. Log substitutions, preserve required functionality, develop custom replacements when necessary. Test changed dependency closure and required gates; retain provenance.

## Local research index

Use `python tools/agent/mod_index.py find "Mekanism" --limit 3 --summary` for concise matches, then query the exact record ID without `--summary` for full cited source rows. Use `python tools/agent/mod_index.py build --check` to detect stale derived records. See `docs/research/README.md` and the unresolved-reference report. Historical source claims are not verified pins, license grants or proof of installation.
