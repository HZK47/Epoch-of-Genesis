# Kotlin for Forge combined-player candidate

The official Modrinth `5.13.0` all-in-one candidate has SHA-256 `1aa52c3e992d8ee4d1b9e9bdb0c62bf7ad03845195136d63f312ade6f30809de`. It is an unselected 15-entry FML LIBRARY wrapper with 11 declared nested components and no outer NeoForge mod TOML. All 11 pinned direct nested components were audited without extraction or code execution; their exact digests, declared identifiers and versions, metadata, class-file versions and constant-pool counts are recorded in `docs/research/inspections/kff-combined-static-evidence-20261214.json`. The bounded scan parsed 4,707 classes: creator module base classes use Java class-file major 65, while the eight Kotlin ecosystem libraries have base majors 50 or 52 and Java 9 versioned module descriptors at major 53. The eight-way `META-INF/versions/9/module-info.class` path overlap is per-JAR descriptor metadata, not by itself a classpath conflict.

From the project root, after obtaining the candidate in the canonical project cache and reviewing current rights restrictions, reproduce the evidence using a finite process-tree limit:

    python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/kff_combined_probe.py --check

The command checks current rights-held IDs and known SHA aliases before reading outer and nested archive contents, verifies the pinned SHA-256 values, validates archive paths and size bounds, and parses bounded class constant pools. A mismatch, held hash, malformed archive, or exceeded limit fails the command. Test its rights, hash and bounds behavior without the downloaded JAR:

    python tools/agent/run_bounded.py --seconds 90 -- python -m unittest discover -s tests/agent -p test_kff_combined_probe.py -q

Declared metadata, provider version labels and constant-pool references do not establish loader discovery, cross-provider byte equivalence, selection or runtime compatibility. The candidate remains in packaging review rather than being catalogued as an ordinary outer mod.

The exact KFF wrapper declares `org.jetbrains.kotlin:kotlin-stdlib` artifact version `2.4.21` and range `[2.4.21,)`. Previously audited LDLib and DropConfirm candidates declare `2.1.20` and `2.3.20`, respectively, with lower-bound ranges. With Java 21 active, the existing pinned Maven probe can reproduce direct range membership (version, then expression):

    python tools/agent/run_bounded.py --seconds 90 -- python -c "import sys; from pathlib import Path; sys.path.insert(0, 'tools/agent'); import artifact_qualified_ranges as q; print(q.run_maven(Path.cwd(), [(0, '2.4.21', '[2.1.20,)'), (1, '2.4.21', '[2.3.20,)'), (2, '2.1.20', '[2.4.21,)'), (3, '2.3.20', '[2.4.21,)')]))"

The respective outputs are `True`, `True`, `False`, `False`. They are literal Maven comparisons only, not proof that the modpack selects any of these candidates or that the loader negotiates or links them successfully. The two serialization JAR filenames contain `1.13.0`, but their jar-in-jar metadata gives nonsemantic exact artifact versions; do not infer interoperability or translate those identifiers without evidence. Exact parent and nested digests and source links are in the research findings.
