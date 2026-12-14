# XNet round-robin routing: concrete reproducible reports

[XNet issue #654](https://github.com/McJtyMods/XNet/issues/654) reports an item fairness failure with four insertion destinations, two of which reject the item. The reporter transfers 192 items in operations of 16, expects 96 per eligible destination, and observes 144 and 48. They report even distribution when all destinations accept the item and similar behavior for filters or inventories which reject it. The report identifies Minecraft 1.18.2 and 1.21.1 packs, but does not give an exact XNet build or establish this behavior in EoG.

[Issue #655](https://github.com/McJtyMods/XNet/issues/655) separately describes a single 16-item transfer into four empty destinations, each accepting at most 8. The reporter expected 8/8/0/0 and observed 8/0/8/0 in a 1.21.1 pack; a separate 1.18.2 pack produced the expected result. The offset explanation in the issue is the reporter's analysis, not independent proof of root cause. The issue does not identify the exact tested XNet build.

The [1.21-7.0.10 release page](https://modrinth.com/mod/xnet/version/tTXs7Mnf) claims to fix the rejection/fairness scenario (#654), partial-insert destination traversal (#655), and partial fluid insertion without corresponding source drain. This unselected NeoForge 1.21.1 candidate is indexed with SHA-256 4a233d694a0c7ebe2159dcc816e12ba6ef600550c4cd52787c30d8026d8f0a16 and provider SHA-512 5e24b7d544ed31211f5a808dada3befcb87e24fc7400c975f748edf9a606c4657c2dc9f572e4920a5032613de8d7b0dbd76fe219fcb8884ca73725858058ff75. Fix notes alone do not prove the source-to-binary relationship, eventual selection, successful transfers or conservation.

## Future permitted validation

Only after the exact artifact set is selected and server-side testing is authorized, use an isolated disposable world and capture the loader, configs, mod hashes, channel order, tick boundaries and totals.

1. Establish the destination order and reset the round-robin cursor. Reproduce the 192 / 16 / four destinations case with two consecutive rejecting destinations; compare each eligible inventory against 96 while also asserting that source plus all destination and dropped items remains 192. Repeat with rejection by filter, full container and simulated unavailable destination, with controls in which all four accept.
2. Reproduce the 16 / four destinations / limit 8 case for one operation; assert the ordered vector 8/8/0/0, source plus destinations equals 16, and, with instrumented endpoint calls, check whether any destination was visited twice. Repeat with other starting offsets and with several operations, to distinguish traversal from fairness.
3. Perform equivalent fluid-channel tests with measured starting volumes and destinations accepting zero, partial or full quantities. Record source drain and destination increase for every operation; assert that equal-fluid totals are conserved. Never combine item counts and fluid amounts into a single total.
4. Repeat the relevant cases with persisted/reloaded networks and selected cross-mod machine endpoints. Attribute any consumed/generated inputs, processing or dropped contents separately before assessing conservation. A failed fixture warrants diagnosis, not automatic mod removal.

No Minecraft, mod code, or test world was executed for this source review. Existing watchlist CW-134 addresses XNet/Mekanism conservation; these two upstream issue reports sharpen its separate round-robin acceptance criteria without implying that the reported 1.21.1 modpack used the eventual EoG versions.
