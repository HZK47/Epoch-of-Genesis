# Excluded candidate dependency comparison

This bounded, static screen joins 123 exact excluded-list candidate receipts against the current non-held catalog and the pinned development baseline. It calls the acquisition validator first and again after comparison, checking current rights policy, local SHA-256 and SHA-512, provenance receipts and stored audit digests. The catalog and exclusions are unchanged.

Of 123 receipts, 122 have parseable outer NeoForge mod and dependency declarations. One candidate's general outer audit is unavailable because an archive member exceeds the guard; no exception is introduced here. The report contains 383 pairwise candidate observations and 213 baseline observations. Existing numeric range logic produces 226 unobserved-candidate leads, 75 unknown dependency types (including legacy mandatory declarations), 51 unknown ranges, two outside-range-if-present leads, one declared-incompatible-if-present lead, and one duplicate-ID-if-both-selected lead. These are counts of observations, not selected mods or confirmed defects.

Version qualifiers, nested JARs, candidate alternatives, aliasing, selected sides, actual loader discovery, ordering and runtime compatibility remain unresolved. The baseline fallback is only the existing pinned model documented by artifact_baseline.py; it is not a runtime test. Held records and known held hashes are filtered.

From an activated project shell with the matching private cache, reproduce the screen and per-record batch with:

    python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/excluded_mit_compatibility.py --input-root C:/EoG --observed-at 2026-12-14T15:18:48Z --check

No third-party JAR is committed, installed, selected, or executed by this screen.
