# Integrated Crafting: partial insertion and non-blocking jobs

The exact cached, unselected Integrated Crafting 1.8.2 candidate has SHA-256 `dcd78b7705200d14a078fc4821a7f1b07dd62d08885232c2a2acc041c5654ae3`. Its catalog metadata declares NeoForge and Minecraft requirements; it is not a selected or installed pack version.

- In [PR 232](https://github.com/CyclopsMC/IntegratedCrafting/pull/232), the maintainer describes a historical partial-storage-insertion error: the full input was returned to a fallback sink after some had already been accepted. The PR names generic drawers and barrels, not any particular mod, as a likely environment. The creator's [Minecraft 1.21.1 release notes](https://github.com/CyclopsMC/IntegratedCrafting/releases/tag/1.21.1-1.8.2) list the partial-insertion fix in 1.7.0.
- [PR 254](https://github.com/CyclopsMC/IntegratedCrafting/pull/254) describes non-blocking jobs losing tracking when simulated and real insertion differ. It records mitigations and also a remaining limitation: ingredients already accepted by a machine during a failed insertion cannot be taken back, so the job may still be short. The creator lists the changes in 1.8.1. This is the maintainer's source-level statement; no affected EoG setup or actual loss has been reproduced.
- In [issue 212](https://github.com/CyclopsMC/IntegratedCrafting/issues/212), a reporter describes repeated drops after replacing an interface with stuck items. The issue does not give the Integrated Crafting version; the release notes list a related fix in 1.4.7.
- Hash-gated disassembly of the exact 1.8.2 candidate finds that `insertIngredients` checks and adds the storage-returned value rather than the original input. In the default job insertion path, a job-buffer getter is passed into the insertion helper; a pending-entry removal result guards observer cleanup. An applicable crafting-process override can take an earlier different path. These bytecode anchors are consistent with parts of the creator's changes but do not establish source ancestry, storage contracts, complete control flow or runtime conservation.

After selecting exact versions and obtaining appropriate runtime authorization, test full, zero and partial storage acceptance with unique and stackable ingredients. Count items across job buffers, result sink, storage, target machine, dropped entities and player inventory during insertion failures, retry, cancellation, interface replacement, chunk unload and save/reload. Compare blocking and non-blocking jobs and simulate/execute disagreement; include relevant drawer and barrel implementations only if selected. Record versions, configuration and reproducible results. These tests have not been run.

Reproduce the static check from an activated project JDK shell:

```powershell
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/integrated_crafting_conservation_probe.py --input-root C:/EoG --check
python tools/agent/run_bounded.py --seconds 40 -- python -m unittest discover -s tests/agent -p test_integrated_crafting_conservation_probe.py -v
```
