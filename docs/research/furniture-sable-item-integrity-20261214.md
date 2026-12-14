# Furniture, Sable and item conservation — 2026-12-14

## Evidence and scope

- [Let’s Do issue 1072](https://github.com/Let-s-Do-Collection/Let-s-Do-Collection/issues/1072) reports duplication of container contents when a supporting block on a physics contraption breaks. The reporter says the minimal instance was Minecraft 1.21.1, NeoForge and Furniture 1.1.4, and suspects multiple Let’s Do containers. The report does **not** identify the Sable version. A maintainer closed it as fixed, saying the fix should apply across the mods; neither closure nor that statement proves each exact binary or interaction is fixed.
- The creator’s [Furniture 1.1.5 release](https://www.curseforge.com/minecraft/mc-mods/lets-do-furniture/files/8914991) specifically claims a wardrobe/Sable duplication fix. The [Furniture 1.1.11 version page](https://modrinth.com/mod/lets-do-furniture/version/vVtpdidG) includes that 1.1.5 claim in its cumulative changelog and claims a separate wardrobe crash fix in 1.1.11. It also says Foundation became a separately required download. This is stronger than saying no fix was documented, but it is not a verified fix for all Let’s Do containers or selected EOG builds.
- The optional researched candidate Furniture 1.1.11 is [this Modrinth JAR](https://api.modrinth.com/maven/maven/modrinth/3JQDJrYW/vVtpdidG/3JQDJrYW-vVtpdidG.jar), SHA-256 `a0fe29279052239babd54bedb1b1356123837e451fd8a34187293379863dde0b`. The optional researched Sable 2.0.6 candidate is [this creator Maven JAR](https://maven.ryanhcode.dev/releases/dev/ryanhcode/sable/sable-neoforge-1.21.1/2.0.6/sable-neoforge-1.21.1-2.0.6.jar), SHA-256 `9c199157843bf953a47dff625fc5bb41c01a90538d35ad18e6996bbcb8a617c2`. Neither candidate is established as selected, and the first report does not identify a Sable release.
- A rights-checked static read of the exact Furniture candidate shows `data/sable/tags/entity_type/destroy_with_sub_level.json` contains `furniture:chair`, and `data/sable/tags/entity_type/retain_in_sub_level.json` contains `furniture:canvas`, `furniture:chair`, `furniture:pells`. These are entity-type tags, not proof of wardrobe inventory handling; data pack merge order and runtime effects remain unknown. Reproduce using the command below with the catalog and cached candidate present. This reads archive metadata and small JSON only; no mod code is executed.
- Separately, [Sable issue 48](https://github.com/ryanhcode/sable/issues/48) remains open and describes support-dependent blocks dropping on conversion while remaining attached to a structure, reported with Create: Aeronautics. A [related assembly report](https://github.com/ryanhcode/sable/issues/381) was associated by a commenter with issue 48. These reports supply no exact tested Sable version and do not prove the wardrobe issue has the same cause or occurs in EOG.

## Static verification

From the project root in PowerShell:

```powershell
python tools/agent/run_bounded.py --seconds 30 -- python tools/agent/furniture_sable_probe.py --project-root C:\EoG
```

The bounded runner prints a log path. The probe checks the current catalog and rights-hold policy including SHA aliases, hashes the JAR before opening it, validates ZIP entries, and limits tag reads. It requires the exact candidate cached locally; it neither downloads nor distributes it. A passing inspection is not a play test.

## Conditional future test plan

Only after the owner selects exact artifacts and authorizes a disposable runtime, use a fresh instance and backed-up temporary world, record all file hashes, loader version, data packs, configuration, other moving-block mods, sides and logs. First test the cited 1.1.4 case only if its exact Sable version becomes known and the artifacts are authorized; otherwise do not claim a reproduced historical baseline. Then separately test the selected combination, with one uniquely marked stack in each tested wardrobe and other representative Let’s Do containers.

Count stack identity, components and total quantity across every container, dropped entity, player and structure before and after breaking supporting blocks, assembly and disassembly; repeat for empty and occupied containers, supporting-block positions and restart/reload. Exercise direct block break as a control, and test support-dependent vanilla attachments separately. No extra drop plus retained source is allowed; distinguish a duplicated block from duplicated contents. Capture steps and exact versions for any failure, stop before using production saves, and check item totals again after reload. Expand to selected mods and real pack settings only after minimal cases are understood. Do not add third-party fix mods or change gameplay configurations on the strength of the reports alone.
