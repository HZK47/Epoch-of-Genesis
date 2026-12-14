# Copycats+ material storage and schematic compatibility — 2026-12-14

## Evidence and scope

- [Issue #453](https://github.com/copycats-plus/copycats/issues/453) is open at inspection and reports a client crash deploying a large schematic containing Copycat Boards on Minecraft 1.21.1, NeoForge 21.1.264, Create 6.0.10 and Copycats+ 3.0.11+mc.1.21.1-neoforge. The reporter says it still occurs with a reduced setup and reports a stack trace through board-property transformation and material-storage remapping. The cataloged Copycats+ and Create candidates have matching version labels, but no report artifact hashes are supplied, EOG targets NeoForge 21.1.268, selection is unconfirmed, and no EOG reproduction has been performed.
- [Issue #430](https://github.com/copycats-plus/copycats/issues/430) reports a separate 3.0.9 crash when loading previously placed copycat slabs, with NeoForge 21.1.248, Create 6.0.10 and other installed mods. Its associated [merged PR #433](https://github.com/copycats-plus/copycats/pull/433) describes missing-storage fallback and concurrency protection, while explicitly warning that clearing on invalidation could discard in-memory material if an entity revives without rereading saved NBT. This is the author's conditional, unverified follow-up, not proof of lost blocks or actual reachability.
- The upstream [changelog](https://github.com/copycats-plus/copycats/blob/multiloader/CHANGELOG.md) assigns multistate storage cleanup to 3.0.6 and the #430 null-pointer fix to 3.0.11. These are author claims; do not equate a fixed crash with verified material persistence or treat version labels as binary equivalence.
- Separately, [issue #326](https://github.com/copycats-plus/copycats/issues/326) is an open report that schematic placement does not consume material. Its original report cites Copycats+ 3.0.4 and NeoForge 1.21.1; later commenters describe survival-mode cases, including a Forge 1.20.1 report. No cited report establishes that the EOG 3.0.11 candidate reproduces this. Do not treat #326 and #453 as the same failure.

## Reproducible static candidate probe

The candidate [3.0.11 JAR](https://api.modrinth.com/maven/maven/modrinth/UT2M39wf/zLlVJXf0/UT2M39wf-zLlVJXf0.jar) has SHA-256 `eab9c71e0cc133c38f1063fc9c892599207240a1f0559ce1e3ecddc4ad7aa759`. Its catalog entry and cache were rights-checked before inspection. Two class hashes are:

- `MaterialItemStorage.class`: `e5ef7d92f02b02730ccbce7f36643dae110e53bbef6178d8498e7532c9f88d02`
- `MultiStateCopycatBlockEntity.class`: `54ab6b775d9ae771dc64d51b94c13fe36a6f6b09b9f680aad22b3c309ab946a6`

Bounded `javap -p -c` inspection identifies a concurrent-map reference, getter `computeIfAbsent`, a fallback mentioning Copycat base and empty item, a `Map.clear` call, and `invalidate` calling the superclass before storage clear. These are **static bytecode anchors**; they do not prove that an entity revives without an NBT reload, loses data, is affected by a race, or runs in the pack. No game or mod code was loaded or executed.

```powershell
. .\tools\toolchain\activate.ps1
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/copycats_storage_probe.py --project-root C:\EoG
```

The probe requires the exact cached candidate and JDK `javap` on PATH, rejects held identities and held-hash aliases, verifies SHA-256 before and after, validates archive entries and bounds class reads and subprocess runtime. It prints class digests and boolean markers rather than distributing third-party classes.

## Conditional future checks

After exact selections are established, use disposable backups and controlled unique materials to count materials and compare saved NBT before and after chunk unload/reload, block-entity invalidation/revival, restart and any permitted server-side lifecycle tests, with normal reload as a control. Separately account for copied base and applied material during schematic creation, placement, dismantling and reload. Exercise schematic transforms with representative board orientations. Client schematic deployment must remain externally verified under the owner’s no-client boundary; record exact binary hashes, loader and Create versions, schematic contents and crash logs. Never claim a fix, data loss or issue reproduction solely from these static observations.
