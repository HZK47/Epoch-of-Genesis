# Qualified baseline-range screening

`artifact-qualified-baseline-ranges.jsonl` separately screens declarations that the numeric-only baseline report marks `range_unknown`. It retains the exact unselected candidate hash, baseline lock fingerprint, range, side and dependency type. It does not modify the original report or select a pack. Counts reflect candidate declarations, not confirmed compatible or incompatible mods.

The probe uses the same isolated, pinned Maven Artifact 3.8.5 helper as the candidate-pair screen. It accepts only literal bracketed ranges; bare, placeholder and unsupported syntax remains unresolved, and Maven parse errors remain unknown. Maven qualifier ordering can differ from publisher intent and chronology. Direct Maven membership is recorded separately from the loader fallback: only the exact Minecraft 1.21.1 / NeoForge 21.1.268 lock may use the statically verified FancyModLoader 4.0.45 fallback versions `minecraft=1.21` and `neoforge=21.0.166`, and only after a direct mismatch. The probe checks the pinned loader hash, POM binding and bytecode anchors. It does not run the loader, a game or mod code. A direct or fallback range membership is not proof of loading, selection, binary compatibility or runtime.

At the `d71968d` checkpoint there were 237 unknown baseline declarations: 177 direct Maven range memberships, one direct mismatch with a modeled fallback membership, 58 unsupported inputs and one Maven parse error. The latter is an exact Rare Ice candidate's empty `[1.21.1, 1.21.1)` interval; this is a parser observation, not a demonstrated startup failure. The fallback example is an unselected reserve Ballast candidate. Five rights-held identities are excluded. Catalog changes alter these figures; use the report's coverage row and input hashes rather than treating this snapshot as current.

After catalog changes, regenerate `artifact_baseline.py --write` first. Then with Java 21 and the pinned project-local loader, Maven/POM and Commons caches restored:

```powershell
python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/artifact_qualified_baseline.py --write
python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/artifact_qualified_baseline.py --check
python tools/agent/run_bounded.py --seconds 120 -- python -m unittest discover -s tests/agent -p test_artifact_qualified_baseline.py -v
```

The probe depends on `artifact_qualified_ranges.py` and `QualifiedRangeProbe.java` from the separate candidate-pair screen. In an isolated worktree `--input-root C:\EoG` reads parent project caches only when rights policies agree. The baseline report and lock must match the current catalog. See `docs/research/loader-matrix-evidence.md` for the verified loader-version context.

Correction: the historical Rare Ice parse-error observation came from a dependency table keyed rare-ice while the candidate declares mod ID rare_ice. The previous screen did not validate table ownership; this parse error must not be presented as an effective Rare Ice dependency or a demonstrated startup failure. See CW-194 and rare-ice-owner-correction-20261214.jsonl.
