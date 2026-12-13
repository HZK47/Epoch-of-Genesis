---
name: eog-mod-audit
description: Audit exact mod versions, dependencies, excluded mods, side flags, licensing and legal download delivery.
---

# eog-mod-audit

Retrieve only the relevant manifest/atlas/exclusion rows and requirements. Treat inherited dependency_audit.py and atlas as research, not an exact lockfile. Resolve project IDs, exact files, hashes, target loader/MC version, dependencies, side flags and rights using authoritative upstream metadata. Verify pinned artifacts, including CurseForge-only mods. Cache response data under .cache with exact request identity, fetch date and invalidation; do not cache credentials. No invented pins, scraping of protected download URLs or unauthorized redistribution. Log substitutions, preserve required functionality, develop custom replacements when necessary. Test changed dependency closure and required gates; retain provenance.
