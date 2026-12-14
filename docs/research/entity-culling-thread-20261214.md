# Entity Culling and Mekanism: historical threading lead

A 2025 upstream Sodium issue discusses crashes in a modded environment involving Entity Culling and Mekanism; a contributor suspected off-thread culling access and the Sodium maintainer warned about unsafe concurrent world access. In later comments, the Entity Culling maintainer described defensive capture changes, and the Sodium maintainer said the issue was probably resolved in newer releases. Exact applicability to the unselected EoG candidates and runtime safety remain unverified.

Entity Culling maintainer commit c24dc1e describes and implements defensive copies for culling data following the historical report. The later candidate binary is not proven to descend from this commit, and the commit alone does not establish safety of every world access or mod interaction.

The exact unselected Entity Culling 1.12.3 candidate SHA-256 a56939ac00f863e561c6e366561ccab75c30456ec35d15ecf754e5a6fa9571c4 has an extractEntityData method that allocates lists, accesses entity and block-entity data, calls a prefetch helper, and passes lists to CullTask setters; its cullBlockEntities method iterates the task list field. These static anchors do not establish execution thread, synchronization, absence of other world access, source ancestry or runtime safety.

Repeat the rights-checked static inspection with python tools/agent/entity_culling_capture_probe.py --check. Evaluate selected versions and integration under the user's client-testing constraints; inspect actual thread behavior and configuration before claiming a fix or conflict. The Sodium diagnostics commit mentioned in the issue was described as diagnostic, not a fix. No client or mod code was executed.
