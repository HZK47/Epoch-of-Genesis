# Simple Backups and Biomancy recovery: static candidate investigation

Both versions below are unselected research candidates, not the chosen pack versions.

* Simple Backups 1.21-4.0.30, SHA-256 `0c322781b3c559f7d2c62ac87eb9d7ce459f3f3b5ab771a8794d009b42c729ec`, has a visitFile branch that skips a path ending `biomancy.spatial.db`.
* Biomancy Reforged 2.9.11.2, SHA-256 `22b43944ded8bf13fed902e4a3cca6c2bd50bc3c175648ba2899444a4440e81a`, resolves that filename in the overworld data storage and opens the database. Its disassembly also shows an overworld save handler calling backupDB, which submits an asynchronous database backup task; the database code contains backup and recovery routines. These are mitigation paths, not proof of a successful or timely backup.

[Biomancy issue 175](https://github.com/Elenterius/Biomancy/issues/175) concerns original Biomancy 2.8.19.0 on Forge 1.20.1. Its owner explains the locked database and describes a save-event backup as a mitigation. [Simple Backups 4.0.21's release notes](https://modrinth.com/mod/simple-backups/version/6JQL4qSR) document the hard-coded skip; the exact later candidate's static branch is independently checked here. Do not infer that the excluded live file means the compensating backup is missing or that the world is unrecoverable. The creator's [Simple Backups issue 69](https://github.com/ChaoticTrials/SimpleBackups/issues/69) reports incremental backup rotation data loss, closed as duplicate; its maintainer discusses an experimental mitigation for 1.21.1. Applicability and selected configuration for our candidate are unknown.

Reproduce from an activated project shell, with both rights-cleared cached candidates present:

```powershell
python tools/agent/run_bounded.py --seconds 45 -- python tools/agent/simple_backups_biomancy_probe.py --input-root C:/EoG --check
python tools/agent/run_bounded.py --seconds 30 -- python -m unittest discover -s tests/agent -p test_simple_backups_biomancy_probe.py
```

Before relying on backups, independently validate on an isolated test world: whether the database snapshot completes before archive capture, is included under the actual ignore and incremental settings, and can restore Biomancy data; also test rotation across unchanged chunks. Record exact versions, settings, file inventories and results. These tests were not run; no mod or Minecraft code was launched in this investigation.
