# Preserved mod downloads

The original mod lists remain in `docs/spec/csv/`. Downloaded candidate JAR files and their adjacent receipts remain under `.cache/mod-research/`. The catalog and acquisition backlog in this directory retain source identities, URLs, checksums and available provenance; `artifact-rights-hold.json` retains existing rights holds.

To fetch an explicitly identified candidate, use `python tools/agent/research_fetch.py --input PATH.json` from the project root. The input must provide `record_id`, `name`, `version`, `url`, `sha256`, `checksum_source` and `scope`. The tool checks identity against the original source list, applies rights holds, bounds the download and verifies the supplied SHA-256. It does not independently authenticate an operator-provided checksum source.

These downloads are candidates; their presence does not establish that they are the selected pack versions, compatible, or licensed for redistribution. The old README is historical and may refer to removed analysis files.

For a compact lookup, run `python tools/agent/mod_downloads.py summary --list manifest`, `python tools/agent/mod_downloads.py search "NAME"`, or `python tools/agent/mod_downloads.py detail manifest:000001`. The lookup reads original lists and local receipt/catalog metadata only; it does not open JAR contents or establish compatibility.
