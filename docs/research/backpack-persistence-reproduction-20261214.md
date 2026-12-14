# Nested backpack persistence evidence

The primary creator tracker issue is https://github.com/P3pp3rF1y/SophisticatedBackpacks/issues/1750. The reporter describes loss after reload and recovery from orphaned contents UUIDs. The maintainer says the persistence problem was addressed, but pre-inserted items may still reduce loot space.

Creator source commit https://github.com/P3pp3rF1y/SophisticatedBackpacks/commit/2822eecd7b2dc177c58b2bd5a46c33d4cc9f0dfa adds a persistence-related call and a test, and increments source mod_version to 3.25.76. Modrinth version metadata https://api.modrinth.com/v2/version/9cpdQJlx identifies 1.21.1-3.25.76.2067 and claims the nested-backpack reload fix. The associated artifact was not obtained for this investigation; metadata and matching version are not proof of byte identity to source or successful runtime behavior.

The cached 3.26.27.2292 candidate (SHA-256 3d5d0bc3912b3a340431fbee6540152a73f78d17c5e32b3f2e717e3a0d743988) was rehashed and disassembled without execution. Reproduce from the project root after confirming current record ID and digest are not rights-held and verifying the candidate hash:

    python tools/agent/run_bounded.py --seconds 30 -- javap -c -p -classpath .cache/mod-research/artifacts/manifest-000141--3d5d0bc3912b3a340431fbee6540152a73f78d17c5e32b3f2e717e3a0d743988.jar net.p3pp3rf1y.sophisticatedbackpacks.upgrades.inception.InceptionInventoryHandler net.p3pp3rf1y.sophisticatedbackpacks.upgrades.inception.SubBackpacksHandler

The runner prints the log path. Compare refreshHandlerDelegate, saveInitializedSubBackpacks and lambda$saveInitializedSubBackpacks$0 to the cited commit. Instructions and named method references alone cannot prove save completion, actual branch reachability, binary provenance, compatible dependencies or successful runtime behavior.

Future authorized testing should use a disposable world and exact selected loader, Backpack and Core versions: compare counted inserted stacks and UUID persistence across first nested insertion, relog and server restart; repeat with a pending loot roll and different inventory priorities; verify loot space and check save integrity. Preserve the original world and test recovery only on copies. No game was launched.
