# Epochs of Genesis

An autonomous-development Minecraft Java 1.21.1 / NeoForge 21.1.x / Java 21 megapack. Internal companion mod: `cdg_core`. Authorized GitHub repository: https://github.com/HZK47/Epoch-of-Genesis. Original project code uses the existing MIT license (third-party mods/assets retain their own licenses).

## Start here

1. Clone the existing GitHub repository and extract this starter archive into that checkout, preserving its existing `LICENSE` and `.git` history. Do not initialize a separate repository or overwrite unrelated work.
2. Read root `AGENTS.md` (Claude Code: `CLAUDE.md` imports it), then `docs/decisions/OWNER_DECISIONS.md`, `docs/DEVELOPMENT_CONSTITUTION.md` and the master specification on first onboarding.
3. Inspect `docs/agent/NOTEBOOK.md`, `docs/AI_WORKSPACE.md`, `docs/PROJECT_METRICS.md`, and `docs/decisions/AUTONOMOUS_DEFAULTS.md`.
4. Follow the exact current setup, preflight, checkpoint and next-task instructions in `docs/agent/NOTEBOOK.md` and `docs/agent/TOOLCHAIN.md` when available. Verify the remote before pushing. Future isolated headless servers and GameTests are authorized; never launch a Minecraft client. The one-time bootstrap itself does not launch any Minecraft runtime.

## Status

This repository contains governance and a curated planning handoff; it is not an implemented modpack. Consult `docs/agent/NOTEBOOK.md` and the readiness evidence for the actual toolchain, test and push status. Historical design sources retain their original terminology; the live ledgers and OD-001–009 override conflicting rules. OD-009 requires English only for the present scope, with `en_us` player text and externalized localization keys; the second-language part of OD-008 is superseded.

This project is not a standalone Minecraft distribution. Each future version must supply matched lightweight automatic-download client/server ZIPs, exact pins and lawful delivery, published only on GitHub. Require applicable static/headless checks before promotion. Label prereleases accurately: static-only if runtime is not yet applicable, headless-validated when headless checks pass and client/manual evidence remains pending. Stable releases require actual applicable functional acceptance. Numerical performance misses are documented optimization exceptions.
