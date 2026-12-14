# Qualified dependency-range screening

`docs/research/artifact-qualified-ranges.jsonl` is an additional, reproducible screen of candidate pairs that the existing numeric-only `artifact-compatibility.jsonl` labels `range_unknown`. It does not mutate or replace the existing report. Each row retains the exact unselected source and target IDs, hashes, metadata URL, version expression, dependency type and side. The coverage row pins both input file hashes and the toolchain. It is incomplete whenever rights holds, unresolved forms or Maven parse errors remain.

The probe runs isolated Maven Artifact 3.8.5 `VersionRange` and `DefaultArtifactVersion` (selected by the pinned NeoForge 21.1.268 / FML 4.0.45 POMs). It does not execute mod classes. It compares bracketed expressions literally; non-bracket syntax is left unresolved rather than assigned a guessed meaning. `${file.jarVersion}` is read only from the hash-verified target JAR's `Implementation-Version` manifest attribute, matching [NeoForge mod-file documentation](https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/); a missing or invalid manifest stays unknown. Qualifier ordering follows Maven and may differ from publisher intent, semantic-version expectations or chronological release order. The result does not model loader fallback or overrides, sides actually loaded, nested JAR selection, dependency closure, actual pack selection, binary compatibility or runtime.

At the `d71968d` input checkpoint, 635 pairs were unknown in the original report. This screen made 602 direct literal Maven comparisons (562 in range, 40 outside), and left 33 unsupported-range cases unresolved; five held identities were excluded before artifact access. These are pair counts, not counts of confirmed conflicts or unique mods. The four exact Sodium addon candidates in `qualified-sodium-ranges-20261214.jsonl` each directly accept the observed Sodium 0.8.15 candidate and reject observed 0.8.12 and 0.8.13 candidates according to their declared required ranges; all are unselected, and actual compatibility is untested.

After any catalog change, regenerate the original pairwise report before this one. From the main project with its Java 21 toolchain active and the exact ignored Maven, POM and candidate caches restored:

```powershell
python tools/agent/run_bounded.py --seconds 120 -- python tools/agent/artifact_compat.py --write
python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/artifact_qualified_ranges.py --write
python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/artifact_qualified_ranges.py --check
python tools/agent/run_bounded.py --seconds 120 -- python -m unittest discover -s tests/agent -p test_artifact_qualified_ranges.py -v
```

The probe needs the pinned tool dependencies documented in `docs/research/inspections/minecolonies-candidate-ranges-notes.md`, including `.tools/research/commons-lang3-3.12.0.jar`; it verifies their hashes and relevant POM bindings before executing the isolated Java helper. For an isolated worktree, `--input-root C:\EoG` can read the parent project's verified caches, provided rights policies agree. Missing/changed inputs, invalid archive paths and stale pairwise reports are not accepted as successful comparisons.
