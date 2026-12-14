# Research checkpoint: nested library, machinery and candidates

Base 88eb92f on task/mod-research-index. This file belongs to the next checkpoint; use git rev-parse HEAD and git status --short to identify and verify it.

Research remains incomplete: 2,216 in-progress records, 13,844 attempts, 18,033 findings and 332 watchlist entries. The local cache audit identifies 2,071 records with 2,101 verified source-linked candidate JARs, 137 non-held records without a verified candidate in the scanned scope, and eight rights-held records. No candidate is selected or installed solely by this research. Ten distinct genuine negative leads remain required before recording a failure.

Four excluded unselected official candidates were acquired and audited: Hyperbox 6.0.0.1, Hardcore Revival, Forgiving Void and Pack Analytics. Exact versions, hashes, source URLs, permission caveats and local receipts are in docs/research/hyperbox-official-candidate-20261214.md and docs/research/round4-reviewed-custom-candidates-20261214.md. An earlier license-spoofing approach was rejected by automatic review; no spoof occurred. A correctly scoped approved workflow preserved actual license labels and acquired the latter three. Satisfying Buttons remains unacquired because its linked license text could not be verified.

The Hyperbox and Ars Nouveau candidates embed the same Infiniverse SHA-256 ca0f8b3952120ec566d91d4aca79c9c9175309329c69b925507e9d627684bd5b. The bounded audit inspected that embedded library; Ars contains other deeper nested archives outside the comparison. Loader selection and runtime remain unverified. See docs/research/hyperbox-infiniverse-20261214.md and run python tools/agent/hyperbox_infiniverse_probe.py --check.

The winding-machine/Carry On report describes apparent duplicate items disappearing on use in an older large-pack environment; the exact TFMG candidate serializes inventory and spool and delegates removal. This is not proof of duplication or loss on current candidates. See docs/research/winding-carryon-20261214.md and CW-331; run python tools/agent/winding_machine_probe.py --check.

AE2WTLib 19.6.0 has a static guard matching the source shape of a historical restock fix; a separate Mechanical Arm issue has a creator fix claim. Runtime and binary ancestry remain unverified. See docs/research/ae2wt-restock-20261214.md and CW-169/332. Hyperbox/Refined Storage, Sable, villager and Satisfying Buttons leads remain version-scoped.

Validation: index build --check, index, JAR-audit and agent tests, backlog check, three exact-candidate probes and focused tests, refreshed cache coverage. No Minecraft or mod code was executed. Next: continue primary-source research and authorized exact candidates, investigate unresolved rights and identity, and verify dependency selection and high-impact conservation on chosen versions within the user's runtime constraints.
