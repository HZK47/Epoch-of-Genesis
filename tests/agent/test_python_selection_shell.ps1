$ErrorActionPreference='Stop'
$root=if ($env:EOG_TEST_ROOT) { [IO.Path]::GetFullPath($env:EOG_TEST_ROOT) } else { [IO.Directory]::GetParent([IO.Directory]::GetParent($PSScriptRoot).FullName).FullName }
$toolchain=if ($env:EOG_TEST_TOOLCHAIN) { [IO.Path]::GetFullPath($env:EOG_TEST_TOOLCHAIN) } else { Join-Path $root 'tools\toolchain' }
$tmpRoot=[IO.Path]::GetFullPath((Join-Path $root '.tmp'))
[IO.Directory]::CreateDirectory($tmpRoot) | Out-Null
$stage=Join-Path $tmpRoot ('selection-shell-'+[guid]::NewGuid().ToString('N'))
$stage=[IO.Path]::GetFullPath($stage)
if (-not $stage.StartsWith($tmpRoot.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'fixture_outside_project_tmp' }
try {
  $target=Join-Path $stage 'tools\toolchain'
  [IO.Directory]::CreateDirectory($target) | Out-Null
  foreach($file in @('activate.ps1','activate-python-local.ps1','preflight.ps1','setup.ps1')) { Copy-Item -LiteralPath (Join-Path $toolchain $file) -Destination $target }
  try { . (Join-Path $target 'activate.ps1'); throw 'missing_wrapper_accepted' } catch { if ($_.Exception.Message -notmatch 'Packwiz wrapper missing') { throw } }
  $fixtureWrapper=Join-Path $stage '.tools\wrappers\packwiz.exe'
  [IO.Directory]::CreateDirectory((Split-Path -Parent $fixtureWrapper)) | Out-Null
  [IO.File]::WriteAllText($fixtureWrapper,'isolated fixture; not executed')
$venv=Join-Path $stage '.tools\python-local\installs\fixture\venv'
New-Item -ItemType Directory -Force -Path (Join-Path $venv 'Scripts') | Out-Null
$exe=Join-Path $venv 'Scripts\python.exe'
if (Test-Path -LiteralPath $exe) { Remove-Item -LiteralPath $exe -Force }
$env:TEMP=$stage;$env:TMP=$stage
Add-Type -OutputAssembly $exe -OutputType ConsoleApplication -TypeDefinition 'public class FixturePython { public static void Main(string[] args) { System.IO.File.AppendAllText(System.Environment.GetEnvironmentVariable("EOG_FAKE_LOG"), string.Join("|", args) + "\n"); } }'
$env:EOG_FAKE_LOG=Join-Path $stage 'fake-python-args.log'
[IO.File]::WriteAllText($env:EOG_FAKE_LOG,'')
$install=Split-Path -Parent $venv;$runtime=Join-Path $install 'runtime'; New-Item -ItemType Directory -Force -Path $runtime | Out-Null
[IO.File]::WriteAllText((Join-Path $runtime 'python.exe'),'synthetic')
$marker=Join-Path $install 'complete.json'; $cfg=Join-Path $venv 'pyvenv.cfg'
$validMarker='{"schema":"eog-local-python-install/v1","version":"3.13.17","archive_sha256":"b26ca4b4ee51e157836049934d2b8eabd55939be296f3130254251b6df96ec2f"}'
[IO.File]::WriteAllText($marker,$validMarker)
$validCfg="home = $runtime`nexecutable = $runtime\python.exe`nversion = 3.13.17`ninclude-system-site-packages = false`n"
[IO.File]::WriteAllText($cfg,$validCfg)
$names=@('JAVA_HOME','GRADLE_USER_HOME','GOPATH','GOMODCACHE','GOCACHE','CONTEXT_MODE_DATA_DIR','GOBIN','GOTOOLCHAIN','GOENV','TEMP','TMP','PATH','VIRTUAL_ENV','PYTHONHOME','PYTHONPATH','PYTHONPYCACHEPREFIX','PYTHONUSERBASE')
$env:PYTHONHOME='C:\fixture-python-home'
$before=@{};foreach($n in $names) { $before[$n]=[Environment]::GetEnvironmentVariable($n,'Process') }
foreach($case in @(@('../invalid','invalid_tag'),@('missing','install_incomplete'))) {
    try { . (Join-Path $stage 'tools\toolchain\activate.ps1') -PythonTag $case[0]; throw 'invalid_direct_tag_accepted' } catch { if ($_.Exception.Message -notmatch $case[1]) { throw } }
    foreach($n in $names) { if ([Environment]::GetEnvironmentVariable($n,'Process') -cne $before[$n]) { throw "direct_failure_environment_changed_$n" } }
}
[IO.File]::WriteAllText($marker,'{}')
try { . (Join-Path $stage 'tools\toolchain\activate.ps1') -PythonTag fixture; throw 'bad_marker_accepted' } catch { if ($_.Exception.Message -notmatch 'marker_mismatch') { throw } }
foreach($n in $names) { if ([Environment]::GetEnvironmentVariable($n,'Process') -cne $before[$n]) { throw "marker_failure_environment_changed_$n" } }
[IO.File]::WriteAllText($marker,$validMarker)
[IO.File]::WriteAllText($cfg,$validCfg.Replace($runtime,'C:\external-python'))
try { . (Join-Path $stage 'tools\toolchain\activate.ps1') -PythonTag fixture; throw 'external_base_accepted' } catch { if ($_.Exception.Message -notmatch 'config_mismatch') { throw } }
foreach($n in $names) { if ([Environment]::GetEnvironmentVariable($n,'Process') -cne $before[$n]) { throw "config_failure_environment_changed_$n" } }
[IO.File]::WriteAllText($cfg,$validCfg)
function global:Disable-EogPythonLocal { 'existing' }
try { . (Join-Path $stage 'tools\toolchain\activate.ps1') -PythonTag fixture; throw 'collision_accepted' } catch { if ($_.Exception.Message -notmatch 'activation_already_present') { throw } }
foreach($n in $names) { if ([Environment]::GetEnvironmentVariable($n,'Process') -cne $before[$n]) { throw "collision_environment_changed_$n" } }
if ((Disable-EogPythonLocal) -ne 'existing') { throw 'existing_function_changed' }
Remove-Item Function:\Disable-EogPythonLocal
foreach($script in @('preflight.ps1','setup.ps1')) {
    try { & (Join-Path $stage "tools\toolchain\$script") -PythonTag '../invalid'; throw 'invalid_tag_accepted' } catch { if ($_.Exception.Message -notmatch 'invalid_tag') { throw } }
    foreach($n in $names) { if ([Environment]::GetEnvironmentVariable($n,'Process') -cne $before[$n]) { throw "failure_environment_changed_$n" } }
    & (Join-Path $stage "tools\toolchain\$script") -PythonTag fixture
    if ($LASTEXITCODE -ne 0) { throw 'fixture_child_failed' }
    foreach($n in $names) { if ([Environment]::GetEnvironmentVariable($n,'Process') -cne $before[$n]) { throw "success_environment_changed_$n" } }
    if (Get-Command Disable-EogPythonLocal -ErrorAction SilentlyContinue) { throw 'activation_leaked' }
}
$captured=Get-Content -LiteralPath $env:EOG_FAKE_LOG -Raw
if (([regex]::Matches($captured,'--python-tag\|fixture')).Count -ne 2) { throw 'selected_tag_not_forwarded' }
. (Join-Path $stage 'tools\toolchain\activate.ps1') -PythonTag fixture
if ($env:VIRTUAL_ENV -ne $venv -or -not $env:PATH.StartsWith((Join-Path $venv 'Scripts')+';') -or $env:PYTHONHOME) { throw 'selection_failed' }
Disable-EogPythonLocal
if ($env:PYTHONHOME -ne $before['PYTHONHOME'] -or -not $env:PATH.StartsWith((Join-Path $stage '.tools\venv\Scripts')+';')) { throw 'deactivation_failed' }
Write-Output 'selection_and_environment_restore_passed'



} finally {
  if (Test-Path -LiteralPath $stage) {
    $resolved=(Resolve-Path -LiteralPath $stage).Path
    if (-not $resolved.StartsWith($tmpRoot.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'fixture_cleanup_outside_project_tmp' }
    Remove-Item -LiteralPath $resolved -Recurse -Force
  }
}
