# Create and Sable: held-item conservation lead

Reviewed 2026-12-14. [Create issue 10255](https://github.com/Creators-of-Create/Create/issues/10255) reports duplication involving an item drain and mechanical arm when assembling/disassembling with Sable. The Create 6.0.10 debug output reports Git hash ac0c444d9828da3453ae8cc65338e8de063286fb. A later reporter describes a depot and arm with Sable 1.2.2, but says the original machine was not reproducible. The report is a compatibility lead, not a verified result for EoG.

The cached, **unselected** Create 6.0.10-280 creator-Maven candidate SHA-256 192c7b0be13f523dcec9a7a2393bbc2614c3c9bd3edb1f7720a97bcd4f0b87a7 carries that same Git hash in its manifest. A matching manifest claim does not independently prove source ancestry or equivalence with release JARs.

A rights-gated, hash-checked static probe using Java's javap found:

- ItemDrainBlockEntity and ArmBlockEntity have no **direct** Clearable interface or clearContent method declaration and each write HeldItem. The probe does not establish whether they inherit either.
- The arm destroy method checks and drops heldItem, without directly writing that field in the method.
- DepotBehaviour directly implements Clearable, and its clearContent clears its output buffer, incoming list and held item; its write method stores these data.

These observations do not establish the movement lifecycle, conservation failure, or behavior of any selected pack. No mod or Minecraft code ran.

[Upstream commit 5bca21f](https://github.com/Creators-of-Create/Create/commit/5bca21f) adds Clearable to the item drain and clears the held item. The changed file is the drain; this does not demonstrate a mechanical-arm fix or that the commit is in any selected artifact.

Additional independent container reports are tracked in [Sable issue 170](https://github.com/ryanhcode/sable/issues/170) and [Simulated Project issue 208](https://github.com/Creators-of-Aeronautics/Simulated-Project/issues/208). The latter reports Sophisticated Storage and Just Dire Things duplication using Aeronautics 1.0.2 and Sable 1.0.5, and was closed as a duplicate of Sable 170. These versions differ from the unselected cached Aeronautics 1.3.3 and Sable 2.0.6 candidates.

Reproduce after activating the project toolchain:

    python tools/agent/create_sable_clearable_probe.py --input-root C:/EoG --check

After version selection and separate runtime authorization, test item conservation with a known count across world drops, block storage, held items and contraption storage on assembly/disassembly for drains, arms, depots and affected containers. Repeat across save/reload and interruption boundaries; include both expected item retention and absence of extra copies. Back up disposable test worlds. Static findings alone cannot clear the risk.
