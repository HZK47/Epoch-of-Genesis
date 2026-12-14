# Create wrench-tag and storage-packager compatibility — 2026-12-14

## Wrench pickup and the Sophisticated Storage report

[Sophisticated Storage issue 941](https://github.com/P3pp3rF1y/SophisticatedStorage/issues/941) reports duplicate chest/barrel contents with Minecraft 1.21.1, NeoForge 21.1.248, Create 6.0.10, Sophisticated Storage 1.6.0.2136, `dropPacked = true`, and the reporter's custom addition to `create:wrench_pickup`. The maintainer subsequently reclassified it as a request for wrench support. This report does not establish default tag membership or behavior for the unselected candidate Sophisticated Storage 1.6.28.2278.

The project overlap report at checkpoint `cebdf6ef` identified 13 unselected candidate JARs contributing `data/create/tags/block/wrench_pickup.json` (11 manifest and two reserve records). The rights-checked snapshot in `wrench-tag-snapshot-evidence.json` verifies all 13 exact JAR hashes and records each JSON's bytes, values, tag references and root keys. None of these 13 files directly names `sophisticatedstorage:` as a block value or tag reference. Several nested tag references remain unresolved. This does **not** prove effective tag membership or non-membership: held artifacts, any other providers, pack-authored resources, condition processing, nested tag expansion and load order remain outside the snapshot. Reserve entries remain reserve and owner decisions do not change.

The exact unselected Create: Storage 1.3.9 candidate's wrench tag refers to `#fxntstorage:storage_box` and `#fxntstorage:simple_storage_box`; its own JAR defines those two tags, listing eight storage box IDs and thirteen simple-box entries, including two optional IDs. That is a conditional data relationship, not evidence that wrench pickup conserves items. Check actual chosen data packs, effective expanded tags, configuration, block states and inventory contents on a disposable authorized environment before enabling or modifying pickup behavior.

To reproduce the pinned snapshot using the project cache:

```powershell
python tools/agent/run_bounded.py --seconds 90 -- python tools/agent/wrench_tag_scope_probe.py --input-root C:\EoG --check
```

The probe rejects held IDs and known hash aliases, checks candidate hashes, bounds and validates archive entries and JSON reads, and verifies the archives again afterward. It reads no mod code. It compares only the 13 pinned candidates and requires their exact local cached files.

## Separate Create: Storage compacting and packaging reports

[Issue 89](https://github.com/ausmez/create-storage-neo-forge/issues/89) reports that a directly connected Create packager rejected higher-tier iron forms for a compacting Simple Storage Box on Create: Storage 1.3.4 / NeoForge 1.21.1. The maintainer confirmed the defect and stated it was fixed in 1.3.6. [Issue 90](https://github.com/ausmez/create-storage-neo-forge/issues/90) reports further controller/interface rejection on 1.3.6. The maintainer distinguished the compacting-filter bug from expected rejection when a package has nowhere valid to go: regular Storage Boxes are not Storage Network members. The maintainer stated the controller/interface bug was fixed in 1.3.7. The [creator changelog](https://github.com/ausmez/create-storage-neo-forge/blob/1.21.1-6.0.x/CHANGELOG.md) separately lists those fixes and other routing, full-capacity and void-upgrade changes.

The cataloged 1.3.9 candidate is unselected; version ordering and historical fix claims do not prove its binary ancestry or runtime behavior. For any exact selected pair, test direct-box versus controller/interface routes with nuggets, ingots and blocks; mixed packages; several network-member Simple Storage Boxes; regular Storage Boxes as a negative control; full and nearly-full destinations; filtered interfaces; disconnect/reconnect and reload. Count all source, package, intermediate and destination items, and record whether a Void upgrade is deliberately enabled. Rejection is not the same as loss or duplication.
