# Client renderer candidate declarations

The following are exact, unselected research candidates from the original manifest. The original list remains unchanged.

- Better Block Entities 1.3.4+mc1.21.1, SHA-256 24b12daf8cb88b403670976542a029414f68cc4039be0d60f77430c9a8c471d2, mod ID betterblockentities. Its NeoForge metadata declares betterbeds and vanillin incompatible on CLIENT, each with range [0,). It also declares enhancedblockentities incompatible; that ID is outside this specific three-candidate comparison.
- Better Beds 1.4.0-neoforge, SHA-256 b588132ad68c9a2d22b68724dd8ea252449aaa42c159a194c122ea4c4714970e, declares mod ID betterbeds and mod version 1.4.0.
- Vanillin 1.1.3, SHA-256 4ea3fa9e7c33abaf9dc135e88b4c07992c6e8f03d61c828b2c6cdfa6be32957c, declares mod ID vanillin and mod version 1.1.3. This is Flywheel's [Vanillin mod](https://modrinth.com/mod/flw-vanillin), not the unrelated same-named resource pack.

The two exact target versions are within the numeric interval [0,), so these declarations are direct conditional client-side conflict leads if the corresponding candidates are selected together. This is not a demonstrated pack launch, selected version, client behavior or proof of a safe configuration. Do not bypass the metadata declarations or remove a listed mod based on this static observation.

The [Better Block Entities exact release](https://modrinth.com/mod/better-block-entities/version/JgYqDEaQ) identifies NeoForge 1.21.1 and a Sodium version set in its release heading; this is separately tracked as CW-157. The current [Flywheel Vanillin project description](https://modrinth.com/mod/flw-vanillin) describes instanced rendering, a set of supported block entities, and a Flywheel 1.0 shader compatibility caveat. Project descriptions may change and do not establish the exact artifact's behavior in this pack.

Reproduce with python tools/agent/run_bounded.py --seconds 60 -- python tools/agent/renderer_incompatibility_probe.py --check using the matching local cache. The script checks the current rights policy, exact hashes, cache containment, unique bounded NeoForge metadata and each declared ID/version. It executes neither mods nor Minecraft. After exact artifact selection, review loader-side applicability, validate alternatives without changing owner decisions, and separately obtain authorized client rendering and shader test evidence.
