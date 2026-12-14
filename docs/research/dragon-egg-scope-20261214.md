# More Dragon Eggs candidate scope — 2026-12-14

The EoG manifest describes “dragon eggs for each dragon type.” The [creator project](https://www.curseforge.com/minecraft/mc-mods/more-dragon-eggs) instead describes an egg on repeated dragon kills. That description does not establish integration with every modded dragon.

A rights-checked bounded `javap` inspection of the unselected official 5.0 candidate, SHA-256 `d70d9560783e2aa30945185e543c793f890c642e4268c6c2116102a26b73d6bf`, found a mixin annotation targeting Minecraft `EndDragonFight`, an injection into `setDragonKilled(EnderDragon)`, and bytecode references to the vanilla `DRAGON_EGG` block and `ServerLevel.setBlockAndUpdate`. The class `DragonEggMixin.class` has SHA-256 `bab1f3336d8cce076e489b2905c7e034f113d35b43bcaff13793ca96faf6ae8b`.

These are static anchors for the exact candidate, not proof of successful mixin application, a world mutation, exclusion of every other modded dragon, or the selected pack version. They do not by themselves prove the wider manifest role. The candidate file and receipt remain in the ignored project cache and are not distributed with the repository.

To reproduce with the exact cached candidate and project JDK in a fresh shell:

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/dragon_egg_scope_probe.py --project-root C:\EoG
```

The probe validates the candidate catalog identity, rights holds and SHA-256 before reading the archive, bounds the class and `javap` processing, and checks the file again afterward. It does not load or execute mod code. After exact versions are selected, test vanilla Ender Dragon respawns and the intended modded dragon types separately in an authorized disposable environment, accounting for configured loot, conditions and egg conservation.
