# Cross-provider artifact identity

Five previously cached unselected candidates have now been downloaded twice from their official CurseForge endpoints. The two transfers matched for each candidate. Each resulting SHA-256 matches the existing Modrinth candidate, and each SHA-512 matches the exact Modrinth version API's published file hash. This is evidence of identical bytes for these particular releases, not proof of runtime compatibility, selected deployment or redistribution rights.

| Record | CurseForge file | SHA-256 | Existing concern |
| --- | --- | --- | --- |
| manifest:001046 Boat Break Fix | [4791722](https://www.curseforge.com/minecraft/mc-mods/boat-break-fix/files/4791722) | c3085a8ab45025ff581dbdeba334514611b68d41995cb8685264a595029de969 | Legacy Forge/Fabric metadata; NeoForge discovery unverified |
| manifest:001221 Model Gap Fix | [5591286](https://www.curseforge.com/minecraft/mc-mods/model-gap-fix/files/5591286) | ee774b72135450ef9db1c7a75837304f30d05c3541e3a348c4f5769ab0f04912 | Previously inspected unscoped dependencies; license-label discrepancy |
| manifest:001344 Scalable Cat's Force | [6737240](https://www.curseforge.com/minecraft/mc-mods/scalable-cats-force/files/6737240) | 48cc7a8b4448d539aa7f4b56ae899b1484ec40ed8481af56818416726ee01193 | Language-provider discovery and version handling unverified |
| manifest:001091 Steam 'n' Rails NeoForge | [8522154](https://www.curseforge.com/minecraft/mc-mods/steam-n-rails-neoforge/files/8522154) | 64b74ddad661deae1cfe7e8334cfa3d39bb8ef7b761f83595ba0476c4a9bb1d5 | Existing case-collision packaging hold remains |
| manifest:000897 Resourcify | [10115747](https://www.curseforge.com/minecraft/mc-mods/resourcify/files/10115747) | 1589259e7c6adfcd742c829ee607b49345f569b07c7e771281b2ec2a744d8824 | Existing case-collision hold and Kotlin language-provider discovery |

The CurseForge and Modrinth filenames for Resourcify differ, but the byte digests match. The Modrinth version API URLs, direct Modrinth file URLs, SHA-512 values and CurseForge API URLs are in the JSON evidence and individual ignored project-cache receipts. The third-party SHA-1 references on some receipts are not provider-authenticated; do not confuse those with the direct Modrinth SHA-512 evidence.

Reproduce the local digest and receipt check after restoring all five ignored JARs and separately named .curseforge.json receipts to the project cache:

    python tools/agent/run_bounded.py --seconds 120 -- python tools/agent/cross_host_identity_probe.py --input-root C:/EoG --check

This offline check verifies cached SHA-256/SHA-512 values against the saved receipts and rights policy. It does not independently re-fetch the provider API or prove that both previously observed downloads occurred. No archives were extracted and no mod code was run.
