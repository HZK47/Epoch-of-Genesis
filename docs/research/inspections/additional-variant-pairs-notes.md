# Five exact provider variant pairs

The ten exact provider-published candidates in `additional-variant-research-20261214.jsonl` remain unselected. The eight ordinary NeoForge metadata candidates are eligible for the existing catalog intake after preserving their receipts and rebuilding the index; their ZIP entry counts total 2,159. The two LightLoad bootstrap candidates have 254 outer ZIP entries total and are recorded separately in `additional-variant-backlog-20261214.jsonl` for packaging and exact-release rights review. None was installed, executed or asserted to match the owner's intended file.

| Candidate | Exact static observation |
| --- | --- |
| Better F1 Reborn | Versions `5FCWwel7` and `PwZNo317` have different whole-JAR SHA-256 values, but all ten shared non-directory member hashes match. Both declare mod version 1.1, Minecraft `[1.21,1.22)`, and NeoForge `[21.0.143,)` on CLIENT. This does not prove runtime equivalence. |
| Twilight Forest - Dungeons & Villages | Two 2.0.3 files differ in 34 shared members and each has 16 unique member paths. Both declare a `twilightforest [4.6.2780,)` dependency entry. Exact selection, features and runtime remain unresolved. |
| It Takes a Pillage Continuation | The newer `Oha8grb6` includes a projectile damage-type tag listing `takesapillage:archer_snipe`; the older `m8qvxZIS` does not. Two shared client-rendering class files also differ. Tag merging and behavior are not tested. |
| LNE Wizards Add-On | The two candidates share 320 non-directory member hashes but have distinct Architectury-injected `PlatformMethods.class` paths. Their outer dependency metadata agrees. Class reachability and runtime are untested. |
| LightLoad | Both outer JARs expose a NeoForge `IModFileCandidateLocator` service and contain a named direct `META-INF/lightload/lightload-game.jar` payload, but lack outer NeoForge mod metadata. The payloads declare `lightload` versions 1.0.1fix and 1.0.1 and a NeoForge dependency. The creator's Modrinth page labels the project MIT, while each embedded payload's metadata says All Rights Reserved. Exact-release rights, locator execution, payload selection and runtime must be reviewed separately. |

`additional-variant-pairs-evidence.json` records exact candidate SHA-256 hashes, provider version IDs and URLs, member-level comparison results and bounded metadata. No complete source code or assets are reproduced. Reproduce with the exact ignored caches present:

```powershell
python tools/agent/run_bounded.py --seconds 180 -- python tools/agent/additional_variant_pairs_probe.py --check
python tools/agent/run_bounded.py --seconds 120 -- python -m unittest discover -s tests/agent -p test_additional_variant_pairs_probe.py -v
```

The comparison validates the rights-hold policy, path containment, candidate hashes, archive paths, member limits and receipts. For LightLoad, it reads metadata only from the single named direct embedded JAR; it does not execute the locator or payload. Header and byte comparisons do not establish selected resources, binary compatibility, code reachability, loader discovery, save behavior or gameplay. Project/source license labels are not conclusions about distribution rights.
