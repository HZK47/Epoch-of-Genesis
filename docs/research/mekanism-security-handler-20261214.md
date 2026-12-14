# Mekanism security handler: scoped static inspection

The [upstream report](https://github.com/mekanism/Mekanism/issues/8600) concerned a separately compiled development build, not this candidate. The examined unselected candidate is [Mekanism 10.7.19.85](https://modmaven.dev/mekanism/Mekanism/1.21.1-10.7.19.85/Mekanism-1.21.1-10.7.19.85.jar), SHA-256 004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43.

Static javap inspection of exact unselected Mekanism 10.7.19.85 candidate SHA-256 004dbc9f3106f4d192aeaa1ee1190dd16ec9ca8059ed3d093b80034f4c574f43 shows the trust-update handler checks the name, looks up a block entity, and calls the desk update, with no direct calls to common authorization helpers visible in that method. The lookup uses the caller level, and the desk update accepts the name and updates the security frequency after profile lookup. These three method bodies do not establish routing or delegated checks, caller reachability, or an authorization failure.

Run python tools/agent/mekanism_security_probe.py --check from the project root to repeat the rights-checked, bounded javap inspection. Inspect dispatch and delegated authorization and conduct authorized isolated owner, trusted-user and outsider checks on the ultimately selected build before drawing security conclusions. No mod code or server was run here.
