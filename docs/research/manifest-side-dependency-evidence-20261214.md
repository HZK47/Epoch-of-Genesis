# Manifest side labels and candidate dependencies

The original manifest assigns a side to each entry. The existing candidate dependency comparison records dependency sides but does not compare them to those original labels. This report compares exact unselected outer NeoForge candidate metadata with the original side labels, using record IDs rather than name similarity. It does not modify any source lists or select artifacts.

The report identifies six conditional client-side gaps if an exporter uses those labels as strict file-placement rules and the listed exact candidates are chosen:

| Source candidate, listed side | Required target ID | Target entry, listed side |
| --- | --- | --- |
| Quark, Both | biolith | Biolith, Server only |
| Hybrid Aquatic, Both | lithostitched | Lithostitched, Server only |
| Repurposed Structures - Farmer's Delight Compat, Both | repurposed_structures | Repurposed Structures - Neoforge/Forge, Server only |
| Repurposed Structures - Friends and Foes Compat, Both | repurposed_structures | Repurposed Structures - Neoforge/Forge, Server only |
| Oh The Biomes We've Gone, Both | ohthetreesyoullgrow | Oh The Trees You'll Grow, Server only |
| Regions Unexplored, Both | lithostitched | Lithostitched, Server only |

For each row, the source's declared required dependency applies to BOTH sides, while the target's original manifest label is Server only. Exact source and target hashes, version ranges and URLs are in manifest-side-dependency-leads.jsonl. Ten distinct locally cached JARs were rights-checked, SHA-256 verified and their bounded NeoForge metadata re-read to confirm all six source declarations and target mod IDs. The report itself recomputes from the catalog and original manifest; it does not rehash cached JARs.

These are review leads, not proven missing dependencies or startup failures. Final candidate choices, provider aliases, embedded JARs, launcher dependency handling, effective export configuration and actual runtime are unknown. The original side label may itself need verification. Do not change a mod list based solely on this report. With an approved exact artifact set, verify each distribution's dependency closure and both client and dedicated-server handling.

The report filters current held records and hash aliases, unowned dependency tables, unsupported side labels and legacy mandatory declarations; optional, discouraged and incompatible declarations are outside this required-dependency screen. The coverage row records remaining gaps and does not claim that all dependencies are resolved. The user-facing [NeoForge mod file documentation](https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/) describes dependency types and sides.

Reproduce from this worktree or the project root:

    python tools/agent/run_bounded.py --seconds 60 -- python tools/agent/manifest_side_dependency.py --input-root C:/EoG --check
    python tools/agent/run_bounded.py --seconds 60 -- python -m unittest discover -s tests/agent -p test_manifest_side_dependency.py -q

No mod or Minecraft code was run.
