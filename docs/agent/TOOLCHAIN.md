# Project toolchain

Windows x64; all installation, cache and fixture paths below are relative to the project root. Existing host JDK 21, CPython 3.13 x64 with SQLite FTS5 and Node.js, Git and Claude Code are prerequisites. No global profile or PATH is modified.

```powershell
cd C:\EoG
pwsh -NoProfile -File .\tools\toolchain\setup.ps1
. .\tools\toolchain\activate.ps1
pwsh -NoProfile -File .\tools\toolchain\preflight.ps1
pwsh -NoProfile -File .\tools\toolchain\preflight.ps1 -Full
```

Setup is also the repair command: it reuses an upstream-hash-verified Go archive, builds Packwiz from a locked commit with Go module checksums, verifies locally recorded installer JAR hashes, installs nbtlib 2.0.4 and NumPy 2.2.6 from PyPI-hash-verified wheels into `.tools/venv`, and verifies or repairs the pinned JDT LS distribution using its publisher-verified archive and file hashes under a 300-second subprocess deadline. The pinned NumPy wheel is specific to CPython 3.13 Windows x64. Setup compares every installed Go distribution file against the pinned, SHA-256-verified archive. If files are missing or corrupted, it verifies a project-local staged replacement first, then preserves the old installation under `.tools/.go-previous-*` and installs the staged copy; a failed swap attempts to restore the original. Reparse-point paths are refused, and failed staging data is preserved for inspection. The setup PowerShell wrapper enforces a 30-minute process-tree deadline; transfers have byte limits, a per-attempt deadline check and bounded retries. Use the wrapper rather than calling `setup.py` directly for the hard overall timeout. `-Full` performs downloads, compiles the companion, runs pure JUnit tests, exports a non-release empty fixture and exercises the installer against a pinned, lawfully obtained MIT fixture. It never launches Minecraft.

The Gradle wrapper verifies its official distribution checksum. Minecraft 1.21.1, NeoForge 21.1.268 and ModDevGradle 2.0.150 come from the pinned official MDK commit; see `tools/toolchain/lock.json` for source, version, license and verification details. Installer release JAR hashes were calculated locally from official versioned release assets; an upstream checksum was not published. The fixture invokes the pinned installer via bootstrap with `--bootstrap-no-update`.

For future manual work, dot-source activation in each fresh shell. The bounded wrapper writes logs under `.cache/agent/logs`:

```powershell
python tools/agent/run_bounded.py --seconds 1200 --cwd companion -- cmd /d /c gradlew.bat --no-daemon --console=plain compileJava test
python tools/toolchain/installer_fixture.py
python -m unittest discover -s tests/validation -v
```

The preflight returns nonzero while a required check in `tools/toolchain/readiness.json` is not PASS; update that ledger only with observed evidence recorded in `READINESS.md`. A zero result for the commands currently automated does not independently certify all other checks. When the gate passes, the owner may start Claude using `pwsh -NoProfile -File .\tools\toolchain\start-claude.ps1`. The launcher runs the scoped development preflight, including an offline companion build; the full historical preflight is a separate command. An interactive session was not started during setup. No gameplay, Minecraft runtime, releases or unselected mod inventory are installed by this setup.

Go is exposed by `tools/toolchain/go.cmd`, which overrides `APPDATA` only for the Go child and stores telemetry under `.tools/go-appdata`. Do not invoke `.tools/go/bin/go.exe` directly; activation leaves the calling shell's `APPDATA` and credentials unchanged.

Packwiz activation: setup builds a shell-free launcher at `.tools/wrappers/packwiz.exe` from `tools/toolchain/packwiz-wrapper.go` using the pinned project Go without network access. In an activated PowerShell session, `packwiz` resolves to that wrapper, which defaults `--cache` to `.tools/packwiz-cache` and `--config` to `.tools/packwiz-config.toml`. Arguments are passed directly without a shell; explicit caller flags remain available. The executable at `.tools/bin/packwiz.exe` remains the pinned upstream build, and existing fixture commands supply their own project-local flags. If the wrapper is missing, activation fails with a repair instruction. To repair only the launcher, from the project root run `& .\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe -I -B .\tools\agent\run_bounded.py --seconds 150 -- .\.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe -I -B .\tools\toolchain\repair_packwiz_wrapper.py`; this needs the pinned Go installation and does not modify global settings. Preflight checks the wrapper's `--help`; this alone does not prove every Packwiz operation.