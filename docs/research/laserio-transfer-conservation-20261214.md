# LaserIO transfer conservation research

[Issue 368](https://github.com/Direwolf20-MC/LaserIO/issues/368) reports duplication when storage-mode cards and counting filters share a source with multiple import cards. The reporter lists broad version ranges including LaserIO 1.9.11, but no exact loader or modpack for the observed case. EOG has not reproduced it.

The creator's pinned 1.21.1 source commit `4d278a6351a434d343fbf70d942baeeaf2607536` declares LaserIO 1.9.11. Its `TransferResult.Result.doIt` discards the returned extraction stack, then inserts the stored planned stack, and also discards the insertion result. A mismatch between simulated and actual handler outcomes is therefore a specific conservation test lead. This does not establish full control flow, source-to-binary identity, runtime exploitability or handler behavior.

The unselected official CurseForge candidate SHA-256 `03e8537d75bc2f4ced2fc214d3409753e684d1056ee63b26db7a2b9e199ef4df` was locally computed across two official transfers; its SHA-1 matched a third-party listing, not a publisher-authenticated digest. After checking the current rights-hold policy and rehashing the exact cached JAR, reproduce static inspection from an activated project shell:

    python tools/agent/run_bounded.py --seconds 30 -- javap -c -p -classpath .cache/mod-research/artifacts/manifest-000137--03e8537d75bc2f4ced2fc214d3409753e684d1056ee63b26db7a2b9e199ef4df.jar 'com.direwolf20.laserio.util.TransferResult$Result'

In `doIt`, both actual extraction branches have discarded return values; the stored `itemStack` is passed to insertion, and both insertion branches discard their return values. Bytecode anchors alone do not prove a mismatch occurs. If authorized for future runtime testing, use disposable data and exact selected versions to count source, destination and in-flight items across shared source aliases, varying filter counts, transfer limits, card counts, exact mode, handlers, reloads and partial insertions. No Minecraft game was launched.
