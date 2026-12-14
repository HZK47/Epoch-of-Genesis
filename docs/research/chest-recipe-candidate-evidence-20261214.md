# Candidate chest recipe collision

The original manifest and reserve lists are unchanged. None of the JARs below is a selected pack version. These observations describe the precise static candidate data, not a runtime outcome.

| Candidate and record | SHA-256 | Observed data/minecraft/recipe/chest.json |
| --- | --- | --- |
| Carved Wood 1.9.8-B-NeoForge-1.21.1, manifest:000227 | 7a840c11dfe7e7819b8a8182000186d95f054c950ce72c829eee6cb2cfc831f2 | Eight minecraft:planks, shaped; inverted carved_wood:config condition for wooden_chests. |
| More Chests Variants 1.5.15+1.21.1-Neo, manifest:000282 | a792db39f3baf8b042b71218600108044299d826c70b8cb531aec5fab820f4b1 | Shapeless conversion from #lieonstudios:chests/normal to a vanilla chest. Its normal item tag contains lolmcv:oak_chest, and a separate recipe uses eight oak planks to make that variant. |
| Woodworks 4.0.2, manifest:000323 | 1bb01fa096c82ce20fc841e658f6e1778d88785a84bd6a28c2733f589b1b83f3 | Eight minecraft:planks, shaped; inverted woodworks:config condition for wooden_chests. |
| TerraFirmaCraft 4.2.16, reserve:000157 | 6ba2f29803a27cb8c10811f4cb6870ad8af7261898b0601dbdf1ba2d63b7ac44 | Contains neoforge:false condition. This remains a reserve entry, not an installation proposal. |

The paths and bytes were checked using python tools/agent/chest_recipe_probe.py --check: the probe enforces the current rights hold, candidate identities, artifact hashes, local cache containment, unique named ZIP entries and size bounds. It reads resource data without loading mod code. The same-path recipes differ; the actual winning resource, conditional evaluation, other datapacks and version selections are not established.

In [issue #54](https://github.com/lieonlion/More-Chest-Variants/issues/54), a player reported missing vanilla chest crafting, slow breaking and inaccessible chests on Create trains using MCV 1.5.14, NeoForge 21.1.215 and 150+ mods. The [exact 1.5.15 release notes](https://modrinth.com/mod/more-chest-variants-lieonlion/version/LS1lV2L7) claim an implementation fix for lieonstudios tags and cite #54. Neither the older report nor the release note proves behavior of the unselected candidate alongside EoG's other mods.

After selecting exact authorized artifacts and config, test both chest and trapped-chest crafting, effective tag contents, recipe-viewer transfers, container extraction and chest interaction on a Create train; account for effective resource priorities, each mod's configuration and other datapacks. Server-side and client-specific checks must be recorded separately. No gameplay tests were run here.
