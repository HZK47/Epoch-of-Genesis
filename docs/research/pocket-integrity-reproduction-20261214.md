# Pocket Storage overflow evidence

Creator issue 40, reported against 1.2.4+1.21.1-b40, contains an explicit maintainer statement that deleting overflow is intended: https://github.com/Flanks255/pocketstorage/issues/40#issuecomment-3156223708

The creator release tag v1.2.5.2 points at e9e9ea1dbd5fd5ba14c34e235a4c2862ecf2c48f. Its source shows distinct behavior between pickup and slotless chest transfer. The SHA-256-pinned release asset was also inspected without running mod code; that establishes instructions for this candidate, not runtime behavior or release-to-source build equivalence. The candidate is not confirmed as the chosen mod/version.

From a fresh PowerShell in the project root, first review the rights-hold policy and confirm that the record ID and SHA-256 remain allowed. Verify the artifact SHA-256 using the project audit tool, then run:

    python tools/agent/run_bounded.py --seconds 30 -- javap -c -p -classpath .cache/mod-research/artifacts/manifest-000970--4c6e052210d74cf6a7b50ad556233d86e4af5e52f0c5f50b19d96d82c70c8303.jar com.flanks255.pocketstorage.inventory.PSUItemHandler com.flanks255.pocketstorage.inventory.PSUSlot com.flanks255.pocketstorage.items.PocketStorageUnit

The bounded runner records stdout in its printed log path. Inspect insertItem, incrementCount(int,int), and lambda$pickupEvent$0. On the matching pickup branch, note the discarded return, pickup count set to zero and FALSE pickup flag; on the valid matching slot, note the count cap and EMPTY return. Other handlers and mod interactions remain untested.

Before gameplay, separately test a disposable world with exact selected versions: fill the relevant stored item to capacity, try pickup and non-pickup transfers at cap and one below, track source plus stored plus player inventory counts, and repeat for component-bearing items, partial stacks, save/reload, client/server and automation. Record configuration, mod versions, reproduction and logs. This is a future test plan, not a claim of completed runtime testing.
