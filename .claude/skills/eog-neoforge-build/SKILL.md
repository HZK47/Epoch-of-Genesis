---
name: eog-neoforge-build
description: Build or repair the Java 21 NeoForge 1.21.1 companion module, resolve Gradle dependencies and run scoped compile or pure unit tests.
---

Use the verified local toolchain and actual Gradle wrapper, not guessed commands or a global Gradle. Inspect `companion/` and the pinned official MDK/plugin and mappings. Read only the relevant requirements and APIs. Keep pure domain logic separate from loader and client adapters; pin compatible dependencies and use root-local Gradle caches. Compile and run applicable pure unit tests with finite timeouts. Use the headless testing skill for authorized runtime checks during gameplay development; do not start any runtime during bootstrap or a graphical client at any time. Inspect real task names and dependencies before running. Record exit codes, versions, relevant failures and evidence. Update dependency lock and notebook only when necessary.
