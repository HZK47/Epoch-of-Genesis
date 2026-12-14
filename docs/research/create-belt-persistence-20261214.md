# Create belt persistence verification

Issue https://github.com/Creators-of-Create/Create/issues/9882 reports item loss on Create 6.0.6, NeoForge 21.1.203 and Minecraft 1.21.1. Merged PR https://github.com/Creators-of-Create/Create/pull/9954 describes queued insertion loss and potential queued removal duplication on chunk unload. The 6.0.10 release notes claim the loss fix; a source ancestry comparison places the PR merge before the release tag.

The earlier PR diff wrote pending queues as separate NBT lists, but the 6.0.10 release-tag `BeltInventory.write` instead applies and clears pending queues before serializing `Items`. Static inspection of the exact cached, rights-allowed Maven candidate SHA-256 `192c7b0be13f523dcec9a7a2393bbc2614c3c9bd3edb1f7720a97bcd4f0b87a7` shows corresponding operation anchors; this is not proof of byte-for-byte source provenance or runtime item conservation.

From the project root, first confirm that the current rights-hold policy permits the exact record ID and SHA-256, rehash the cached JAR, and activate Java 21. Then reproduce without executing mod code:

    python tools/agent/run_bounded.py --seconds 70 -- javap -c -p -classpath .cache/mod-research/artifacts/manifest-000148--192c7b0be13f523dcec9a7a2393bbc2614c3c9bd3edb1f7720a97bcd4f0b87a7.jar com.simibubi.create.content.kinetics.belt.transport.BeltInventory

Inspect `read` and `write` in the emitted log. A future authorized test should count source, belt, target and dropped items across slow/fast transfers, full/partial inventories, unload/reload, restart and interrupted transfers on disposable data, including fan-processing progress. No game was launched.
