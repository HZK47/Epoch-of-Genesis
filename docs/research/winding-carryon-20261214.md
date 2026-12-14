# Winding machine pickup: item-conservation lead

The [upstream report](https://github.com/DrMango14/Create-The_Factory_Must_Grow/issues/371) describes a winding-machine item appearing in two places after pickup and disappearing when used, with TFMG 1.2.0, Carry On 2.2.2 and many other mods. It does not establish a true duplication, a minimal reproduction, or the behavior of the newer unselected Carry On 2.2.6 candidate.

In the exact unselected TFMG 1.2.0 candidate SHA-256 fc824a91cfe22e137c9014ed608ee9bf35f16490d2162b687666332c6eb3a555, winding-machine block onRemove calls its kinetic parent and Create IBE removal; the block entity write and read methods serialize and deserialize an Inventory and a separate Spool. The delegated removal behavior, Carry On pickup path, effective tags and item conservation are unverified.

Repeat with python tools/agent/winding_machine_probe.py --check. On selected versions, check effective movement tags and configuration, then test an empty and a processing machine, with inventory and spool accounted for through pickup, placement, disconnect and reload. No mod code or Minecraft was executed.
