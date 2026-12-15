param([string]$PythonTag,[switch]$SetupBootstrap)
if ($PSBoundParameters.ContainsKey('PythonTag')) {
    & {
        param([string]$RequestedTag,[bool]$AllowMissingWrapper)
        $environmentNames=@('JAVA_HOME','GRADLE_USER_HOME','GOPATH','GOMODCACHE','GOCACHE','CONTEXT_MODE_DATA_DIR','GOBIN','GOTOOLCHAIN','GOENV','TEMP','TMP','PATH','VIRTUAL_ENV','PYTHONHOME','PYTHONPATH','PYTHONPYCACHEPREFIX','PYTHONUSERBASE')
        $previousEnvironment=@{}
        foreach ($environmentName in $environmentNames) { $previousEnvironment[$environmentName]=[Environment]::GetEnvironmentVariable($environmentName,'Process') }
        try {
            if ($RequestedTag -cnotmatch '^[a-z0-9][a-z0-9_-]{0,47}$') { throw 'invalid_tag' }
            $project=[IO.Directory]::GetParent([IO.Directory]::GetParent($PSScriptRoot).FullName).FullName
            $install=Join-Path $project ('.tools\python-local\installs\'+$RequestedTag)
            $runtime=Join-Path $install 'runtime'
            $venv=Join-Path $install 'venv'
            $base=Join-Path $runtime 'python.exe'
            $launcher=Join-Path $venv 'Scripts\python.exe'
            $marker=Join-Path $install 'complete.json'
            $cfg=Join-Path $venv 'pyvenv.cfg'
            foreach ($path in @($runtime,$base,$venv,(Join-Path $venv 'Scripts'),$launcher,$marker,$cfg)) {
                if (-not (Test-Path -LiteralPath $path)) { throw 'install_incomplete' }
                $current=$path
                while ($current.Length -ge $project.Length) {
                    if (((Get-Item -LiteralPath $current -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'reparse_point_refused' }
                    if ($current -eq $project) { break }
                    $current=[IO.Path]::GetDirectoryName($current)
                }
            }
            if ((Get-Item -LiteralPath $marker).Length -gt 4096 -or (Get-Item -LiteralPath $cfg).Length -gt 16384) { throw 'python_selection_metadata_oversize' }
            $expectedMarker='{"schema":"eog-local-python-install/v1","version":"3.13.17","archive_sha256":"b26ca4b4ee51e157836049934d2b8eabd55939be296f3130254251b6df96ec2f"}'
            if ([IO.File]::ReadAllText($marker).Trim() -cne $expectedMarker) { throw 'python_selection_marker_mismatch' }
            $config=@{}
            foreach ($line in [IO.File]::ReadAllLines($cfg)) {
                if (-not $line.Trim()) { continue }
                $equals=$line.IndexOf('=');if ($equals -lt 1) { throw 'python_selection_config_invalid' }
                $key=$line.Substring(0,$equals).Trim();$value=$line.Substring($equals+1).Trim()
                if (-not $key -or $config.ContainsKey($key)) { throw 'python_selection_config_invalid' }
                $config[$key]=$value
            }
            if ($config['home'] -ine $runtime -or $config['executable'] -ine $base -or $config['version'] -cne '3.13.17' -or $config['include-system-site-packages'] -ine 'false') { throw 'python_selection_config_mismatch' }
            if ($AllowMissingWrapper) { . $PSCommandPath -SetupBootstrap } else { . $PSCommandPath }
            . (Join-Path $PSScriptRoot 'activate-python-local.ps1') -Tag $RequestedTag
        } catch {
            foreach ($environmentName in $environmentNames) { [Environment]::SetEnvironmentVariable($environmentName,$previousEnvironment[$environmentName],'Process') }
            throw
        }
    } $PythonTag ([bool]$SetupBootstrap)
    return
}
$Root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$PackwizWrapper = Join-Path $Root '.tools\wrappers\packwiz.exe'
if (-not $SetupBootstrap -and -not (Test-Path -LiteralPath $PackwizWrapper -PathType Leaf)) { throw 'Packwiz wrapper missing; run tools/toolchain/repair_packwiz_wrapper.py with project Python.' }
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
$env:PATH = "$(Join-Path $Root '.tools\venv\Scripts');$(Join-Path $Root '.tools\wrappers');$env:GOBIN;$(Join-Path $Root 'tools\toolchain');$env:JAVA_HOME\bin;$env:PATH"
