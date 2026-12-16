# Research artifact fetch

`tools/agent/research_fetch.py` obtains one independently identified candidate from an explicit HTTPS URL and checks it against an operator-supplied SHA-256. It never selects versions, discovers URLs, installs or executes JARs, creates a pack lock, or asserts compatibility. Verify the project identity, exact version, provider permission, artifact URL and digest from an authoritative upstream source before using it. The original CSV source lists, artifact catalog, acquisition backlog and valid rights-hold policy must be present: the fetcher checks held IDs and known SHA-256 aliases before network or candidate-cache access. If a provider helper obtains bytes to discover SHA-256, it must independently enforce the hold before that earlier download; a provider SHA-512 match to a known held artifact is a useful pre-download check, not a complete identity guarantee. Source terms and rights still apply; do not bypass denied, private, or rate-limited downloads. A checksum only detects mismatched bytes against the supplied digest, not whether that digest or provider has been authenticated.

Write a UTF-8 JSON specification inside the project, for example `.tmp/research-fetch/example.json`:

```json
{"record_id":"manifest:000096","name":"FTB Quests","version":"2101.1.33","url":"https://maven.ftb.dev/releases/dev/ftb/mods/ftb-quests-neoforge/2101.1.33/ftb-quests-neoforge-2101.1.33.jar","sha256":"e2e87e3ff029c09412f5e6484eff96a14c9ad6e026bc8872dff2a9fbef11ec9f","checksum_source":"https://maven.ftb.dev/releases/dev/ftb/mods/ftb-quests-neoforge/2101.1.33/ftb-quests-neoforge-2101.1.33.jar.sha256","scope":"FTB Maven exact-version candidate; cross-provider byte identity unverified"}
```

Then run `python tools/agent/research_fetch.py --input .tmp/research-fetch/example.json` with a finite shell/process-tree timeout. The command validates the record ID and exact name against the original CSV source list; limits file size, connection waits and download duration; checks SHA-256 and ZIP structure; and atomically caches the file and provenance receipt beneath ignored `.cache/mod-research/artifacts/`. Re-running a valid cached candidate verifies and reuses it. A corrupt existing file is not replaced. The tool will not count research attempts or mark failures. Independently verify the intended source, exact version and applicable permissions before use. The artifact cache is for isolated research, including excluded-list candidates; it is never a pack installation, and binaries are not committed.

The receipt preserves the supplied source and checksum-source URLs and explicitly states that the tool did not independently authenticate the checksum source. Use the retained download lookup to locate the resulting file and receipt. Test with `python -m unittest discover -s tests/research_fetch -v`.

Some legacy catalog-ingest tools depend on the removed analysis index. For compact lookup use `python tools/agent/mod_downloads.py search NAME` or `detail RECORD_ID`; the existing receipts and catalog remain download provenance, not a pack lock.

The default compressed download limit is 128 MiB. For an independently identified larger candidate, `--max-bytes` permits an explicit limit up to 512 MiB; archive inspection limits still apply. Do not raise the limit merely to suppress an inspection error.
