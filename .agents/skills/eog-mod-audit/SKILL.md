---
name: eog-mod-audit
description: Locate mod downloads and check their source and selection when working on a specific mod.
---

# eog-mod-audit

Use the preserved original mod lists in `docs/spec/csv/` and the download catalog and rights holds under `docs/research/`. Use `python tools/agent/mod_downloads.py search NAME` and `detail RECORD_ID` to locate the requested candidate and its receipt without loading every mod into context. Treat files as candidates, not automatically selected or compatible versions. Verify exact identity, version, permissions and applicable requirements when needed. Use `tools/agent/research_fetch.py` only for an explicitly identified, permitted download with an expected checksum. Do not recreate the removed bulk mod analyses or extract mod content unless the owner requests it.
