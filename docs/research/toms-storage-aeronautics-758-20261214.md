# Tom's Storage and Create Aeronautics item accounting

Creator issue https://github.com/tom5454/Toms-Storage/issues/758 reports duplication when a crafting terminal is included in an assembled honey-glued area. The report omits exact mod, game and loader versions. The official NeoForge 1.21/1.21.1 release `1.21-2.4.2` claims a fix for that issue and improved duplicate inventory detection: https://api.modrinth.com/v2/version/WQAMoIMC. The separate PR https://github.com/tom5454/Toms-Storage/pull/761 describes repeated counting of a shared multiblock inventory handler; displaying a repeated count is not itself proof of item duplication.

Creator commit https://github.com/tom5454/Toms-Storage/commit/27e352b95def40c14ced630a0ef20449e07809f5 bumps the 1.21.1 NeoForge source version to 2.4.2, adds a `Clearable` crafting-terminal operation, and filters inventory access entries by `HashSet.add(e.get())` before priority grouping. Source and release labels do not establish that a given JAR was built from that commit.

From an activated project shell, first check the current rights-hold policy and known hash aliases, then rehash the exact cached candidate against SHA-256 `a703e28391b914298223a515238c8729007606f2f967a83b65b8d5cb39e0789d`. Reproduce static inspection without executing the mod:

    python tools/agent/run_bounded.py --seconds 30 -- javap -p -c -classpath .cache/mod-research/artifacts/manifest-000979--a703e28391b914298223a515238c8729007606f2f967a83b65b8d5cb39e0789d.jar com.tom.storagemod.block.entity.CraftingTerminalBlockEntity com.tom.storagemod.inventory.MultiInventoryAccess

Inspect `CraftingTerminalBlockEntity.clearContent`, `MultiInventoryAccess.build`, and `lambda$build$1`. The exact candidate shows the corresponding `Clearable`/clear and HashSet/filter/`IInventoryAccess.get`/`Set.add` anchors. These observations do not prove all wrappers or Aero assembly paths behave correctly.

For a separately authorized future test, use disposable copied data and exact selected versions. Count items in terminal crafting matrix, connected inventory and player inventory before and after assembly/disassembly, chunk reload, relog and restart. Separately compare displayed counts and actual extractions for shared multiblock inventory handlers, across sides, priorities and different wrapper objects. Keep source materials and output counts distinct; no game was launched for this investigation.
