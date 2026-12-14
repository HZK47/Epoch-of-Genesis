# Insignis gem-format comparison

The manifest row remains in progress; no mod was removed and no substitute was selected. The creator project is a candidate for the unlinked row, and an exact 1.21.1 NeoForge Insignis artifact is not established. Do not infer absence from incomplete listings or treat a historical Forge release as a target release.

The [historical creator-hosted release](https://www.curseforge.com/api/v1/mods/1019890/files/5350316/download), SHA-256 e2b44692b707a04eb528fd45ba308793c84b08ff4d8039d94f84f6931a6a6bb4, contains three old gem definitions. One unselected Apotheosis 8.9.0 candidate for 1.21.1, SHA-256 23a8b4a21d0d8744f097c77c8a96fcba14c4b95f3b1bb542412f40dab272872e, contains 23 gem definitions. All old definitions have weight and no weights; all target definitions have weights. Their observed rarity keys and operation spellings differ. Static disassembly of the target candidate's Gem codec identifies a TieredWeights.CODEC field named weights via MapCodec.fieldOf. The [upstream 1.21 Gem schema](https://github.com/Shadows-of-Fire/Apotheosis/blob/1.21/schema/gem/Gem.md) supplies additional current-branch context, but is not pinned to that exact release.

These observations identify migration concerns, not observed loading failures or proven behavior. They do not execute a codec, load resources, establish a target Insignis release, select either artifact, or establish compatibility. Once exact versions and permissions are established, test selected dependencies, data migration, gem effects, save stability and resource behavior.

From an activated project shell run: python tools/agent/run_bounded.py --seconds 60 --cwd C:/EoG -- python tools/agent/insignis_gem_format_probe.py --input-root C:/EoG --check

The probe checks current artifact holds and pinned hashes before reading either archive and rechecks both afterward. It uses bounded archive reads and static javap; it does not run Minecraft or mod code. Machine-readable measurements and class/member hashes are in docs/research/insignis-gem-format-evidence.json.
