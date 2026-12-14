# Sable chunk attachments and Camol — static evidence

[Camol 0.4.0's release notes](https://www.curseforge.com/minecraft/mc-mods/camol/files/9019881) warn that Sable/Create Aeronautics support depends on a workaround or a Sable fix. All The Tweaks is owner-excluded in this workspace; do not enable it on the strength of this note. [Sable issue 1601](https://github.com/ryanhcode/sable/issues/1601) reports that chunk attachments are written and read from different NBT tag locations. The issue does not identify a tested Sable version.

A rights-checked static probe of the **unselected** Sable 2.0.6 candidate, SHA-256 `9c199157843bf953a47dff625fc5bb41c01a90538d35ad18e6996bbcb8a617c2`, found these anchors:

- `ServerLevelPlot.save()` passes local slot 1, named `tag` in the debug-variable table, to `writeChunkAttachments` at bytecode offset 693. A distinct `chunkTag` is live in slot 9.
- `ServerLevelPlot.load(...)` passes local slot 15, named `chunkTag`, to `readChunkAttachments` at offset 826.
- The NeoForge platform methods write and read the `neoforge:attachments` key. The inspected class hashes are `974465a85e34c975abb64a2aef842d759283b7dc027407a41edf12f33b3b6643` for `ServerLevelPlot` and `7e8954d8cf3ee25217748ae43c4eab744cffa2f4080729a3f84469501132a6e8` for `SablePlotPlatformImpl`.

These bytecode and local-variable anchors support investigating the reported mismatch. They do not establish that an attachment is present, that this path runs in the selected pack, that an override is absent, or that data is lost at runtime. No Minecraft or mod code was run.

With the exact candidate cached and the project JDK active, reproduce:

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/sable_attachment_probe.py --project-root C:\EoG
```

The probe verifies the current rights policy, candidate hash, ZIP safety and bounded class reads, invokes `javap` with a finite timeout, and checks the candidate hash again afterward. Once exact versions are selected and an appropriate disposable environment is authorized, compare known chunk attachment and camouflage data before and after contraption save, unload, reload and restart, using a normal chunk as a control. Keep backups and record exact artifact hashes, loader, configuration and results.
