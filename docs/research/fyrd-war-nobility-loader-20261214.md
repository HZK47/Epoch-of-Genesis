# Fyrd, War 'N Taxes and Nobility: exact-version static evidence

The upstream creator's [Nobility 1.2.0 release notes](https://www.curseforge.com/minecraft/mc-mods/war-n-nobility/files/9746101) identify Fyrd 1.0.1 and advise War 'N Taxes users to retain 1.1.5. The [Fyrd migration guidance](https://www.curseforge.com/minecraft/mc-mods/fyrd-n-fealty) says to remove War 'N Taxes. It claims world data carry over, but warns of settings resets, faction and ally rank resynchronization (which can remove manually added players), and changed commands and namespace. Treat those as creator claims and test on a disposable backup before any authorized migration.

| Exact candidate/reference | Declared identity | SHA-256 | Relevant declaration |
| --- | --- | --- | --- |
| Fyrd 1.0.1, reference only | `fyrdnfealty` | `8be9c4d522193ef487077cdab2277ead63ac8bd8b3b5b390c7691be8e34a659f` | `minecolonytax` incompatible, `[0,)`, both sides |
| War 'N Taxes 5.1.2, candidate | `minecolonytax` | `535f388ffe91111a09fd29338c702583155aea7fe4ba21c2cf7e7eaaf20710a2` | Version `5.1.2` |
| Nobility 1.2.1, candidate | `warnnobility` | `a1a232629ae8f8d76a9adcf8c579c6136640dee6a92b478b4cf6cfb71cdd5630` | Requires `fyrdnfealty`, both sides, `*` |
| Nobility 1.1.5, alternative reference | `warnnobility` | `8383c8ef081cc9fb35eb64dd4dbccbefa29d54601235a3c17e3983a84ad1f131` | Requires `minecolonytax`, both sides, `*` |

The creator-referenced [Fyrd 1.0.1 file](https://www.curseforge.com/minecraft/mc-mods/fyrd-n-fealty/files/9716447) was retrieved twice from its [official download endpoint](https://www.curseforge.com/api/v1/mods/1818318/files/9716447/download), with matching locally calculated SHA-256. Its SHA-1 `04ce471a3634cc12acb0918a165411eb88fdb84c` matches an [independent third-party listing](https://modpacks.ch/mods/minecraft/1818318/minecolonies-fyrd-n-fealty/versions/9716447); no publisher-authenticated SHA-256 was located. Fyrd is neither a manifest row nor an approved selection, and redistribution rights remain unresolved. The reference cache is `.cache/mod-research/reference/fyrd-1.0.1--8be9c4d522193ef487077cdab2277ead63ac8bd8b3b5b390c7691be8e34a659f.jar`; the adjacent receipt and static audit document acquisition and limits.

Pinned Maven 3.8.5 comparison confirms `5.1.2` is inside `[0,)`; its negative control `[6,)` excludes that version. Static bytecode inspection of NeoForge 21.1.268's pinned FancyModLoader 4.0.45 finds incompatible dependency checking and error generation before normal sorting. Thus, if these exact candidates are discovered together on an applicable side, without an override removing the declaration, their metadata and the pinned loader's static logic support an incompatibility loading error. The Nobility versions are alternatives; no version or dependency is selected by this finding. No loader startup, Minecraft, mod code, gameplay, or saved-world migration was performed.

Reproduce from the project root with the local reference, cataloged candidates and pinned dependencies present:

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/fyrd_war_nobility_probe.py --input-root C:\EoG --check
```

The probe rechecks artifact SHA-256 and the current rights policy before opening archives, inspects bounded metadata and pinned loader bytecode, compiles only the project's small range probe, and records deterministic results in `docs/research/fyrd-war-nobility-evidence.json`. It does not load or execute mod classes. For any proposed migration, test command and namespace consumers, saved colony data, config, ranks and permissions, economy, client/server alignment, and save/restart on a disposable copy using the eventual exact owner-selected versions.
