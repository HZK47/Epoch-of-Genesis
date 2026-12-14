# More Enchantment Info: primary wrapper and NeoForge supplement

The existing excluded-list decision is unchanged. These are research artifacts, not selected or installed pack contents.

The [official 0.4.2 release](https://modrinth.com/mod/more-enchantment-info/version/JaJl8XSj) lists multiple supplementary JARs. The exact NeoForge 21.1 supplementary file is non-primary, 113,585 bytes, SHA-512 53f7ff1f411e2f917f36c6679f5a5c2143d5b0240a10cc415420d985a696d8ababf34eab9c3a6bbe20b225a571892b01537d21f85897a05b0df1b734158bce20, and SHA-256 c977ca9b1a6cccf7703cfc8701cd21922f2c279664a80ea585977a8facf65a5e. Its provider API identity, size, SHA-512 and loader/game release filters were verified before download. A bounded static outer audit completed with 50 classes scanned and no audit errors.

The supplementary JAR's NeoForge metadata declares mod ID more_enchantment_info 0.4.2, modLoader klf and loaderVersion [1,). It has two required Minecraft ranges, [1.20.1,) and [1.21,), and optional preloading_tricks. These are literal declarations, not proof that Kotlin for Forge, optional dependencies, declared ranges or JEI integration will resolve and work at runtime.

The separately verified primary JAR SHA-256 c01b127336ca27bf17dddbd645714cb77f2be4b1a421f41efa581ae2458e6649 is an outer wrapper with embedded JARs. Its bounded embedded NeoForge merged JAR has SHA-256 b1cb41b8cf5cb172b37cf91d406df48392b6cda5a23e9750a6b27fc20644afed and declares the same mod ID and loader. It is not byte-identical to the supplementary JAR. If this excluded mod is ever reconsidered, verify the intended distribution file and loader's nested-JAR resolution; avoid selecting both without resolving their shared mod ID. No runtime duplicate has been observed.

The provider project declares CC-BY-SA-4.0, while the supplementary and embedded metadata identify Apache License 2.0. The creator repository also contains third-party credits; labels do not establish the full exact-release/asset rights. Review those terms before distribution; no legal conclusion is drawn.

Reproduce with python tools/agent/enchantment_supplement.py check against the matching project-local cache. The verifier enforces current rights holds, exact release identity, non-primary status, source URL, SHA-512 and SHA-256, audited bytes, the bounded embedded-file hash and metadata, and marks discrepancies as errors. It does not run mod or Minecraft code.
