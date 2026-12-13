# Mod research index

`mod-index.jsonl` contains one record for every row of the supplied research lists: 1,378 manifest candidates, 619 excluded-list entries and 219 reserve-list entries. These are historical research categories, not proof a mod is installed, approved, compatible or legally redistributable. Different entries with the same name remain separate. Source text is retained in full; a blank field means unknown or undocumented, not that a mod has no features or dependencies.

Each line is a JSON object with a deterministic source-list row-position ID (which can change if source rows are reordered); the complete original list row; an atlas row when an exact source-scoped name and link agree; directed outgoing and exact in-pack incoming dependency rows; every incident connection with its A/B endpoint; pack-system memberships; and uniquely matched requirement, configuration and historical-change rows. Every source row carries its original CSV path, `sha256_lf_canonical`, logical record number and inclusive physical line range. The fingerprint is SHA-256 of the original source bytes after replacing CRLF with LF, so it matches both Windows and LF checkouts. The same normalization applies to embedded newlines in quoted fields: CRLF becomes LF while other field text is preserved. The generator checks normalized parsed fields against the normalized original values. A source CSV record can span multiple physical lines.

`possible_design_mentions` adds lexical leads from the supplied design-item, specification-table and custom-content rows. It scans every field for a case-sensitive whole-name literal, only when the source-list name is unique under both exact and case-folded comparison and contains at least five alphanumeric characters. Each match includes the matched field and literal, complete original row, source hash and physical line range. A match may be a false positive and is not a verified mod association or functionality; aliases, different capitalization, collisions and other omitted matches mean absence is not evidence of no association. The original source remains authoritative.

`research_analysis` reports source-field presence, relationship counts and possible lexical-mention counts only. It does not independently verify the source's claims, invent recipes, configurations, contents, versions, licenses, APIs or runtime behavior, or establish that the descriptions are complete. Names that coincide across lists can represent different projects. Exact and case-folded name collisions are flagged without merging. An atlas link is joined within its manifest source scope; other optional ledger joins require a unique exact name across all three lists. Strings containing aliases, multiple mods or group labels are not split or guessed.

`mod-index.sources.json` contains the exact source hashes, input counts, join rules, collision groups, output coverage aggregate counts of missing links and atlas details, and the lexical-mention matching policy and counts. `mod-index-unresolved.jsonl` retains references that cannot be resolved under those rules, including external or ambiguously named dependency targets and composite ledger references. Review an unresolved record against authoritative upstream metadata before acting. Some source descriptions are abbreviated, and some entries lack provider links or descriptive metadata; the index cannot supply details absent from the evidence.

## Rebuild, verify and retrieve

```powershell
cd C:\EoG
python tools/agent/mod_index.py build --check
python tools/agent/mod_index.py find "Mekanism" --limit 3 --summary
python tools/agent/mod_index.py find "manifest:000001" --limit 1
```

`build --check` recomputes the index and reports whether its generated files match the current source CSVs. A first-time `build` creates missing outputs. If an existing generated file differs after a deliberate source change, inspect the change and use `build --force` to regenerate; it refuses to overwrite differing generated files without that option. The generator accesses no network and emits stable UTF-8 JSONL with no timestamp. `build --check` treats CRLF and LF line endings in generated JSON/JSONL files as equivalent; embedded newlines in JSON strings are escaped. Lookup returns complete records by default; `--summary` returns the record ID, name, source list and link, relationship counts, possible-mention counts and source-field presence. Lookup uses case-insensitive name-substring matching or an exact record ID and emits ASCII-escaped JSON to work on Windows consoles without losing Unicode text.

The original CSVs and governing decisions remain authoritative for this snapshot. To establish current features, exact versions and artifact hashes, dependency closure, licensing or actual compatibility, perform a separate bounded upstream audit; never infer those properties from this index alone.

## Additional sourced research

`research-findings.jsonl` is a resumable evidence overlay. The index includes `fresh_research` for every original list entry; absent overlay rows are `pending` with zero attempts, not failures. Historical source rows and their missing-field counts remain unchanged. The metadata reports real attempt and finding counts and status totals by source list. `researched` means at least one sourced finding, not that every detail is complete.

Each overlay line contains the exact source-list `record_id`, `name`, `research_list` and `source_link`, plus `status`, `attempts` and `findings`. These four identity fields must match the historical list row exactly; no same-name merging or guessed provider identity is allowed. Source-list IDs are row-position based, so deliberate source reordering requires review and reconciliation. Each actual attempt has a unique `attempt_id`, `method`, `target` (the URL or search query used), UTC ISO-8601 `observed_at`, `outcome`, and concrete `evidence`. Allowed outcomes are `success`, `not_found`, `no_information`, `irrelevant`, `blocked`, `rate_limited`, and `error`. An optional `http_status` is an integer; HTTP 401, 403, 408, 429 and 5xx responses cannot be classified as success or definitive negative. Do not count planned, skipped, duplicate or fabricated attempts.

Each finding has a `field`, concise original `summary`, HTTP(S) `source_url` without credentials, `scope` (including exact game/mod version when known), UTC `observed_at`, and the `attempt_id` of an actual successful attempt. Cite the source and preserve uncertainty; a discovery result with uncertain identity must not be presented as a verified fact about the EOG entry. Do not reproduce full third-party copyrighted descriptions.

Allowed statuses are `pending`, `in_progress`, `blocked`, `researched`, and `failed`. The `failed` status is rejected unless at least ten distinct targets (URLs or actual search queries, regardless of method label) have actual definitive-negative outcomes (`not_found`, `no_information`, or `irrelevant`) and there are no successful attempts or findings. Blocked, rate-limited, transport/server-error, repeated or inaccessible leads do not count. A temporary external blockage remains `blocked` or `in_progress`; it is never converted into ten fictitious attempts.

Prepare a batch as a project-local JSONL file, one row per original source-list identity. The merge validates every row, preserves prior attempts and findings, rejects conflicting duplicate attempt IDs, and atomically updates the overlay. A repeated identical batch is a no-op. After inspecting new evidence, rebuild the derived index:

```powershell
python tools/agent/mod_index.py research-merge --input .tmp/research-batch.jsonl
python tools/agent/mod_index.py build --check
# After reviewing the expected differences:
python tools/agent/mod_index.py build --force
python tools/agent/mod_index.py build --check
```

The merge does not access the network or independently verify the recorded observations. Researchers must actually inspect each source, comply with provider restrictions and record truthful outcomes. Test the overlay with `python -m unittest discover -s tests/mod_index -p test_research_overlay.py -v`.

## Compatibility watchlist

`compatibility-watchlist.jsonl` collects actionable cross-mod leads by category, including rendering, integration, storage behavior, API compatibility, save migration, configuration and progression. Each lead points to an existing index record and a source-cited research finding. `source_reported_unverified` means a creator statement or investigation lead, not a tested pack incompatibility; exact artifact identities, versions, configuration and runtime behavior must be checked before changes are made. Excluded entries remain excluded unless an owner decision changes them.

## Local JAR evidence

`artifact-catalog.jsonl` links separately identified candidate artifacts to original download URLs, expected SHA-256 values, source checksum URLs where known, local cache paths, and parsed dependency declarations. JARs and detailed audit reports are ignored project-local cache files, not installed mods and not committed redistribution. Cache contents can be missing on another checkout; validate the digest before reusing any file. A match to a creator-hosted candidate does not prove byte identity with a separately hosted file. License and distribution rights are independent questions.

```powershell
python tools/agent/jar_audit.py .cache/mod-research/artifacts/<candidate>.jar --source-url <official-source-url> --record-id manifest:000096
python -m unittest discover -s tests/jar_audit -v
```

The inspector reads bounded archive entries and selected Java constant-pool strings without extracting or executing code. It attempts at most 500 classes by default; use `--max-classes 10000` for a deeper scan (hard maximum 20,000). A separate 256 MiB aggregate class-byte budget and 2 MiB per-class limit still apply, and failed parses consume the class and byte budgets. Declared required, optional and discouraged dependencies, mixins, services, access transformers and resource counts are useful compatibility leads, not proof of behavior. Reports explicitly list scan caps, skipped classes and errors. Duplicate or case-colliding paths are rejected except for repeated exact `META-INF/LICENSE.txt` and `META-INF/NOTICE.txt`; their counts are reported and their ambiguous contents are not read or extracted. Other ZIP readers may handle those duplicates differently. Nested archives are not scanned by this command. Compare exact versions and configuration and perform appropriate runtime tests separately.

For a previously verified official URL and expected digest, see `FETCH.md` for the resumable project-local `research_fetch.py` command. Its operator supplies the digest; it does not discover files or independently authenticate checksum provenance.

## Declared dependency comparisons

`artifact-compatibility.jsonl` is a deterministic comparison of version ranges in the inspected JAR catalog. Generate or check it with `python tools/agent/artifact_compat.py --write` and `python tools/agent/artifact_compat.py --check`. Each row links both candidate hashes and URLs where a candidate target has been inspected. Alternatives are compared separately, and distinct candidate JARs declaring the same mod ID are flagged only as a risk if both are selected; no candidate is selected or installed. `candidate_unobserved` means the catalog has no observed candidate and never proves a dependency is missing. A pair within a declared range does not establish actual compatibility.

Only ASCII numeric simple Maven intervals and the NeoForge wildcard/default range are evaluated, and only when both candidates record NeoForge metadata provenance. Mixed or unknown loader metadata remains unknown. Qualifiers, unions, bare versions and unsupported dependency types remain unknown. Required and optional ranges apply if their target is present; incompatible and discouraged declarations have distinct outcomes. Side is reported, not evaluated. Nested JAR contents, mod selection, configuration, ordering cycles, asset collisions and runtime behavior are not resolved; investigate these separately. NeoForge's [mod file reference](https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/) and Apache Maven's [version range implementation](https://maven.apache.org/ref/3.9.9/maven-artifact/xref/org/apache/maven/artifact/versioning/VersionRange.html) describe the underlying metadata.

## Baseline and resource overlap evidence

`artifact-baseline-compatibility.jsonl` compares inspected candidate declarations against the Minecraft and NeoForge development versions in `tools/toolchain/lock.json`, with its LF-canonical SHA-256. Run `python tools/agent/artifact_baseline.py --write` after catalog or lock changes and `--check` to verify it. An out-of-range result applies only to the cited exact JAR candidate and baseline; it is not proof that a different provider's file has the same bytes or that a selected pack has failed. Unsupported version expressions, unknown loader metadata and runtime compatibility remain unresolved.

`artifact-resource-overlaps.jsonl` records identical resource paths across distinct source-list entries in the locally cached candidate JARs. Run `python tools/agent/artifact_resources.py --write` after catalog changes, then `--check` while the same hash-verified local cache is available. Missing, altered or oversized artifacts, malformed or unsupported compressed entries, aggregate catalog/index/read limits, and exhausted scan budgets are explicitly reported via `scan_incomplete`, `unavailable`, and `skipped`; `--check` on a new checkout without those ignored JARs will report that local availability changed. Exact path overlap is not itself a conflict: tags normally merge unless a higher-priority tag uses `replace`, and NeoForge data maps can merge values. The report records bounded tag/data-map replacement flags and shared data-map keys as leads; actual pack selection, resource ordering, nested JAR contents, custom mergers, conditions, removals, per-entry replacement, tag expansion and runtime behavior are not evaluated; shared data-map keys are literal only. See [NeoForge data maps](https://docs.neoforged.net/docs/1.21.1/resources/server/datamaps/) and [Minecraft tag behavior](https://minecraft.wiki/w/Tag_%28Java_Edition%29).

## Embedded JAR inventory

`artifact-nested-inventory.jsonl` inventories one level of JARs inside each locally cached, hash-verified catalog candidate. `python tools/agent/nested_jar_audit.py --write` regenerates it and `--check` verifies it against the same local cache; as with resource scans, a fresh checkout without ignored JARs cannot perform the cache-dependent check. The inventory records each parent and embedded hash, declared jar-in-jar coordinates and ranges, embedded loader metadata, bounded class constant-pool signal counts and explicit scan errors and limits. It does not extract or execute archives. Embedded archives within embedded archives are listed but not inspected, and `scan_incomplete` flags them, parse errors and exhausted budgets. Static signals do not establish reachable behavior or resolve dependency selection.

`artifact-nested-overlaps.jsonl` groups declared coordinates observed in distinct parent hashes. Different versions or matching hashes are investigation leads only: parent candidates are not a selected pack, and loader negotiation, side, ordering, transitive dependencies and runtime compatibility remain unverified. Test with `python -m unittest discover -s tests/jar_audit -v`.

`artifact-nested-compatibility.jsonl` compares NeoForge dependency declarations from both outer candidates and one-level embedded metadata against observed providers whenever at least one side is embedded. Regenerate with `python tools/agent/artifact_nested_compat.py --write`; `--check` uses the committed inventory and catalog and does not require the JAR cache. A `declared_incompatible_if_present` result is conditional on actual loader selection and side, and a range match is not proof of runtime compatibility. Only simple numeric ranges are evaluated; qualifiers and unsupported expressions remain unknown. Missing providers are not emitted and do not prove absence. The NeoForge `type` defaults to required; legacy `mandatory` values are retained as raw evidence rather than overriding that default. Check freshness of the source inventory against the cache when available.
