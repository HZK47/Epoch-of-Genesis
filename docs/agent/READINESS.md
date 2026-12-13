# Readiness ledger

Host: Windows x64, PowerShell 7.7, Python 3.13.17, SQLite 3.50.4 FTS5, Temurin JDK 21.0.13.1, Git 2.56.1.windows.2, Claude Code 2.1.334. Project root: `C:\EoG`. Results are bootstrap infrastructure evidence, not gameplay completion. The complete fresh-shell bootstrap gate passed after the containment correction; the final Git commit must still be pushed and its remote SHA checked.

| Item | Status | Command / evidence |
|---|---|---|
| Installer repair and reuse | PASS | `python tools/toolchain/setup.py`, second run exit 0 in 1.07 seconds, reused verified installer assets and compiled Packwiz. |
| Python, SQLite FTS5, Git, JDK, Claude CLI, Go, Packwiz, wrapper and skill synchronization | PASS | Fresh-shell `pwsh -NoProfile -File tools/toolchain/preflight.ps1 -Full`; see ignored `.cache/toolchain/preflight.json` for per-check details. |
| Official NeoForge companion compilation and pure JUnit | PASS | `gradlew.bat --offline --no-daemon --console=plain compileJava test` with activated local cache; exit 0 in 12.9 seconds after adding entrypoint/metadata. Initial dependency/artifact resolution: build success in 5m 26s. No game runtime launched. |
| Packwiz non-release refresh and Modrinth export | PASS | `preflight.ps1 -Full`; exported fixture index has Minecraft 1.21.1 and NeoForge 21.1.268, no game mods. |
| Installer and legal acquisition | PASS | `python tools/toolchain/installer_fixture.py`; local HTTP source, server side, pinned v0.0.3 bootstrap and v0.5.14 installer with no update, official MIT installer-bootstrap artifact downloaded and SHA-256 checked. This is a tool fixture, not a selected mod. |
| Remaining cross-workflow and final Git checks | BLOCKED | See individual entries in `tools/toolchain/readiness.json`; each needs actual evidence before it is changed to PASS. |
| Gameplay, real pack release, actual client or server runtime | DEFERRED_SCOPE | Explicitly outside bootstrap. |

Earlier full fresh-shell runs exited 1 while cross-workflow and containment items were unresolved; the final run passed after review. Full report: `.cache/toolchain/preflight.json` (rebuildable, ignored). The pinned official installer assets have SHA-256 values calculated locally; upstream supplied no separate checksums, so these are not independent publisher verification. The bootstrap scaffold has an empty `cdg_core` entrypoint and the reserved `cdg` resource namespace; it does not implement gameplay or assert future content works.


## Integration evidence — 2026-12-13

All timestamps below are UTC on 2026-12-13. The final fresh-shell full preflight at 14:26:01 exited **1** because the separate readiness ledger still contained unreviewed entries; its automated tool, compile/unit, installer, and skill checks passed. The ledger is intentionally nonzero while any required check remains blocked.

| Check | Status | Command and observed result |
|---|---|---|
| Idempotent repair | PASS | `pwsh -NoProfile -File tools/toolchain/setup.ps1`; exit 0, 0.67 s; cached tools reused. |
| Data formats and declared dependencies | PASS | `python -m unittest discover -s tests/validation -v` in `.tools/venv`; 5 tests pass. `python tools/validation/validate.py pack companion/src`; exit 0, 3 TOML files. JSON, SNBT and JavaScript fixtures passed; JavaScript is syntax-only. There is no approved exact-pin mod lock yet; research candidates are not installed artifacts. |
| Index and bounded agent tools | PASS | Initial `python tools/agent/context.py index`: 69 files, 11,404 chunks, 6.357 s; unchanged refresh 0.658 s and 0 changed files. Filtered PKG-001 query returned 1,474 characters. `tasks.py --limit 5` and `sync_skills.py --check` exit 0. Agent tests cover changed/deleted files, multiline CSV, logging, Windows timeout and descendant cleanup. Later source edits may change index counts. |
| Pixel workflow | PASS | Native-grid fixtures, animation and model-structure tests, dark/light multi-asset 8x contact sheets and tile preview were generated under `.tmp/art`; a human-visible tool inspection was performed. Assets are test fixtures, not approved production art. Real UV, resource-pack priority and client visuals remain unverified. |
| Static and future CI configuration | PASS | Bounded static and Java compile/pure-test jobs plus a separate hard-disabled future headless job are configured. Offline Gradle task listing and three mock shutdown tests passed; actual runtime, graceful shutdown through Minecraft and GitHub Actions execution remain unverified. See `HEADLESS_CI.md`. |
| Root containment | PASS | Initial Go telemetry files were reversibly moved into ignored `.tmp/telemetry-recovery/` after exact name, size and creation-time checks. Go subprocesses now receive project-local `APPDATA`; fresh setup and the scoped wrapper reported `.tools/go-appdata/go/telemetry`, and the original external telemetry directory stayed empty. The calling shell and non-Go subprocesses keep their original `APPDATA`. |
| Git checkpoint | PASS | Bootstrap commit `8ebf9f7f151dd41b44f9a5fd1d9ebaca7f81c2e0c6affb0f3add615608fcd7b6` was pushed to `bootstrap/agent-workspace`; `git ls-remote --heads origin bootstrap/agent-workspace` returned the same SHA. Verify the final evidence-only successor commit separately. |

The two requested appearances are design direction only. The EOG appearance will be distinct and original, with eventual full item coverage; default installed game/mod textures remain the fallback. The actual item registries, model behavior, pack priority and production artwork are not yet established.

The canonical `pack/pack.toml` and `pack/index.toml` were initialized with Packwiz for Minecraft 1.21.1 / NeoForge 21.1.268. The empty pack is bootstrap metadata only, not a release. Export fixtures live separately in `tests/fixtures/packwiz/`.

## Final integration run before Git checkpoint

At 2026-12-13 14:37:44 UTC, `pwsh -NoProfile -File tools/toolchain/preflight.ps1 -Full` exited **1** after 20.58 s: all automated checks passed, with the Git checkpoint and project-local containment ledger entries still BLOCKED. The run included 17 agent test methods and five format-validation test methods. `python tools/validation/validate.py pack companion/src` exited 0 on three TOML files. The refreshed index contained 88 files and 11,461 chunks; an immediate unchanged refresh took 0.11 s and changed zero files. These figures are an observed snapshot, not a performance guarantee. The local evidence report is `.cache/agent/final-integration.json` and is intentionally ignored/rebuildable.

The future headless workflow is hard-disabled. Gradle listed its server tasks without running them, and three mock-only graceful-stop tests passed. Actual stop forwarding, shutdown, network binding, EULA handling and CI execution remain unverified and are outside this bootstrap's permitted no-runtime scope.

The staged-file review found no credential-pattern matches or files over 5 MB; the sole staged binary is the verified Gradle wrapper JAR. `git diff --cached --check` exited 2 on five intentional Markdown hard breaks in the imported constitution and three historical CSV lines with trailing spaces; the baseline text was preserved rather than rewritten.

The tested bootstrap commit `8ebf9f7f151dd41b44f9a5fd1d9ebaca7f81c2e0c6affb0f3add615608fcd7b6` was pushed and independently matched against the remote branch. A subsequent evidence-only commit records this result; use `git rev-parse HEAD` and `git ls-remote --heads origin bootstrap/agent-workspace` to verify its identity. The containment fix was subsequently verified; the next fresh-shell full preflight must confirm the complete gate.

Containment correction: Go telemetry configuration variables are read-only; Go-specific subprocess `APPDATA` now points inside `.tools/go-appdata`. The two batches of files created during bootstrap were moved reversibly into ignored `.tmp/telemetry-recovery/`; no unrelated files were deleted. Fresh setup and `go env GOTELEMETRYDIR` returned exit 0, reported the project-local path and left the original AppData telemetry directory empty.

## Final fresh-shell readiness gate

At `2026-12-13T14:45:59.486026+00:00`, `pwsh -NoProfile -File tools/toolchain/preflight.ps1 -Full` exited **0** in 21.23 s, with every automated and ledger check PASS. The same run left the original external Go telemetry directory empty. Git checkpoint `8ebf9f7f151dd41b44f9a5fd1d9ebaca7f81c2e0c6affb0f3add615608fcd7b6` had already been pushed and independently verified; verify the final successor commit separately. No Minecraft runtime or interactive Claude session was started. Human/client visual acceptance, actual headless game behavior, unselected mod dependencies and item coverage remain future scope, not bootstrap passes.
