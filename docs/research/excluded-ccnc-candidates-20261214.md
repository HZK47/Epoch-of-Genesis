# Ten excluded-list noncommercial candidate JARs

These are exact, unselected NeoForge 1.21.1 research candidates; their original exclusion decisions remain unchanged. The official Modrinth version API supplied project/version identity, primary JAR URL, size and SHA-512. Each download matched that SHA-512 and a local SHA-256 was calculated before a bounded static outer audit. All ten outer audits completed without reported errors or class-count skips. No JAR was executed, installed, redistributed or committed. Provider project labels do not settle exact-release or third-party asset rights.

| Record | Candidate | Version | SHA-256 | Provider project license | JAR metadata label |
| --- | --- | --- | --- | --- | --- |
| excluded:000216 | Gamingbarn's Guns | V1.23-mod | 25b2b85448ba06464350f068c5ccc335aa6ae50e07dbc1bd87ca238676dda2cf | CC-BY-NC-ND-4.0 | CC-BY-NC-ND-4.0 |
| excluded:000241 | Modern Guns | V1.2.1-mod | 6691f0f143385f0fb464d654eeef98e1653f4d1a2a5f7b9273ffd0fb5042bba3 | CC-BY-NC-ND-4.0 | CC-BY-NC-ND-4.0 |
| excluded:000262 | Cobblemon Quests Reloaded | 2.0.2+1.8 | daf550300c211651326ac5b5e9569c9daed404e662e662d0ebf49fef4d08e91f | CC-BY-NC-4.0 | CC-BY-NC-4.0 |
| excluded:000299 | Cobblemon Poke Fusion | 3.6.1 | f70f11f86d3d4724b98de93fa5ca973456c5f9a52ad0c19b775e8e8991d14240 | CC-BY-NC-4.0 | All Rights Reserved |
| excluded:000330 | Cobblemon: Cobbled Levels | 2.1.0 | eceb20078f083bd1c34c6e2e95a80115cfc560281c859fa60c50fc9acd342d88 | CC-BY-NC-SA-4.0 | CC-BY-NC-ND-4.0 |
| excluded:000413 | [TACZ Addons] Daffa's Arsenal | 3.8.0.3_neoforge_neofix1 | e5fe6f1a15ea46764ed1a4965ff116882bef55ba1cbcc967e742bb803d81377d | CC-BY-NC-4.0 | All Rights Reserved |
| excluded:000420 | Decorative Lamps | 1.7.4 | 579b5ec287f486e3dc175c19302a5c96ec36b6f44df602b39531105258c7742f | CC-BY-NC-ND-4.0 | not established |
| excluded:000421 | Legends & Myths (Cobblemon) | 3+mod | 345d1e6c4a11adc962d6f9c8c48a2ea248b05a890835422b6eb09faadaa0f289 | CC-BY-NC-4.0 | MPL-2.0 |
| excluded:000440 | Advancement Plaques | 1.6.8 | a24674330b8de59a02e0ebe4dd81fcff15d90e8c1cdcc32980d73c1cab050933 | CC-BY-NC-ND-4.0 | CC BY-NC-ND 4.0 |
| excluded:000483 | Yuushya Townscape | 2.3.0 | c410c51e1ecdd9d3ff55eb34b84d71da761a8990ec0993a766c9ba40e8c360e8 | CC-BY-NC-SA-4.0 | MIT |

The provider project labels are CC-BY-NC, CC-BY-NC-SA or CC-BY-NC-ND; noncommercial and, where applicable, no-derivatives/share-alike terms require review for the intended use. Several exact JAR metadata labels differ, including All Rights Reserved for Cobblemon Poke Fusion and Daffa's Arsenal, and MIT for Yuushya Townscape. These discrepancies require release/asset rights review and are not legal conclusions. The two All Rights Reserved labels were observed during the recorded bounded outer audit; no further content inspection of those candidates was performed.

The outer metadata for Cobblemon Quests Reloaded lists Cobblemon [1.8.0,), FTB Quests [2101.0.0,) and Architectury [13.0.0,) as required. Its [exact 2.0.2 release notes](https://modrinth.com/mod/cobblemon-quest-reloaded/version/BR87Qlq2) claim fixes for duplicate quest-event counts; this is not runtime confirmation. Advancement Plaques metadata lists Iceberg [1.2.2,) as required and Prism / Toast Control as optional; its [project description](https://modrinth.com/mod/advancement-plaques) distinguishes Forge sound-related client/server requirements from Fabric. The exact NeoForge release metadata says client-side, so verify actual candidate-side behavior before any selection.

The full hashes, exact URLs, metadata summaries and label discrepancies are linked in docs/research/inspections/excluded-ccnc-candidates-20261214.jsonl. The audited cached archives remain project-local and ignored. Reproduce with the matching cache:

    python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/excluded_ccnc_candidates.py check
    python tools/agent/run_bounded.py --seconds 60 -- python -m unittest discover -s tests/agent -p test_excluded_ccnc_candidates.py -q

No loader resolution, nested contents, cross-mod runtime behavior, selected version, complete code review or legal distribution right is established by these checks.
