# Exact data JSON reader and tag codec observations

This probe checks 28 named resources from 10 unselected candidate JARs. Sixteen were strict-JSON errors in `artifact-data-inventory.jsonl`; 12 were duplicate-key recipe leads. It uses the locally cached, hash-pinned Minecraft 1.21.1 / NeoForge 21.1.268 compiled utilities, Gson 2.10.1 and other pinned libraries. `data-json-codec-inputs.json` records every library and source-anchor hash; `data-json-codec-cases.json` pins every candidate SHA-256, resource path and source URL; `data-json-codec-evidence.json` records exact results. No mod classes are loaded, no JAR is extracted, and no game is started.

| Candidate and resources | Isolated result and qualification |
| --- | --- |
| Sable: Physics Compat, `bouncy` block tag | A trailing comma produces a null entry and the pinned `TagFile.CODEC` rejects this tag. Three commented-only `float_025`, `float_05` and `negative_friction` tags are accepted as empty lists. Their real selected resource stacks and gameplay behavior are untested. |
| Kaleidoscope Compat, two sickle block tags; Malum - Arma, one damage-type tag | The exact files are empty. The tag JSON reader returns null and the pinned tag codec rejects all three. Other packs may contribute tags; actual runtime implications are unresolved. |
| AdoraBuild: Structures, three biome tags | Despite comments, the pinned tag reader and codec accept the entries: 25 End, 44 Nether and 16 Nether-fossil values. Registry resolution and actual structure placement are untested. |
| Philips Ruins, ocean explorer-map tag | The pinned tag codec accepts an empty list despite comments. Its archive path uses a legacy `configured_structure_features` directory, and this isolated result does not establish that Minecraft 1.21.1 discovers it. |
| Corn Expansion, buttery polenta recipe | The empty file causes an EOF parse exception in the isolated pinned `GsonHelper`. Effective recipe selection and runtime are untested. |
| Pam's HarvestCraft 2 Food Extended, three cooked-tofabbit recipes | The first JSON object closes before trailing experience and cookingtime members. The pinned helper returns an object without either field. The pinned cooking serializer source defaults experience to 0.0 and cookingtime to the serializer's default: 100 campfire, 200 smelting and 100 smoking ticks. If later full recipe decoding accepts these objects, those defaults would apply instead of the trailing 0.35 experience and 600/200/100 ticks. Recipe codecs and runtime were not exercised. |
| Ecologics, ten salvaging recipes | Each repeats `tool` with a first object and a second two-element array. The pinned helper's parsed JSON exposes the second array in all ten; the first object is absent from the result. Farmer's Delight's recipe codec, conditions and runtime were not exercised. |
| Delightful Creators, two assembly recipes | Each repeats numeric `amount` with the same value, 250. The pinned helper exposes one 250 value for each. Create's recipe codec and runtime were not exercised. |
| Excluded Butchery, guide recipe | The pinned helper returns the first object despite trailing text. Later conditional recipe decoding was not exercised and the exclusion is unchanged. |

The pinned `TagLoader` source calls `JsonParser.parseReader` and `TagFile.CODEC`; the pinned `SimpleJsonResourceReloadListener` calls `GsonHelper.fromJson`. The probe exercises those reader/codec calls in isolation. It does not call `TagLoader` or `RecipeManager`, evaluate mod-provided codecs or conditions, resolve registries, merge resources, establish effective pack contents, or demonstrate startup success or failure. A source-anchored default is not proof that a particular recipe loaded.

Reproduce from the project with Java 21 active and the exact ignored caches restored:

```powershell
python tools/agent/run_bounded.py --seconds 400 -- python tools/agent/data_json_codec_probe.py --check
python tools/agent/run_bounded.py --seconds 120 -- python -m unittest discover -s tests/agent -p test_data_json_codec_probe.py -v
```

An isolated worktree can use `--input-root C:\EoG` to read the main project cache. The probe checks the rights policy and known aliases before opening candidate contents and fails closed on changed inputs, unsafe archive paths, unexpected source anchors or checksum differences. The original strict inventory errors remain recorded; this report does not select or install candidates or change any excluded-list decision.
