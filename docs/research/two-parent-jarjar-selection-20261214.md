# Two-parent Jar-in-Jar selection probe

This is an isolated metadata-only experiment for the exact unselected Create `6.0.10-280` parent SHA-256 `192c7b0be13f523dcec9a7a2393bbc2614c3c9bd3edb1f7720a97bcd4f0b87a7` and Productive Metalworks `1.21.1-1.15.1` parent SHA-256 `100132424f9659b76fd1326a8f0068a58b91d6d94351d47484b5b9cee394e812`. It does not execute mod code or launch Minecraft.

The probe checks the current rights policy and aliases; hashes both exact parents, six direct nested archives and every cached tool dependency; validates their JAR declarations and nested IDs; rejects recursive Jar-in-Jar metadata; and uses the exact parent metadata with synthetic callbacks in the pinned `net.neoforged:JarJarSelector:0.4.1`. The pinned NeoForge 21.1.268 POM identifies FML loader 4.0.45, whose POM declares selector and metadata 0.4.1. Its verified selector [source archive](https://maven.neoforged.net/releases/net/neoforged/JarJarSelector/0.4.1/JarJarSelector-0.4.1-sources.jar) has SHA-256 `48f49141fbe2db076e7dab02cb0f16aae4311b2caa7ff3e5ef5c2d284c440b1f`; the loader [source archive](https://maven.neoforged.net/releases/net/neoforged/fancymodloader/loader/4.0.45/loader-4.0.45-sources.jar) documents the discovery callbacks. The sources are reference evidence; the run uses the hash-pinned cached binary libraries.

For these two parents only, the selector selected Create's Ponder `1.0.82+mc1.21.1` and Flywheel `1.0.6` along with its Registrate and Metalworks' ProductiveLib. Reversed source order gave the same result. Synthetic disjoint-range and no-matching-JAR controls correctly produced distinct failures. The selector source intersects declared ranges and then finds a matching included version; this experiment does not prove a general rule that the highest version always wins.

From an activated Java 21 project shell run:

    python tools/agent/run_bounded.py --seconds 200 -- python tools/agent/two_parent_jar_selector.py --check

The report is `docs/research/two-parent-jarjar-selection-20261214.json`. The result assumes these six nested sources are accepted and identifies Registrate with a unique synthetic library label. Actual FML discovery, module naming, top-level or additional parents, non-JarJar overrides, loader dependency closure, other candidate variants, classloading, and runtime behavior are not modeled. In particular, this two-parent outcome does not close CW-203 or CW-204 for a full pack.

Probe source fingerprints normalize CRLF to LF; substantive source changes still change the recorded digest.
