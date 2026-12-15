# Preflight test coverage and research workers

The staged preflight discovers `test_*.py` and `test_*.ps1` beneath `tests`, plus `tools/claude-jdtls-plugin/test_install_jdtls.py`. It runs each Python module or PowerShell script in a separate process using the selected project interpreter or Windows PowerShell. Every shard has a 120-second deadline and a hard 8 MiB saved-output cap. On Windows, each process tree runs inside a kill-on-close Job; the runner waits for the Job to empty on timeout or completion. Total runtime is sequential and may exceed 120 seconds. It is not resumable: restart from the beginning after interruption.

Each run creates a unique `.cache/toolchain/preflight-test-runs/<id>/summary.json` and one log per shard. The summary is updated before and after each shard. A `running` summary is incomplete; only `completed` means the shard loop ended. Failures, timeouts, excess output, zero-test Python modules, skipped tests, and expected failures prevent the test check passing. Logs are local and may contain test output; review before publishing.

Process isolation is not filesystem or network isolation. Some fixtures create temporary files under project `.tmp` or `.cache/agent`; the actual Modrinth queue, artifact caches and shared rights locks have not been exhaustively audited against every test. Do not assume running alongside source, candidate, README, source-only, or NVIDIA workers is harmless. Prefer a coordinated pause after checking their checkpoints and locks, or separately run isolated subsets whose effects are known. Do not launch Minecraft or an interactive Claude session as part of verification.

PowerShell activation fixtures run in separate noninteractive processes. They test the selected `-PythonTag`, or `eog-py31317` when no tag is supplied. The OpenCode bridge test uses mocked NVIDIA transport; that does not establish OS-level network isolation of the OpenCode process. Other tests may make their documented loopback or network requests. Discovery is scoped to the paths above; it does not assert that arbitrary test files elsewhere in the workspace were executed.

After reviewed installation, run from a fresh PowerShell session with the selected local runtime:

```powershell
& C:\EoG\tools\toolchain\preflight.ps1 -Full -PythonTag eog-py31317
```

Full preflight can access the network and update project-local Gradle, Go and Packwiz caches. Its outcome also includes the readiness ledger. Existing research workers are not stopped or resumed by the preflight.
