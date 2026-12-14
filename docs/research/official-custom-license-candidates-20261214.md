# Five official excluded research candidates

Five excluded-list entries have newly acquired unselected 1.21.1 NeoForge files from Modrinth's official CDN, with provider SHA-512, local SHA-256, and bounded outer metadata audits recorded in the adjacent inspection batch. Binary JARs and audit receipts are project-local ignored cache files; do not commit or publicly mirror them.

| Mod | Version | SHA-256 | Required dependencies recorded in candidate metadata |
| --- | --- | --- | --- |
| Via Romana | 2.2.3+1.21.1-neoforge | 6ae78318b55d20dd8dd0c7ab9058ea6290ecb6423bfd577192e152ca9ed9fc38 | NeoForge [21.1.209,), Minecraft [1.21.1,), Moonlight *, MidnightLib [1.9.0,), Data Anchor [2.0.0.16,) |
| Autumnity | 6.1.0 | 7e7073cee3ce5718cf4b98d596c30cf7ba2d4ebe36a28bad7a94c82cc65808ee | Minecraft [1.21.1], NeoForge [21.1.222,), Blueprint [8.2.2,) |
| Atmospheric | 7.0.1 | 8b6ec8e5029f0a18b2c57301887342200f25cf657b8cdf6fdd40f08f4ad20444 | Minecraft [1.21.1], NeoForge [21.1.160,), Blueprint [8.0.7,) |
| Personality | 5.0.2 | 9c0fd81a32f60b8af933816d06f2cf58d53ce6433221b820ab0b90df686df248 | Minecraft [1.21.1], NeoForge [21.1.160,), Blueprint [8.1.0,) |
| Allurement | 5.0.2 | 54c08bb3c81b32278a7a95bfdfe7c4260b9c91e48c20bda5723eb23fc47936f0 | Minecraft [1.21.1], NeoForge [21.1.129,), Blueprint [8.1.0,) |

Verify every requirement against actual selected artifacts and actual loader behavior; a declared range is not proof of compatibility, availability or conflict. None of these files changes the owner's exclusion decisions. Outer-audit completion means the bounded scanner had no reported errors or class/config scan skips; it does not mean every code path or runtime behavior was analyzed.

The creator's [Via Romana license](https://www.curseforge.com/minecraft/mc-mods/via-romana/license) permits official-source modpack fetching subject to conditions and restricts hosting and redistributing binaries. The four [Team Abnormals project licenses](https://github.com/team-abnormals/personality) permit private copying and describe conditions for unmodified public-source copies in modpacks, while restricting publication and distribution. Provider project license labels and candidate metadata labels are separate evidence; review the precise release and asset terms before any distribution. No binary is redistributed by this research.
