param([switch]$Full,[switch]$Development,[string]$PythonTag)
if ($MyInvocation.InvocationName -eq '.') { throw 'Run preflight.ps1 as a script, not dot-sourced.' }
$ErrorActionPreference = 'Stop'
$names=@('JAVA_HOME','GRADLE_USER_HOME','GOPATH','GOMODCACHE','GOCACHE','CONTEXT_MODE_DATA_DIR','GOBIN','GOTOOLCHAIN','GOENV','TEMP','TMP','PATH','VIRTUAL_ENV','PYTHONHOME','PYTHONPATH','PYTHONPYCACHEPREFIX','PYTHONUSERBASE')
$saved=@{};foreach ($name in $names) { $saved[$name]=[Environment]::GetEnvironmentVariable($name,'Process') }
$ownedActivation=$false
try {
    if ($PSBoundParameters.ContainsKey('PythonTag')) {
        . (Join-Path $PSScriptRoot 'activate.ps1') -PythonTag $PythonTag
        $ownedActivation=$true
        $python=Join-Path $env:VIRTUAL_ENV 'Scripts\python.exe'
    } else {
        . (Join-Path $PSScriptRoot 'activate.ps1')
        $python='python'
    }
    $arguments=@((Join-Path $PSScriptRoot 'preflight.py'))
    if ($Full) { $arguments += '--full' }
    if ($Development) { $arguments += '--development' }
    if ($PSBoundParameters.ContainsKey('PythonTag')) { $arguments += @('--python-tag',$PythonTag) }
    & $python @arguments
    $result=$LASTEXITCODE
} finally {
    if ($ownedActivation) { Disable-EogPythonLocal }
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name,$saved[$name],'Process') }
}
exit $result
