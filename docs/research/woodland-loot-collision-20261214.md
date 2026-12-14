# Woodland mansion loot-table collision

Two unselected candidates in the original manifest contain different files at data/minecraft/loot_table/chests/woodland_mansion.json:

| Candidate | Candidate SHA-256 | Resource SHA-256 | Literal table contents |
| --- | --- | --- | --- |
| Ben's Sharks 1.2.6, manifest:000651 | 0f4d7a044a42e19c0ab508b5228a6a6086ec9c4a7cab3a90f8016407ed6c029a | c081d70215d9464d6e0337de1098b9c2f1bfce09570d762f3f629ee833b09aca | One pool with only benssharks:mutated_egg and benssharks:shark_fin entries; its roll and count functions allow zero. |
| Luki's Woodland Mansions v1.0+mod, manifest:001135 | 61c477cbe76847a204157c92b944438edc610abd91c71aff1ab7e58aca3a1e65 | 82599eccbc6d1695a71a8693060bfdac939795b446f397e039e414a9e412ddca | A pool of vanilla item entries and a separate pool containing a minecraft:trial_key with the item name Mansion Key; no shark entries are present in this file. |

This is a resource-priority and progression lead. It does not prove a particular winner, missing key, game defect or guaranteed item. [NeoForge's 1.21.1 resource documentation](https://docs.neoforged.net/docs/1.21.1/resources/) describes data-pack priority, and its [global loot modifier documentation](https://docs.neoforged.net/docs/1.21.1/resources/server/loottables/glm/) describes modifiers applied after table rolls. Other data packs, global loot modifiers, structure-specific chest references, conditions and the final selected versions can alter the effective result. The named key's actual use is not established by its name alone.

Reproduce from the matching project-local cache with:

    python tools/agent/run_bounded.py --seconds 60 -- python tools/agent/woodland_loot_probe.py --check

The probe checks current rights holds, source candidate hashes, cache containment, unique bounded resource entries and selected literal values; it does not run Minecraft or mod code. After exact version selection and separate runtime authorization, inspect effective loot tables, modifier lists and actual chest references; test whether intended shark items, vanilla rewards and any required mansion key remain obtainable, using disposable worlds. No list changes or loot implementation are made here.
