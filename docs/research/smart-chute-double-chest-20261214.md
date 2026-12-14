# Mounted double-chest transfers: item-conservation risk

**Scope:** research evidence and a future regression test, not a reproduced EoG defect or a selected pack version.

The creator's [NeoForge 1.21.1 integration release 0.1.21.209](https://modrinth.com/mod/sophisticated-storage-create-integration/version/zG35SCtY) reports that exact Create Smart Chute transfers could lose double-chest items. Its [fix commit 18df3ca](https://github.com/P3pp3rF1y/SophisticatedStorageCreateIntegration/commit/18df3ca328624da2ef0ad29d0f1954417b8af215) changes the mounted-storage external item handler: for the non-main half of a double chest it selects a no-op inventory, otherwise it returns the main storage wrapper's inventory. The change is for mounted Sophisticated Storage on Create contraptions; do not generalize this report to all stationary chests.

The cached, **unselected** [integration candidate 1.21.1-0.1.25.260](https://modrinth.com/mod/sophisticated-storage-create-integration/version/5zj70a5y) has SHA-256 3619962dd70f10c60c678db7f083ffb084312cc38978a2c7c2e76d43921e7221. Rights-checked disassembly of MountedSophisticatedStorage.getExternalItemHandler() contains the same sequence of double-chest/main-half checks, no-op return, and regular main-wrapper return as the published fix. This is a code-shape observation, not proof of source ancestry, complete correctness, or successful execution. The creator lists this mod as all rights reserved. The repository's current rights hold did not match this candidate at inspection time.

For context, the cached candidate metadata declares Sophisticated Storage >=1.6.23, Create >=6.0.7, NeoForge >=21.1.229 and Minecraft [1.21.1,1.21.2). Catalog research candidates are Sophisticated Storage 1.21.1-1.6.28.2278 and Create development Maven build 6.0.10-280. These are research artifacts, not pack pins; the Create development JAR has not been shown identical to a player release. Dependency ranges alone do not establish compatibility or an actual valid installation.

**Reproduce the static check** from a fresh project-local shell, with JDK javap on PATH and the cached JAR available:

    python C:/EoG/tools/agent/run_bounded.py --seconds 60 --cwd C:/EoG/.worktrees/save-compat-e94 -- python tools/agent/smart_chute_double_chest_probe.py --input-root C:/EoG

After integration, replace the worktree cwd with the project checkout. The check enforces the current rights hold and candidate hash before and after disassembly; it does not load or execute Minecraft or mod code.

**Future disposable-world regression**, only when runtime testing is separately authorized: construct a mounted Sophisticated double chest and transfer through a Create Smart Chute in exact mode; compare both chest halves, single-chest and non-exact controls. Exercise exact thresholds around 1, 16, and 64 with full and partial stacks, including destinations with insufficient room. Account for every item in source, destination, chute, dropped entities, and returned remainders before and after transfers; repeat across contraption assembly/disassembly and world reload. Preserve the exact mod/loader versions and logs; investigate any count change before shipping. No such game or mod runtime test was run in this research.
