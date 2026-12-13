$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
& python (Join-Path $PSScriptRoot 'setup.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Output 'Setup completed. Run preflight.ps1 and review its result.'
