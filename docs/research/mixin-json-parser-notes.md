# Mixin configuration parser observations

Eight exact candidate JARs have Mixin JSON configurations rejected by the strict project inventory. The pinned NeoForge 21.1.268 POM selects Sponge Mixin `0.16.4+mixin.0.8.7`; its `MixinConfig` bytecode invokes its shaded `Gson.fromJson(Reader, Class)`. The isolated probe runs that same parser on bounded, hash-verified configuration bytes using a representative class with selected fields. It does not load mod classes. See `mixin-json-parser-probe.json` for artifact URLs, SHA-256 hashes, configuration hashes, all observed values and scope.

| Candidate | Isolated parser observation | Implication and remaining check |
| --- | --- | --- |
| Apotheosis, Apothic Attributes, FastFurnace, FastSuite | Duplicate top-level `maxShiftBy` keys deserialize as value 5 in the representative class. | Strict duplicate-key rejection is a data-quality signal, not proof of loader failure. The probe does not establish the field is recognized or effective in the actual Mixin config. |
| Carry On, woodwalkers | Comment-containing configurations deserialize into the representative class. | The strict JSON error alone does not prove loader rejection; complete config and actual loader behavior remain untested. |
| Get It Together, Drops! | The later duplicate `mixins` array deserializes to `ItemEntityMixin` in the representative class. | This shows the isolated duplicate-field behavior; actual selection and application remain untested. |
| Iris & Oculus Flywheel Compat | The trailing comma produces one null element in the representative client list. | The pinned Mixin bytecode's null-skip branch is separately documented by `world-host-mixin-probe.json`, but this is not proof of full parsing, successful discovery or application. |

Run `python tools/agent/mixin_json_parser_probe.py --check` from the project after activating the pinned Java 21 toolchain and restoring the ignored exact candidate and Mixin caches. For an isolated worktree, `--input-root C:\EoG` may use the parent project cache. This check fails closed on missing rights policy, held candidate, changed hashes or missing/unsafe ZIP entries. Strict-inventory errors are intentionally retained and the eight candidates are not automatically selected. No Minecraft client, game or mod code was run.
