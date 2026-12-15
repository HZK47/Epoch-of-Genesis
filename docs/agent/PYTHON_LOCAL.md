# Project-local Python

The project-local Python installer and activator are in `tools/toolchain`. Setup and preflight accept an optional `-PythonTag` to use a verified tagged install. With no tag, their existing behavior and `.tools/venv` default are unchanged. This Python workflow does not establish overall workspace readiness.

From a fresh PowerShell in `C:\EoG`, first verify the existing `eog-py31317` installation:

```powershell
Set-Location C:\EoG
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\toolchain\python-runtime.ps1 -Action Verify -Tag eog-py31317
```

For a separate install, choose a new unused lowercase tag (letters, digits, `_`, `-`, max 48 characters):

```powershell
Set-Location C:\EoG
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\toolchain\python-runtime.ps1 -Action Install -Tag eog-local-01
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\toolchain\python-runtime.ps1 -Action Verify -Tag eog-local-01
```

Install creates `.tools\python-local\installs\eog-local-01\runtime` and its `venv` without changing existing environments. On success the command prints a `watchdog_log_<id>`; inspect `.tmp\python-runtime-watchdog\<id>.out` and `.err` for details. The PowerShell watchdog bounds Verify to 180 seconds and Install or Repair to 300 seconds. Verify may populate missing project-local download caches and writes project-local probe and log files.

After Verify succeeds, select the tag in the current shell. The combined command activates the general toolchain first and tagged Python second; to use another verified install, substitute its tag:

```powershell
# If needed, enable script execution for this PowerShell process only.
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
. .\tools\toolchain\activate.ps1 -PythonTag eog-py31317
python -c "import sys, nbtlib, numpy; print(sys.executable, sys.prefix)"
Disable-EogPythonLocal
```

Activation saves PATH, VIRTUAL_ENV, PYTHONHOME, PYTHONPATH, PYTHONPYCACHEPREFIX and PYTHONUSERBASE, and clears the four inherited Python overrides. Deactivation restores all six saved process values, including PATH as it stood immediately after `activate.ps1`; it also overwrites changes made to them while local Python was active. Nested activation or an existing `Disable-EogPythonLocal` command is refused. This does not change user or machine environment variables. The existing tagged direct interpreter is `.tools\python-local\installs\eog-py31317\venv\Scripts\python.exe`; when using it without activation, arrange a suitable clean process environment yourself.

For a corrupt pinned download or replacement of a damaged install, use Repair with a **different unused tag** and verify that new install:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\toolchain\python-runtime.ps1 -Action Repair -Tag eog-repair-01
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\toolchain\python-runtime.ps1 -Action Verify -Tag eog-repair-01
```

Repair quarantines a corrupt cached archive or wheel with a unique project-local `.corrupt-<id>` suffix and retries the pinned download; it does not overwrite the old runtime, retarget running jobs or repair unknown extra files. A failed or incomplete tag remains for diagnosis: choose another unused tag rather than reusing or deleting it. Installer lock contention and downloads can fail; read the indicated watchdog logs and retry deliberately. Do not remove a runtime used by running jobs.

Verification compares expanded files against the pinned Python archive and wheel members, checks the venv and imports, and rejects selected startup hooks. It does not authenticate every extra file in a venv, eliminate races from noncooperating filesystem writers, or establish overall modpack readiness. The existing `.tools\venv` and `.tools\venv-python-3.13.17-local` are separate environments; their runtime provenance and active consumers are not changed by these commands.

To opt into tagged Python for setup or preflight, run these as scripts in a fresh PowerShell after Verify:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\toolchain\setup.ps1 -PythonTag eog-py31317
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\toolchain\preflight.ps1 -PythonTag eog-py31317
# Full preflight additionally runs build and network-dependent checks.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\toolchain\preflight.ps1 -PythonTag eog-py31317 -Full
```

Tagged setup refuses to repair that venv in place if its Python dependency probe fails; use the side-by-side Repair and Verify commands above. Tagged preflight selects and checks the same interpreter for its Python child validators. Run setup and full preflight when their build, network and test activity will not interfere with current work. Avoid changing existing processes or swapping venv directories beneath them.

The production selection fixtures passed after installation (logs `.cache/agent/logs/e5d3a7fc797045a4bc3865582e8fa703.log` and `.cache/agent/logs/8db26c6e9f5e4bc29639af2d48ab879f.log`). A real full selected-runtime preflight has **not** been rerun while research is active; its checks and the overall workspace must not be reported ready on the basis of these fixtures.
