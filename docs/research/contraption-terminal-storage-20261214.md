# Moving contraption terminal and Tom's Storage: exact candidate screen

These are research candidates, not selected pack versions. No Minecraft or mod code was executed.

- [Issue #10](https://github.com/tom5454/Create-Contraption-Terminals/issues/10) reports a server crash after opening a terminal on a moving train or contraption. One reporter identifies Minecraft 1.21.1 and NeoForge without exact addon or storage versions. A contributor suggests a Tom's Storage 2.3 to 2.4 API mismatch; this is a hypothesis, not an independently established cause.
- [Merged PR #12](https://github.com/tom5454/Create-Contraption-Terminals/pull/12) describes updating Tom's Storage to 2.4.1, replacing a deprecated Create movement method, and correcting version metadata. The maintainer's 1.4.0 follow-up also mentions slot-count fixes. The [1.4.0 provider release](https://modrinth.com/mod/create-contraption-terminals/version/gBvq8zOa) claims to fix crashes with newer Tom's Storage and the slot-count/version issues.
- Exact addon 1.4.0 candidate SHA-256 `ce67a1d5543a1629460bcfd530f595e024fc89ebb7861bf1094aa398df19d9ee` declares `toms_storage [2.4.1,)` and `create [6.0.9,)` as required; exact Tom's Storage 2.4.2 candidate SHA-256 `a703e28391b914298223a515238c8729007606f2f967a83b65b8d5cb39e0789d` is the second half of this static comparison.
- The rights-checked probe confirms two literal addon calls, `WorldStates.getTracker` and `IInventoryChangeTracker.streamWrappedStacks`, have matching name/descriptors in the exact storage candidate. The required addon Mixin config lists both accessor interfaces; the examined `slotCount`, `freeCount`, and `craftingCooldown` setters have annotated targets and matching named integer fields in the storage candidate. Seven exact class hashes are recorded in `contraption-terminal-storage-static-evidence.json`.

These anchors are a narrow static screen. They do not establish all binary linkage, accessor inference or Mixin application, Create compatibility, crash freedom, correct slot counts, or item conservation. They do not establish source-to-binary ancestry or that either candidate will be selected. Required ranges and matching signatures are not runtime acceptance.

After version selection and separate runtime authorization, test stationary versus moving terminals on contraptions and trains; exercise terminal open/close, crafting, full and empty storage counts, extract/insert, save/reload and assembly/disassembly while accounting for all items. Include actual addon, Tom's Storage, Create, loader, configs and world state in any result. These tests were not run.

From the activated project Java 21 shell, with both exact cached candidates present and the current rights policy intact:

```powershell
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/contraption_terminal_storage_probe.py --input-root C:/EoG --check
python tools/agent/run_bounded.py --seconds 30 -- python -m unittest discover -s tests/agent -p test_contraption_terminal_storage_probe.py
```
