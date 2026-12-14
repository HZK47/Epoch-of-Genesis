# Static follow-up: Typewriter Day Counter and Resourcify

This note records evidence about exact candidate files. These files remain
unselected, and the existing rights holds, collision handling, and exclusions
remain in force. No Minecraft, loader, mod, or mod-provided code was run.

## Typewriter Day Counter (manifest:000920)

Provider version 1.2:
https://api.modrinth.com/maven/maven/modrinth/j6YEKDZd/aGfAC8xt/j6YEKDZd-aGfAC8xt.jar

SHA-256: `a66a3e25d4f9029eb4d9c044bba5718e0aa1b35269e7ece308f509143385150e`.
The exact candidate passed the existing strict ZIP entry validation. It has
legacy `META-INF/mods.toml` declaring `lowcodefml`, but no
`META-INF/neoforge.mods.toml`, no `META-INF/MANIFEST.MF`, and no class files.

The pinned FML 4.0.45 binary SHA-256 is
`8390398e67df23e72d85ed809685be2752c8ec545b7cbb6ad4b70fdc81e4dcd4`.
Its source SHA-256 is
`232db58b2b6ac1bf3834e659fb156e8943b42cc2bc18ff8201ffb404d559c952`.
The built-in `JarModsDotTomlModFileReader` checks the NeoForge TOML or
a manifest mod type; its `NestedLibraryModReader` requires a parent.
Both readers are named in the binary's `IModFileReader` service file.
Its `ModsFolderLocator` passes default discovery attributes. The
pinned SecureJarHandler 3.0.8 source uses `Manifest::new` as its default
manifest supplier and returns it for a missing manifest.

SecureJarHandler source:
https://maven.neoforged.net/releases/cpw/mods/securejarhandler/3.0.8/securejarhandler-3.0.8-sources.jar
SHA-256 `a08fff82e5f907434ad3c210d05b39b946994f245959b3eb6ca018f220fb676f`;
the official checksum URL is the same URL with `.sha256` appended.

**Implication:** under normal loose-file discovery with the built-in readers,
these observations give a concrete reason to investigate whether the candidate
is ignored. This is conditional static evidence, not proof of rejection or
data-pack activation: additional services, discovery attributes, manipulation,
or a different loader can change the result. Test the intended deployment
arrangement later without assuming this artifact is accepted.

## Resourcify (manifest:000897)

Provider version 1.8.8:
https://api.modrinth.com/maven/maven/modrinth/RLzHAoZe/YbzFFfWg/RLzHAoZe-YbzFFfWg.jar

SHA-256: `1589259e7c6adfcd742c829ee607b49345f569b07c7e771281b2ec2a744d8824`.
The unique `META-INF/neoforge.mods.toml` specifies
`modLoader="kotlinforforge"` and `loaderVersion="[4.11,)"`. It lists
Minecraft `[1.21,1.21.1]`, NeoForge `[1,)`, both dependency sides, and
`displayTest="IGNORE_ALL_VERSION"`. The author's client-side description and
display test do not establish server safety.

This exact archive has two case-colliding, byte-distinct members:
`META-INF/Elementa.shadow.kotlin_module` (SHA-256
`85ed5faedb7f49ae8bb2dd5e80a66a7228732fd365b62014e780b039d17181e5`)
and `META-INF/elementa.shadow.kotlin_module` (SHA-256
`9321e6211761f8fbeb9c49c7db88cbf1f5d7f61195861ed7d46e55dc077d6fa4`).
Use only the existing exact-hash guarded, ZipInfo-based collision probe;
do not extract ambiguously or relax the general archive validator.

Kotlin for Forge candidate 5.13.0 outer SHA-256
`1aa52c3e992d8ee4d1b9e9bdb0c62bf7ad03845195136d63f312ade6f30809de`
contains language component `META-INF/jarjar/thedarkcolour.kfflang-5.13.0.jar`,
SHA-256 `50437e4a4f83b2723e46adcfa1beb99a67207bf053099a728376886b40365d80`.
Its manifest says `FMLModType: LIBRARY` and `Implementation-Version: 5.13.0`;
the language service identifies
`thedarkcolour.kotlinforforge.neoforge.KotlinLanguageLoader`. Static
`javap -c -p` inspection of that exact class (SHA-256
`56b4161543a3d7b8d5edff53513ce4da022f31d4f134864b2e0d84d30ee28144`)
shows provider name `kotlinforforge` and a version obtained through
`JarVersionLookupHandler.getVersion(Class)`, with fallback `5.1.0`.

The project's Maven Artifact 3.8.5 range helper tested candidate values
`5.1.0` and `5.13.0` against `[4.11,)` as true and negative control
`4.10` as false. These are literal comparisons only. They do not prove
which version the running loader reports, that the nested language provider
is selected, or overall Resourcify/KFF compatibility.

## Receipts and follow-up

All paths below are under `C:\EoG`. The candidate receipts are:

- `.cache/mod-research/artifacts/manifest-000920--a66a3e25d4f9029eb4d9c044bba5718e0aa1b35269e7ece308f509143385150e.jar`
- `.cache/mod-research/artifacts/manifest-000897--1589259e7c6adfcd742c829ee607b49345f569b07c7e771281b2ec2a744d8824.jar`
- `.cache/mod-research/artifacts/manifest-001306--1aa52c3e992d8ee4d1b9e9bdb0c62bf7ad03845195136d63f312ade6f30809de.jar`
- FML source: `.cache/mod-research/references/loader-4.0.45-sources--232db58b2b6ac1bf3834e659fb156e8943b42cc2bc18ff8201ffb404d559c952.jar`.
- SecureJarHandler source receipt:
  `.cache/mod-research/references/securejarhandler-3.0.8-sources--a08fff82e5f907434ad3c210d05b39b946994f245959b3eb6ca018f220fb676f.jar`.

Existing reproducible tests, from project root after activating Java 21:

```powershell
python tools/agent/run_bounded.py --seconds 120 -- python tools/agent/kff_loader_discovery_probe.py --input-root C:\EoG --source-jar C:\EoG\.cache\mod-research\references\loader-4.0.45-sources--232db58b2b6ac1bf3834e659fb156e8943b42cc2bc18ff8201ffb404d559c952.jar --check
python tools/agent/run_bounded.py --seconds 120 -- python -m unittest discover -s tests/agent -p test_resourcify_collision_probe.py
```

Before future inspection, reload the current artifact rights policy and
check the exact candidate ID and SHA. Keep the collision hold and the
conditional nested-loader finding until an authorized runtime compatibility
test or stronger direct evidence resolves them.
