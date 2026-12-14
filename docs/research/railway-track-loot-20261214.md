# Railway compatibility-track loot-table investigation

Scope: unselected unofficial Steam 'n' Rails NeoForge 0.3.0-beta.2 candidate, SHA-256 `64b74ddad661deae1cfe7e8334cfa3d39bb8ef7b761f83595ba0476c4a9bb1d5`, and attributed external reports. No mod classes or Minecraft were executed.

- [Upstream issue 302](https://github.com/Porters-of-Railways/Railway-1.21.1/issues/302) reports unknown registry items in loot tables on 0.2.0. A later participant attributes similar errors on 0.2.1 and 0.3.0-beta.2 to incorrect root condition keys and reports a datapack override experiment on 0.2.1. These are reports, not EOG runtime tests.
- [PR 339](https://github.com/Porters-of-Railways/Railway-1.21.1/pull/339) discusses 66 tables whose multi-token mod IDs were not matched. A subsequent comment says changing that matching alone leaves the condition key issue. The PR is closed; do not equate closure with a tested fix in this candidate.
- The project's rights-checked, hash-pinned static probe identifies 330 outer track loot JSON files. It finds 210 with root `conditions` arrays using `condition: neoforge:mod_loaded`, and none with root `neoforge:conditions`. Of 120 without root `conditions`, 66 have the reported `blue_skies`, `natures_spirit`, or `create_dd` prefixes. The other 54 include ordinary vanilla tracks; absence of a root condition is not itself proof of an error.
- The [NeoForge 1.21.1 documentation](https://docs.neoforged.net/docs/1.21.1/resources/server/conditions/) documents root `neoforge:conditions` with `type: neoforge:mod_loaded`, and says a failing loot-table data condition yields an empty table. It also documents `neoforge:item_exists`. Static shape comparison cannot establish codec results, registered items, actual selected mods, resource precedence or loss of drops.
- The archive remains outside the normal catalog because its two model paths case-collide. This probe permits only that exact named pair after confirming equal pinned content hashes, reads ZIP members by identity, and does not change the general audit policy or authorize selection.

After activating the project environment, reproduce using:

```powershell
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/railway_track_loot_probe.py --input-root C:/EoG --check
python tools/agent/run_bounded.py --seconds 45 -- python -m unittest discover -s tests/agent -p test_railway_track_loot_probe.py -v
```

With selected versions and later runtime authorization, compare absent and present optional mod configurations, inspect loot reload diagnostics and effective resources, and test track drops on disposable data. Validate any override independently; do not assume a particular correction from a source report.
