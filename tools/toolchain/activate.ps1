$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Java = (Get-Command javac -ErrorAction Stop).Source
$env:JAVA_HOME = Split-Path -Parent (Split-Path -Parent $Java)
$env:GRADLE_USER_HOME = Join-Path $Root '.tools\gradle'
$env:GOPATH = Join-Path $Root '.tools\gopath'
$env:GOMODCACHE = Join-Path $Root '.tools\gomodcache'
$env:GOCACHE = Join-Path $Root '.tools\gocache'
$env:CONTEXT_MODE_DATA_DIR = Join-Path $Root '.cache\context-mode'
$env:GOBIN = Join-Path $Root '.tools\bin'
$env:GOTOOLCHAIN = 'local'
$env:GOENV = 'off'
$env:TEMP = Join-Path $Root '.tmp'
$env:TMP = $env:TEMP
New-Item -ItemType Directory -Force -Path $env:TEMP | Out-Null
$env:PATH = "$(Join-Path $Root '.tools\venv\Scripts');$env:GOBIN;$(Join-Path $Root 'tools\toolchain');$env:JAVA_HOME\bin;$env:PATH"
