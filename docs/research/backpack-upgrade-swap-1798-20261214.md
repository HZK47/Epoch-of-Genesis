# Backpack upgrade-swap integrity evidence

The upstream report https://github.com/P3pp3rF1y/SophisticatedBackpacks/issues/1798 describes malformed inventory slots, possible duplication/loss and crashes after tank and battery upgrade swaps. Reported reproduction used Backpacks 3.26.14.2222, Core 1.5.17.2426, Minecraft 1.21.1 and NeoForge 21.1.159. The maintainer later said the latest release fixed it.

Creator commit https://github.com/P3pp3rF1y/SophisticatedBackpacks/commit/d8d7a5558ed18183a6cc082bc9c927db439063e0 bumps source 3.26.15 to 3.26.16 and moves menu synchronization before wrapper render/column updates. The official NeoForge 1.21.1 release https://modrinth.com/mod/sophisticated-backpacks/version/7V3OGECb identifies 3.26.17.2232 and explicitly claims that slot layout fix; this does not prove binary provenance or establish the earliest fixed release.

For the unselected cached candidate 3.26.27.2292 SHA-256 `3d5d0bc3912b3a340431fbee6540152a73f78d17c5e32b3f2e717e3a0d743988`, static disassembly places `BackpackContainer.syncClientInfo` before the later `RenderInfo.deserializeFrom` and `IBackpackWrapper.setColumnsTaken` calls. After reviewing current rights policy and verifying the candidate hash, reproduce from an activated project shell:

    python tools/agent/run_bounded.py --seconds 30 -- javap -c -p -classpath .cache/mod-research/artifacts/manifest-000141--3d5d0bc3912b3a340431fbee6540152a73f78d17c5e32b3f2e717e3a0d743988.jar net.p3pp3rf1y.sophisticatedbackpacks.network.SyncClientInfoPayload

Inspect `handlePayload`. Method anchors and order do not establish full control flow, source-to-binary identity, selected Core compatibility or runtime behavior. No game was launched. Future authorized testing on disposable data should use the exact selected Backpacks/Core pair, swap tank and battery upgrades in occupied and empty slots, count every item before/after, test invalid upgrade-slot access and reconnect/save/reload, and distinguish loss, duplication and crashes.
