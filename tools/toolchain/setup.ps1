param([string]$PythonTag)
if ($MyInvocation.InvocationName -eq '.') { throw 'Run setup.ps1 as a script, not dot-sourced.' }
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$names=@('JAVA_HOME','GRADLE_USER_HOME','GOPATH','GOMODCACHE','GOCACHE','CONTEXT_MODE_DATA_DIR','GOBIN','GOTOOLCHAIN','GOENV','TEMP','TMP','PATH','VIRTUAL_ENV','PYTHONHOME','PYTHONPATH','PYTHONPYCACHEPREFIX','PYTHONUSERBASE')
$saved=@{};foreach ($name in $names) { $saved[$name]=[Environment]::GetEnvironmentVariable($name,'Process') }
$ownedActivation=$false
try {
    $setupArguments=@((Join-Path $PSScriptRoot 'setup.py'))
    if ($PSBoundParameters.ContainsKey('PythonTag')) {
        . (Join-Path $PSScriptRoot 'activate.ps1') -PythonTag $PythonTag -SetupBootstrap
        $ownedActivation=$true
        $python=Join-Path $env:VIRTUAL_ENV 'Scripts\python.exe'
        $setupArguments+=@('--python-tag',$PythonTag)
    } else { $python='python' }
    & $python (Join-Path $Root 'tools\agent\run_bounded.py') --seconds 1800 -- $python @setupArguments
    $result=$LASTEXITCODE
} finally {
    if ($ownedActivation) { Disable-EogPythonLocal }
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$saved[$name],'Process') }
}
if ($result -eq 0) { Write-Output 'Setup completed. Run preflight.ps1 and review its result.' }
exit $result
