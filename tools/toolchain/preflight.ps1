param([switch]$Full)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'activate.ps1')
$arguments = @((Join-Path $PSScriptRoot 'preflight.py'))
if ($Full) { $arguments += '--full' }
& python @arguments
exit $LASTEXITCODE
