# SPDX-labeled excluded candidate dependency screen

This extends the earlier MIT-candidate screen to the 115 subsequently acquired excluded-list candidate JARs. Their current project-level SPDX labels are not proof of exact-release or asset redistribution rights. They remain excluded and unselected; neither the catalog nor any mod list is changed.

The screen revalidates each receipt, official source identity, SHA-512 and local SHA-256 using the pinned guarded acquisition helpers, checks the current rights policy, and reads only matching bounded outer-audit metadata. It compares 114 candidates with usable NeoForge metadata against non-held catalog candidates and the locked Minecraft/NeoForge baseline. One candidate, excluded:000570, lacked usable NeoForge metadata and is explicitly skipped. The report has 359 pairwise and 183 baseline rows; 101 excluded records have at least one result and receive a linked research finding. Absence of a result does not establish compatibility.

The screen reports five candidate-pair declarations marked incompatible and one optional version-range mismatch:

- The excluded Fast Noise candidate declares antixray incompatible; an AntiXray candidate exists on the main list.
- The excluded Colorwheel candidate declares irisflw incompatible on the client; an Iris & Oculus Flywheel Compat candidate exists on the main list.
- The excluded Create: Power Grid candidate declares optional tfmg range [1.3.0,1.4.0), while the observed main-list The Factory Must Grow candidate declares 1.2.0.
- An observed Create candidate declares radium incompatible; an excluded Radium candidate exists.
- An observed Sable candidate declares scalablelux incompatible; an excluded ScalableLux candidate exists.
- A reserve Super Resolution candidate declares gpu_booster incompatible; an excluded GPUBooster candidate exists.

Exact candidate hashes, source URLs, declaration types, sides, numeric ranges and statuses are retained per row in excluded-spdx-compatibility.jsonl. These are metadata comparison leads, not proof of selected versions, actual sides, runtime failures, applicability, or instructions to change a mod-list decision. Test exact owner-approved selections and real loader behavior. A range match or an unobserved target is not a compatibility result.

The earlier generic comparator did not check whether a dependency-table key matched any mod ID declared by the source JAR. This screen deliberately filters such tables from its comparisons and records them separately: two tables in the newly screened candidates and 11 in the non-held catalog. A nonmatching key is an investigation lead, not by itself proof of faulty metadata or loader behavior. The 11 entries come from the existing bounded catalog and require exact-artifact review; held records are excluded before this filtering. Earlier generic comparison reports may still include such tables and should be reviewed rather than silently reinterpreted.

Only simple numeric NeoForge version intervals are modeled; qualifiers, nested JARs, loader side applicability, conditions, transitive resolution, final mod choices, effective configuration and runtime behavior remain unresolved. Existing local hashes and audit caches are prerequisites; no third-party JARs are committed.

Reproduce from a project checkout with the matching project-local cache and pinned helpers:

    python tools/agent/run_bounded.py --seconds 240 -- python tools/agent/excluded_spdx_compatibility.py --input-root C:/EoG --observed-at 2026-12-14T16:23:59Z --check
    python tools/agent/run_bounded.py --seconds 60 -- python -m unittest discover -s tests/agent -p test_excluded_spdx_compatibility.py -v

The screening process executes no mod code and does not launch Minecraft.
