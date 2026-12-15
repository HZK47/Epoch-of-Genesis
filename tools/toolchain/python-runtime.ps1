param(
    [ValidateSet('Install','Verify','Repair')][string]$Action,
    [string]$Tag,
    [switch]$Worker
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.IO.Compression.FileSystem
Add-Type -AssemblyName System.Net.Http

function Assert-SafePath([string]$Root,[string]$Path) {
    $rootFull=[IO.Path]::GetFullPath($Root).TrimEnd('\')
    $full=[IO.Path]::GetFullPath($Path)
    if ($full -ne $rootFull -and -not $full.StartsWith($rootFull+'\',[StringComparison]::OrdinalIgnoreCase)) { throw 'path_outside_project' }
    $current=$full
    while ($current.Length -ge $rootFull.Length) {
        if (Test-Path -LiteralPath $current) {
            if (((Get-Item -LiteralPath $current -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'reparse_point_refused' }
        }
        if ($current -eq $rootFull) { break }
        $current=[IO.Path]::GetDirectoryName($current)
    }
    return $full
}
function Check-Archive([string]$Path,[string]$Expected) {
    $algorithm=[Security.Cryptography.SHA256]::Create();$inputStream=[IO.File]::OpenRead($Path)
    try { $actual=[BitConverter]::ToString($algorithm.ComputeHash($inputStream)).Replace('-','').ToLowerInvariant() } finally { $inputStream.Dispose();$algorithm.Dispose() }
    if ($actual -ne $Expected) { throw 'archive_hash_mismatch' }
}
function Expand-SafeArchive([string]$Archive,[string]$Destination) {
    $zip=[IO.Compression.ZipFile]::OpenRead($Archive)
    try {
        $names=[Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
        [long]$total=0
        foreach($entry in $zip.Entries) {
            $name=$entry.FullName
            if ([string]::IsNullOrEmpty($name) -or $name.StartsWith('/') -or $name.Contains('\') -or $name.Contains(':')) { throw 'unsafe_archive_path' }
            $parts=$name.Split('/')
            if ($name.TrimEnd('/').Contains('//')) { throw 'unsafe_archive_path' }
            foreach($part in $parts) {
                if ($part -eq '.' -or $part -eq '..' -or $part.EndsWith('.') -or $part.EndsWith(' ') -or $part -match '^(?i:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\.|$)') { throw 'unsafe_archive_path' }
            }
            $key=$name.TrimEnd('/')
            if (-not $names.Add($key)) { throw 'duplicate_archive_path' }
            $unix=([long]$entry.ExternalAttributes -shr 16) -band 0xF000
            if ($unix -eq 0xA000 -or (($entry.ExternalAttributes -band 0x400) -ne 0)) { throw 'archive_link_refused' }
            $total += $entry.Length
            if ($total -gt 1GB -or $entry.Length -gt 512MB) { throw 'archive_size_limit' }
            $target=[IO.Path]::GetFullPath((Join-Path $Destination ($name.Replace('/','\'))))
            if (-not $target.StartsWith(([IO.Path]::GetFullPath($Destination).TrimEnd('\')+'\'),[StringComparison]::OrdinalIgnoreCase)) { throw 'unsafe_archive_path' }
        }
        if (Test-Path -LiteralPath $Destination) { throw 'destination_exists' }
        [void](New-Item -ItemType Directory -Path $Destination)
        foreach($entry in $zip.Entries) {
            $target=Join-Path $Destination ($entry.FullName.Replace('/','\'))
            if ($entry.FullName.EndsWith('/')) { [IO.Directory]::CreateDirectory($target) | Out-Null; continue }
            [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($target)) | Out-Null
            $src=$entry.Open(); $dst=[IO.File]::Open($target,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
            try { $src.CopyTo($dst) } finally { $dst.Dispose();$src.Dispose() }
        }
    } finally { $zip.Dispose() }
}
function Verify-Expanded([string]$Archive,[string]$Destination,[string]$Root,[bool]$Wheel=$false) {
    $zip=[IO.Compression.ZipFile]::OpenRead($Archive);$sha=[Security.Cryptography.SHA256]::Create()
    try {
        foreach($entry in $zip.Entries) {
            if ($entry.FullName.EndsWith('/')) { continue }
            if ($Wheel -and $entry.FullName.EndsWith('.dist-info/RECORD')) { continue }
            $target=Assert-SafePath $Root (Join-Path $Destination ($entry.FullName.Replace('/','\')))
            if (-not [IO.File]::Exists($target)) { throw 'runtime_file_missing' }
            $src=$entry.Open();$dst=[IO.File]::OpenRead($target)
            try { $expected=[BitConverter]::ToString($sha.ComputeHash($src));$actual=[BitConverter]::ToString($sha.ComputeHash($dst)) } finally { $src.Dispose();$dst.Dispose() }
            if ($actual -ne $expected) { throw 'runtime_file_mismatch' }
        }
    } finally { $sha.Dispose();$zip.Dispose() }
}
function Get-Pinned([string]$Root,[string]$Url,[string]$Destination,[string]$Digest,[bool]$Repair=$false) {
    [void](Assert-SafePath $Root $Destination)
    if (Test-Path -LiteralPath $Destination) {
        try { Check-Archive $Destination $Digest;return }
        catch {
            if (-not $Repair -or $_.Exception.Message -ne 'archive_hash_mismatch') { throw }
            $quarantine=Assert-SafePath $Root ($Destination+'.corrupt-'+[guid]::NewGuid().ToString('N'))
            [IO.File]::Move($Destination,$quarantine)
        }
    }
    $last=$null
    for($attempt=0;$attempt -lt 2;$attempt++) {
        $part=$Destination+'.part-'+[guid]::NewGuid().ToString('N')
        try {
            $client=[Net.Http.HttpClient]::new();$client.Timeout=[TimeSpan]::FromSeconds(45);$client.MaxResponseContentBufferSize=128MB
            try { $bytes=$client.GetByteArrayAsync($Url).GetAwaiter().GetResult() } finally { $client.Dispose() }
            if ($bytes.Length -gt 128MB) { throw 'download_size_limit' }
            [IO.File]::WriteAllBytes($part,$bytes);Check-Archive $part $Digest
            [IO.File]::Move($part,$Destination);return
        } catch { $last=$_;if (Test-Path -LiteralPath $part) { Remove-Item -LiteralPath $part -Force } }
    }
    throw $last
}
function Invoke-Bounded([string]$Exe,[string[]]$Arguments,[string]$OutDir,[int]$Seconds) {
    $id=[guid]::NewGuid().ToString('N');$stdout=Join-Path $OutDir ($id+'.out');$stderr=Join-Path $OutDir ($id+'.err')
    $p=Start-Process -FilePath $Exe -ArgumentList $Arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    $processHandle=$p.Handle
    if (-not $p.WaitForExit($Seconds*1000)) {
        & "$env:SystemRoot\System32\taskkill.exe" /PID $p.Id /T /F | Out-Null
        if (-not $p.WaitForExit(5000)) { throw 'child_termination_failed' }
        throw 'child_timeout'
    }
    $p.Refresh();if ($p.ExitCode -ne 0) { throw ('child_failed_log_'+$id) }
    return $id
}
function Invoke-Watchdog([string]$Exe,[string[]]$Arguments,[string]$OutDir,[int]$Seconds) {
    if ($Seconds -lt 1 -or $Seconds -gt 600) { throw 'invalid_watchdog_deadline' }
    $id=[guid]::NewGuid().ToString('N');$stdout=Join-Path $OutDir ($id+'.out');$stderr=Join-Path $OutDir ($id+'.err')
    $p=Start-Process -FilePath $Exe -ArgumentList $Arguments -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    $processHandle=$p.Handle
    if (-not $p.WaitForExit($Seconds*1000)) {
        $kill=Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\taskkill.exe') -ArgumentList @('/PID',[string]$p.Id,'/T','/F') -WindowStyle Hidden -PassThru
        $killHandle=$kill.Handle
        if (-not $kill.WaitForExit(5000)) { $kill.Kill();throw 'watchdog_termination_unconfirmed' }
        $kill.Refresh()
        if (-not $p.WaitForExit(5000) -or $kill.ExitCode -ne 0) { throw 'watchdog_termination_unconfirmed' }
        throw ('watchdog_timeout_log_'+$id)
    }
    $p.Refresh()
    if ($p.ExitCode -ne 0) { throw ('watchdog_child_failed_log_'+$id) }
    Write-Output ('watchdog_log_'+$id)
}
function Watchdog-Main {
    if (-not $Action -or $Tag -notmatch '^[a-z0-9][a-z0-9_-]{0,47}$') { throw 'action_and_valid_tag_required' }
    $root=[IO.Directory]::GetParent([IO.Directory]::GetParent($PSScriptRoot).FullName).FullName
    $dir=Assert-SafePath $root (Join-Path $root '.tmp\python-runtime-watchdog')
    [IO.Directory]::CreateDirectory($dir) | Out-Null;[void](Assert-SafePath $root $dir)
    $powershell=Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $limit=if ($Action -eq 'Verify') { 180 } else { 300 }
    Invoke-Watchdog $powershell @('-NoProfile','-ExecutionPolicy','Bypass','-File',$PSCommandPath,'-Action',$Action,'-Tag',$Tag,'-Worker') $dir $limit
}
function Main {
    if (-not $Action -or $Tag -notmatch '^[a-z0-9][a-z0-9_-]{0,47}$') { throw 'action_and_valid_tag_required' }
    $root=[IO.Directory]::GetParent([IO.Directory]::GetParent($PSScriptRoot).FullName).FullName
    $root=Assert-SafePath $root $root
    $lock=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'python-runtime.lock.json') -Raw | ConvertFrom-Json
    if ($lock.schema -ne 'eog-local-python/v1' -or $lock.version -ne '3.13.17' -or $lock.url -ne 'https://www.python.org/ftp/python/3.13.17/python-3.13.17-amd64.zip' -or $lock.sha256 -ne 'b26ca4b4ee51e157836049934d2b8eabd55939be296f3130254251b6df96ec2f') { throw 'invalid_runtime_lock' }
    $base=Assert-SafePath $root (Join-Path $root '.tools\python-local')
    [IO.Directory]::CreateDirectory($base) | Out-Null;[void](Assert-SafePath $root $base)
    $lockPath=Assert-SafePath $root (Join-Path $base 'install.lock')
    try { $guard=[IO.File]::Open($lockPath,[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None) } catch { throw 'installer_busy' }
    try {
        $archive=Assert-SafePath $root (Join-Path $root '.tools\downloads\python-3.13.17-amd64.zip')
        [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($archive)) | Out-Null
        Get-Pinned $root $lock.url $archive $lock.sha256 ($Action -eq 'Repair')
        $install=Assert-SafePath $root (Join-Path $base ('installs\'+$Tag))
        $runtime=Join-Path $install 'runtime';$venv=Join-Path $install 'venv';$log=Join-Path $install 'logs'
        if ($Action -eq 'Verify') {
            if (-not (Test-Path -LiteralPath (Join-Path $install 'complete.json'))) { throw 'install_incomplete' }
            Verify-Expanded $archive $runtime $root
        } else {
            if (Test-Path -LiteralPath $install) { throw 'target_exists_choose_new_tag' }
            [IO.Directory]::CreateDirectory($install) | Out-Null
            Expand-SafeArchive $archive $runtime
            Verify-Expanded $archive $runtime $root
        }
        [void](Assert-SafePath $root $log);[IO.Directory]::CreateDirectory($log) | Out-Null
        $env:TEMP=Join-Path $root '.tmp';$env:TMP=$env:TEMP;$env:PIP_CONFIG_FILE='NUL';$env:PIP_NO_INPUT='1';$env:PIP_NO_CACHE_DIR='1';$env:PIP_DISABLE_PIP_VERSION_CHECK='1';$env:PYTHONDONTWRITEBYTECODE='1';$env:PYTHONNOUSERSITE='1'
        Remove-Item Env:PYTHONHOME,Env:PYTHONPATH -ErrorAction SilentlyContinue
        $exe=Join-Path $runtime 'python.exe';$vpython=Join-Path $venv 'Scripts\python.exe'
        $locks=Get-Content -LiteralPath (Join-Path $root 'tools\toolchain\lock.json') -Raw | ConvertFrom-Json
        $wheels=@()
        foreach($name in @('numpy','nbtlib')) {
            $item=$locks.$name
            if ($item.filename -match '[\\/:]' -or $item.sha256 -notmatch '^[0-9a-f]{64}$') { throw 'invalid_wheel_lock' }
            $wheel=Assert-SafePath $root (Join-Path $root ('.tools\downloads\'+$item.filename));Get-Pinned $root $item.url $wheel $item.sha256 ($Action -eq 'Repair');$wheels += $wheel
        }
        if ($Action -ne 'Verify') {
            [void](Invoke-Bounded $exe @('-I','-m','venv',$venv) $log 120)
            [void](Invoke-Bounded $vpython (@('-I','-m','pip','install','--no-index','--no-deps','--no-cache-dir')+$wheels) $log 120)
        }
        $launcher=Join-Path $runtime 'Lib\venv\scripts\nt\venvlauncher.exe'
        $algorithm=[Security.Cryptography.SHA256]::Create();$first=[IO.File]::OpenRead($launcher);$second=[IO.File]::OpenRead($vpython)
        try { if ([BitConverter]::ToString($algorithm.ComputeHash($first)) -ne [BitConverter]::ToString($algorithm.ComputeHash($second))) { throw 'venv_launcher_mismatch' } } finally { $first.Dispose();$second.Dispose();$algorithm.Dispose() }
        $cfg=Get-Content -LiteralPath (Join-Path $venv 'pyvenv.cfg') -Raw
        if ($cfg -notmatch ('(?im)^home\s*=\s*'+[regex]::Escape($runtime)+'\s*$') -or $cfg -notmatch '(?im)^include-system-site-packages\s*=\s*false\s*$') { throw 'venv_configuration_mismatch' }
        $site=Assert-SafePath $root (Join-Path $venv 'Lib\site-packages')
        foreach($wheel in $wheels) { Verify-Expanded $wheel $site $root $true }
        foreach($item in [IO.Directory]::EnumerateFiles($site)) {
            $leaf=[IO.Path]::GetFileName($item)
            if ($leaf -match '(?i)\.pth$' -or $leaf -match '(?i)^sitecustomize\.(py|pyc|pyd)$') { throw 'unexpected_site_startup_code' }
        }
        $probe="import sys,os,ssl,sqlite3,nbtlib,numpy; assert sys.version_info[:3]==(3,13,17); assert os.path.normcase(sys.base_prefix)==os.path.normcase(r'$runtime'); assert os.path.normcase(sys.prefix)==os.path.normcase(r'$venv'); assert numpy.__version__=='2.2.6' and nbtlib.__version__=='2.0.4'; nbtlib.parse_nbt('{value:1b}'); print(sys.executable,sqlite3.sqlite_version,ssl.OPENSSL_VERSION)"
        $probePath=Assert-SafePath $root (Join-Path $log ('probe-'+[guid]::NewGuid().ToString('N')+'.py'))
        $probeFile=[IO.File]::Open($probePath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
        try { $probeBytes=[Text.Encoding]::ASCII.GetBytes($probe);$probeFile.Write($probeBytes,0,$probeBytes.Length) } finally { $probeFile.Dispose() }
        [void](Invoke-Bounded $vpython @('-I',$probePath) $log 30)
        if ($Action -ne 'Verify') { [IO.File]::WriteAllText((Join-Path $install 'complete.json'),('{"schema":"eog-local-python-install/v1","version":"3.13.17","archive_sha256":"'+$lock.sha256+'"}'),[Text.Encoding]::ASCII) }
        Write-Output ('verified '+$vpython)
    } finally { $guard.Dispose() }
}
if ($MyInvocation.InvocationName -ne '.') { if ($Worker) { Main } else { Watchdog-Main } }
