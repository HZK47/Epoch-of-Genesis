# Project-local Python

The project-local Python installer and activator are in `tools/toolchain`. Existing setup launches `python` from PATH but provisions `.tools/venv`; preflight activates and checks `.tools/venv`. Neither has been migrated. This Python workflow does not establish overall workspace readiness.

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

After Verify succeeds, use the existing toolchain activator **first** and the local Python activator **second**. This order gives the verified local Python priority in the current shell and its children. To use a different verified install, substitute its tag:

```powershell
# If needed, enable script execution for this PowerShell process only.
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
. .\tools\toolchain\activate.ps1
. .\tools\toolchain\activate-python-local.ps1 -Tag eog-py31317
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

Suggested migration, after independent review and while relevant jobs are quiescent: make runtime selection explicit in setup and worker launchers, then have preflight report and exercise that exact interpreter instead of hardcoding `.tools/venv/Scripts/python.exe`. Keep existing defaults until the selected tagged venv, fresh-shell activation, dependency checks and a full preflight pass under that interpreter. `tools/toolchain/activate.ps1` currently prepends `.tools\venv\Scripts`, and `preflight.ps1` invokes it; a PATH-only activation therefore does not migrate preflight or its fixed-path checks. Avoid changing existing processes or swapping venv directories beneath them.
