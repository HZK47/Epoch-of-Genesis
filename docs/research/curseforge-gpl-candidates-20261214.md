# Four source-less excluded-list candidate JARs

These are matching-name research candidates, not established owner-selected identities, installations, changes to the excluded list or redistribution grants. The original entries have no direct source URL. The official CurseForge exact-file pages identify NeoForge 1.21.1 and the listed provider project license labels. The official API download routes redirected to the exact listed CurseForge CDN paths with the sizes shown. Each archive was downloaded twice, SHA-256 calculated locally and matched between downloads, checked against the current rights hold, then bounded-audited without executing code. No provider-published checksum was obtained; two matching local downloads are not independent upstream checksum authentication.

| Excluded record | Official exact file | Size | Local SHA-256 | Provider project license label |
| --- | --- | ---: | --- | --- |
| Alchemistry | [1.21.1-2.4.5, file 8234610](https://www.curseforge.com/minecraft/mc-mods/alchemistry/files/8234610) | 3,724,994 | 63c8c4257521ece15a73c2825fedb0bb1f2855fb16853061a48374d335bf1c60 | GPLv2 |
| Colony Autopilot | [1.4, file 9804091](https://www.curseforge.com/minecraft/mc-mods/colonyautopilot/files/9804091) | 1,077,140 | e3869ba248a24aa125169643fbd38beb8a63c2230b0214570f18d155eb476826 | GPLv3 |
| Colonies at War | [0.4.3 beta, file 10291036](https://www.curseforge.com/minecraft/mc-mods/colonies-at-war-walls-and-warfare-for-minecolonies/files/10291036) | 1,444,176 | bc15cbda56dad49e49efd27b8ff3e8cde3baead0be4051845ad07aa7c3eafc21 | GPLv3 |
| All The Arcanist Gear | [21.3.2, file 6928639](https://www.curseforge.com/minecraft/mc-mods/all-the-arcanist-gear/files/6928639) | 375,904 | 4f04704305fcfd8f5c6d92b6ed1f5912a078c77a9442c3c0e224a24b352ddf3b | LGPLv3 |

Alchemistry's JAR metadata states LGPLv2.1, unlike the provider project GPLv2 label. Both labels require exact-release and asset review; this observation is not a legal conclusion. Its declared required dependencies include ChemLib [2.1.5,) and AlchemyLib [1.1.6,). Colony Autopilot declares MineColonies [1.1.1403,) and its release notes warn that its persistent growth-plan configuration can remain stale after an update. Colonies at War declares MineColonies [1.1.1300,1.2) and Structurize [1.0.800,); its 0.4.3 publisher notes claim workers automatically learn wall recipes, in contrast to reported 0.4.2 behavior. All The Arcanist Gear declares Ars Nouveau [5.0.0,) and Curios [1.21-9.0.0,); its bounded outer audit lists one uninspected nested archive. These declarations and publisher statements do not establish dependency resolution, migration safety or runtime compatibility.

The full compact metadata, exact URLs and local hashes are linked in inspections/curseforge-gpl-candidates-20261214.jsonl. Caches and JARs remain ignored project-local files. Check the same cache with:

    python tools/agent/run_bounded.py --seconds 60 -- python tools/agent/curseforge_gpl_candidates.py check
    python tools/agent/run_bounded.py --seconds 60 -- python -m unittest discover -s tests/agent -p test_curseforge_gpl_candidates.py -q

The helper refuses redirects from the exact CDN URL, enforces fixed file identities and sizes, checks holds before inspection and hashes, and records the local-checksum limitation explicitly. A missing upstream checksum, matching-name identity ambiguity, exact asset terms, uninspected nested contents, eventual selection and runtime behavior remain unresolved.
