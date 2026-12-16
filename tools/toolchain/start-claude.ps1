$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'preflight.ps1') -Development
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
. (Join-Path $PSScriptRoot 'activate.ps1')
$Plugin = Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'tools\claude-jdtls-plugin'
& claude --plugin-dir $Plugin @args
exit $LASTEXITCODE
