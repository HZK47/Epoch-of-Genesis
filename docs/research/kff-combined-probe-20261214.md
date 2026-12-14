# Kotlin for Forge combined-player candidate

The official Modrinth `5.13.0` all-in-one candidate has SHA-256 `1aa52c3e992d8ee4d1b9e9bdb0c62bf7ad03845195136d63f312ade6f30809de`. It is an unselected 15-entry FML LIBRARY wrapper with 11 declared nested components and no outer NeoForge mod TOML. The three creator modules were audited without extraction or code execution; their exact digests, metadata and constant-pool counts are recorded in `docs/research/inspections/kff-combined-static-evidence-20261214.json`. Eight other nested libraries were not inspected by this probe.

From the project root, after obtaining the candidate in the canonical project cache and reviewing current rights restrictions, reproduce the evidence using a finite process-tree limit:

    python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/kff_combined_probe.py --check

The command checks current rights-held IDs and known SHA aliases before reading outer and nested archive contents, verifies the pinned SHA-256 values, validates archive paths and size bounds, and parses bounded class constant pools. A mismatch, held hash, malformed archive, or exceeded limit fails the command. Test its rights, hash and bounds behavior without the downloaded JAR:

    python tools/agent/run_bounded.py --seconds 90 -- python -m unittest discover -s tests/agent -p test_kff_combined_probe.py -q

Declared metadata, provider version labels and constant-pool references do not establish loader discovery, cross-provider byte equivalence, selection or runtime compatibility. The candidate remains in packaging review rather than being catalogued as an ordinary outer mod.
