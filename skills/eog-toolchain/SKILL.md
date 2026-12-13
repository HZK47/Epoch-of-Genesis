---
name: eog-toolchain
description: Install, verify, repair or update pinned local development tools and dependencies when a tool or build prerequisite is missing or incompatible.
---

Read `docs/agent/TOOLCHAIN.md` and the actual toolchain lock. Run the generated preflight first; repair only failed dependencies using the idempotent setup entry point. Reuse verified existing tools, pin official compatible versions and verify integrity before installation. Keep all newly generated files, caches, environments and skills under the project root. Never make global configuration changes or expose credentials. Do not rerun complete setup for a missing single dependency. For new dependencies, inspect the actual build/feature need, exact compatibility and license, update the lock and tests, then record evidence. If a required artifact is unavailable or access is blocked, report the precise blocker. Do not assume a tool works without running its bounded probe. Do not launch a Minecraft client. During bootstrap no game runtime is permitted.
