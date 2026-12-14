# ATi edition candidate overlap — 2026-12-14

Both ATi Structures (manifest:001103) and ATi Structures - Vanilla Edition (manifest:001104) remain on the original mod list. This is a compatibility lead, not a decision to remove either.

## Exact evidence

The following are unselected 1.4.7 provider candidates, verified by SHA-256 against the locally cached archives:

- [ATi Structures release](https://modrinth.com/project/bii8qPSt/version/mBQ2zW52), [candidate artifact](https://api.modrinth.com/maven/maven/modrinth/bii8qPSt/mBQ2zW52/bii8qPSt-mBQ2zW52.jar): \`30aede1a34cb8f4b8416d97d58f72616175ad4a91eeb9171a39f90be1054249c\`.
- [ATi Structures - Vanilla Edition release](https://modrinth.com/project/YWVAO3wq/version/ivErXrfo), [candidate artifact](https://api.modrinth.com/maven/maven/modrinth/YWVAO3wq/ivErXrfo/YWVAO3wq-ivErXrfo.jar): \`e7de7e898d3d107b7ac204b327fd9fcabd4acd3ef7a4c86e9dace3c4b6c3d3cc\`.

The candidate NeoForge metadata declares version **1.4.5** for both mod IDs, even though the provider catalog lists version **1.4.7**. Verify release identity and dependency constraints before final version selection; this observation alone does not establish a runtime failure.

Both candidates contain identically named resources in the \`ati_structures\` namespace:

| Resource | ATi Structures | Vanilla Edition |
| --- | --- | --- |
| \`worldgen/structure_set/aboveground_large.json\` | random-spread spacing 80, separation 70, salt 88 | spacing 70, separation 69, salt 93 |
| \`worldgen/structure_set/rare.json\` | random-spread spacing 150, separation 125, salt 34562347 | spacing 111, separation 99, salt 34562347 |
| \`loot_table/chests/armory.json\`, first pool | rolls 1–3; entries include redstone and flint | rolls 0–1; entries include gold ingot and emerald |

The paired structure sets have equal member lists for these two examples. The existing pair-specific resource-hash report records **20 different chest loot tables, 47 different structure template files, and six different structure sets**. These are byte comparisons of singular 1.21 resource paths; different NBT bytes do not establish a semantic difference. They do not measure every affected structure, occurrence, or final loot probability.

NeoForge describes [data resources and priority](https://docs.neoforged.net/docs/1.21.1/resources/) and [global loot modifiers](https://docs.neoforged.net/docs/1.21.1/resources/server/loottables/glm/). Thus these overlaps justify inspecting the resolved datapack order, enabled conditions, structure references and loot modifiers for the eventual chosen versions. Actual priority, structure activation, effective loot, and compatibility remain unverified. No Minecraft session was launched.

## Reproduce

From the isolated project worktree, with the current access policy and exact catalog candidates available in the parent project:

\`\`\`powershell
python C:/EoG/tools/agent/run_bounded.py --seconds 90 --cwd C:/EoG/.worktrees/loot-overlap-deep-20261214 -- python tools/agent/ati_edition_overlap_probe.py --input-root C:/EoG --check
\`\`\`

The probe checks rights and source hashes before reading three bounded JSON resources, checks hashes again afterwards, and counts the pair-specific precomputed resource hashes. It does not inspect template contents. Provider terms and redistribution rights must be assessed separately for any later distribution.
