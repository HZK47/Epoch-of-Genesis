$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
& python (Join-Path $Root 'tools\agent\run_bounded.py') --seconds 1800 -- python (Join-Path $PSScriptRoot 'setup.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Output 'Setup completed. Run preflight.ps1 and review its result.'
