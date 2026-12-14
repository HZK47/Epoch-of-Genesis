# Mekanism Elements 3.0.16 loader and bare-version semantics

The unselected [CurseForge file 8839186](https://www.curseforge.com/minecraft/mc-mods/mekanism-elements/files/8839186) has SHA-256 `61cc939c337672e6e2b903eb99c663e52bec7295d6cd93509ed8ceb13a633b0c`. Its NeoForge TOML declares `modLoader="javafml"` and bare `loaderVersion="21.1.240"`; bare dependency strings include Minecraft `1.21.1`, Mekanism and Mekanism Generators `10.7.19.85`, and optional JEI `19.39.0.369`. Verify actual owner selection and redistribution terms separately.

[NeoForge 1.21.1 documentation](https://docs.neoforged.net/docs/1.21.1/gettingstarted/modfiles/) describes this field as a Maven range and states that javafml is version 1. Pinned FML 4.0.45 bytecode delegates the language check through `VersionSupportMatrix` to Maven `VersionRange.containsVersion`, while its built-in language version lookup reads the runtime module descriptor. JDK `ModuleFinder` interprets the locally pinned `loader-4.0.45.jar` as automatic module `fml_loader@4.0.45`; the actual NeoForge launch layer may supply a different descriptor, so this does not establish the running provider version.

A reproducible metadata-only probe uses the pinned FML matrix and Maven 3.8.5 with synthetic FML version-info stubs reporting Minecraft 1.21.1. Bare `21.1.240` has recommended version `21.1.240` and unbounded restriction `(,)`; both direct membership and the FML language matrix accept `1`, `4.0.45`, `21.1.240`, and `999`. Bounded controls `[21.1.240,)` and `[21.1.240]` reject lower values. Bare Minecraft, Mekanism and JEI literals likewise produced unbounded Maven restrictions in sampled direct checks. This is not a minimum or equality constraint. A required dependency can still fail if absent, and mod loader overrides, actual launch behavior, API compatibility and runtime remain unverified.

From `C:\EoG` with the matching project-local cache and Java 21 activated:

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/mekanism_elements_loader_probe.py --check
```

The probe verifies exact candidate/tool hashes and POM bindings, checks FML bytecode anchors, uses JDK module metadata, compiles isolated synthetic version-info stubs and calls the real FML/Maven comparison code. No mod or Minecraft code is loaded or executed. Evidence, tested versions, and limitations are in `docs/research/mekanism-elements-loader-evidence.json`.
