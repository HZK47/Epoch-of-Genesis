# Ars creator-Maven candidates and version-range evidence

Ars Elemental `0.7.12.1.210` and StarbuncleMania `1.5.9.50` are unselected build candidates from the Maven documented by their creator; both publisher SHA-256 and SHA-512 sidecars matched their downloaded bytes. These are development-Maven files and are not established to match a separately hosted CurseForge release. Their project-list names had no source URLs, so final identity, selection and legal distribution remain unresolved.

The Elemental JAR declares a required Ars Nouveau range `[1.21.1-5.14,)`. The existing unselected Ars Nouveau candidate has `${file.jarVersion}` and a manifest `Implementation-Version` of `5.14.0`. The pinned isolated Maven 3.8.5 checker accepts that value. It also accepts synthetic `5.0.0` but rejects synthetic `1.21.1-5.13`, demonstrating that mixed version formats can make the range more permissive than a simple interpretation of its version suffix. Synthetic values are controls, not claims of available or incompatible releases. StarbuncleMania declares `[3.17.0,)`, and the same isolated checker accepts the observed `5.14.0` candidate. Neither observation establishes runtime, API compatibility or complete dependency closure.

After restoring the exact project-local candidate and tool caches and activating the pinned Java 21 toolchain, run:

```powershell
python tools/agent/run_bounded.py --seconds 120 -- python tools/agent/ars_elemental_version_probe.py --check
python tools/agent/run_bounded.py --seconds 120 -- python -m unittest discover -s tests/agent -p test_ars_elemental_version_probe.py -v
```

The probe uses the existing pinned Maven/NeoForge POM and commons-lang cache defined by `minecolonies_range_probe.py`, verifies candidate hashes and rights holds, parses metadata without loading mod classes, and disables Java annotation processing. The recorded observations and controls are in `docs/research/ars-elemental-range-evidence.json`; source URLs, checksums, audit counts and all actual attempts are in `ars-creator-maven-research-20261214.jsonl`. Reproduction from a project-local worktree may pass `--input-root C:\EoG` to use the main project's older Ars Nouveau and pinned tool caches.

Sources: [Ars Elemental creator Maven instructions](https://github.com/Alexthw46/Ars-Elemental/blob/1.21/README.md), [StarbuncleMania creator Maven instructions](https://github.com/Alexthw46/StarbuncleMania), [NeoForge mod metadata documentation](https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/).
