# Biomancy Reforged and NERB: conditional pinned-loader conflict

The unselected Biomancy Reforged 2.9.11.2 [official candidate](https://www.curseforge.com/api/v1/mods/1782601/files/9792720/download), SHA-256 `22b43944ded8bf13fed902e4a3cca6c2bd50bc3c175648ba2899444a4440e81a`, declares dependency mod ID `nerb`, type `incompatible`, side `BOTH`, and range `[0,)`. Its reason requests replacing NERB with ORB; this project does not automatically substitute either mod. The separate unselected [NERB candidate](https://api.modrinth.com/maven/maven/modrinth/bQh7xzFq/xYoXxIVs/bQh7xzFq-xYoXxIVs.jar), SHA-256 `a6678f2fb2edbc0bd7434d2dbe69710804ffbad5d6ad38edf1ec8845df0405f1`, declares mod ID `nerb` and version `0.6.2.1+1.21.1`.

The [NeoForge 21.1.268 POM](https://maven.neoforged.net/releases/net/neoforged/neoforge/21.1.268/neoforge-21.1.268.pom) binds FancyModLoader 4.0.45. The project-local loader JAR hashes to `8390398e67df23e72d85ed809685be2752c8ec545b7cbb6ad4b70fdc81e4dcd4`, matching the [official checksum](https://maven.neoforged.net/releases/net/neoforged/fancymodloader/loader/4.0.45/loader-4.0.45.jar.sha256). The isolated pinned Maven 3.8.5 check places the NERB version in `[0,)`; a `[1,)` negative control rejects it, and `999` is accepted by `[0,)` as a positive control.

The immutable [FML ModSorter source at commit 44982c69](https://github.com/neoforged/FancyModLoader/blob/44982c69cddbb01b27318dfcac0b3c707b3e94a9/loader/src/main/java/net/neoforged/fml/loading/ModSorter.java) describes side filtering, explicit dependency-removal overrides, matching `INCOMPATIBLE` declarations against discovered mod IDs and versions, construction of a loading error, and bypass of normal sorting when incompatibilities are present. The exact pinned loader JAR's bounded `javap` inspection independently finds anchors for the incompatible type, present-ID/range checks, pre-sort conflict branch and error construction including the declared reason. The browsed source commit is not independently proven to be the exact source revision of that JAR.

Accordingly, **if** these exact candidates are discovered together on the applicable side and no FML dependency-removal override excludes the declaration, the evidence supports a loader incompatibility error. This is not a launched-loader integration test, proof that either candidate is selected, a tested startup result, or evidence of in-game failure. Do not bypass the declaration or change owner selections to force a load. Resolve exact versions and the substantive conflict before choosing a remedy.

From the project root with the matching local JAR cache and JDK activated:

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/biomancy_nerb_loader_probe.py --input-root C:\EoG --check
```

The probe checks the rights policy including known aliases before opening either candidate, verifies candidate and tool hashes, parses bounded metadata, verifies the POM bindings, checks specific pinned loader bytecode anchors, and runs isolated Maven range controls. It loads no Minecraft or mod classes. Machine-readable results and limits are in `docs/research/biomancy-nerb-loader-evidence.json`.
