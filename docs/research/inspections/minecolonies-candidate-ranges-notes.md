# MineColonies candidate version-range observation

The creator Maven 1.1.1445-1.21.1 snapshot candidate declares the same `minecolonies` ID as the earlier 1.1.1269 candidate; neither is selected. This report compares exact hash-pinned JAR metadata only. It does not establish an installable dependency closure, loader behavior, binary compatibility, save migration or gameplay. The snapshot is GPL3 according to its exact NeoForge metadata; redistribution and cross-provider byte identity remain separate questions.

`docs/research/minecolonies-candidate-range-evidence.json` records 13 direct checks using Maven Artifact 3.8.5 `VersionRange` and `DefaultArtifactVersion`, with old-version controls, from the declared POM dependencies of pinned NeoForge 21.1.268/FML 4.0.45. The new version satisfies the exact Trade Post and Voyager candidates' declared MineColonies ranges; the old version does not. Observed Structurize, BlockUI and Domum candidates satisfy the new MineColonies candidate's direct declared ranges in the isolated comparison. The Domum candidate declares `${file.jarVersion}` and has `Implementation-Version: 1.0.223-snapshot`; this input follows the documented NeoForge substitution rule and is not a runtime observation. Snapshot range ordering is Maven ordering, not a chronological guarantee.

The publisher SHA-256 and SHA-512 sidecars matched MineColonies 1.1.1445 bytes. The cached candidate has 24,139 ZIP entries and 2,502 outer class files; bounded audit scanned all outer classes with zero errors. All candidate JARs are kept in ignored project-local caches and are never committed. Source and checksum URLs and additional static findings are in `minecolonies-1445-research-20261214.jsonl`.

After restoring the exact candidate caches and activating Java 21, run:

```powershell
python tools/agent/minecolonies_range_probe.py --check
python -m unittest discover -s tests/agent -p test_minecolonies_range_probe.py -v
```

The probe needs the pinned Maven Artifact 3.8.5 cache, NeoForge/FML POMs and `.tools/research/commons-lang3-3.12.0.jar`. The last file may be reacquired from [Maven Central](https://repo.maven.apache.org/maven2/org/apache/commons/commons-lang3/3.12.0/commons-lang3-3.12.0.jar); verify its SHA-256 `d919d904486c037f8d193412da0c92e22a9fa24230b9d67a57855c5c31c7e94e` before use. Its upstream SHA-1 sidecar `c6842c86792ff03b9f1d1fe2aab8dc23aa6c6f0e` was checked during acquisition. The probe pins all tool inputs, refuses a rights-held candidate, validates ZIP entry paths and hashes, disables javac annotation processing, and executes no mod code.

References: [NeoForge mod metadata documentation](https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/), [creator release notes](https://github.com/ldtteam/minecolonies/releases/tag/v1.21.1-1.1.1445-snapshot), and [creator addon policy at commit d31c34d](https://github.com/ldtteam/minecolonies/blob/d31c34dce1a7d7397db862f407ac0ac6681cc99d/README.md).
