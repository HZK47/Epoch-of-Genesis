if ($MyInvocation.InvocationName -ne '.') { throw 'Dot-source this script so activation affects the current shell.' }
& {
    param([Parameter(Mandatory=$true)][string]$Tag)
    if ($Tag -notmatch '^[a-z0-9][a-z0-9_-]{0,47}$') { throw 'invalid_tag' }
    $root=[IO.Directory]::GetParent([IO.Directory]::GetParent($PSScriptRoot).FullName).FullName
    $install=Join-Path $root ('.tools\python-local\installs\'+$Tag)
    $venv=Join-Path $install 'venv'
    $marker=Join-Path $install 'complete.json'
    $scripts=Join-Path $venv 'Scripts'
    $executable=Join-Path $scripts 'python.exe'
    if (-not [IO.File]::Exists($marker) -or -not [IO.File]::Exists($executable)) { throw 'install_incomplete' }
    foreach ($path in @($marker,$scripts,$executable)) {
        if (((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'reparse_point_refused' }
    }
    $current=$venv
    while ($current.Length -ge $root.Length) {
        if (((Get-Item -LiteralPath $current -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'reparse_point_refused' }
        if ($current -eq $root) { break }
        $current=[IO.Path]::GetDirectoryName($current)
    }
    if ((Get-Variable -Name EogPythonLocalActivation -Scope Global -ErrorAction SilentlyContinue) -or (Get-Command Disable-EogPythonLocal -ErrorAction SilentlyContinue)) { throw 'activation_already_present' }
    $global:EogPythonLocalActivation=@{}
    foreach ($name in @('VIRTUAL_ENV','PATH','PYTHONHOME','PYTHONPATH','PYTHONPYCACHEPREFIX','PYTHONUSERBASE')) {
        $global:EogPythonLocalActivation[$name]=[Environment]::GetEnvironmentVariable($name,'Process')
    }
    function global:Disable-EogPythonLocal {
        if ($null -eq $global:EogPythonLocalActivation) { throw 'activation_state_missing' }
        foreach ($name in @('VIRTUAL_ENV','PATH','PYTHONHOME','PYTHONPATH','PYTHONPYCACHEPREFIX','PYTHONUSERBASE')) {
            [Environment]::SetEnvironmentVariable($name,$global:EogPythonLocalActivation[$name],'Process')
        }
        Remove-Variable -Name EogPythonLocalActivation -Scope Global
        Remove-Item Function:\Disable-EogPythonLocal
    }
    foreach ($name in @('PYTHONHOME','PYTHONPATH','PYTHONPYCACHEPREFIX','PYTHONUSERBASE')) {
        [Environment]::SetEnvironmentVariable($name,$null,'Process')
    }
    $env:VIRTUAL_ENV=$venv
    $env:PATH=$scripts+';'+$env:PATH
    Write-Output ('Activated '+$venv+' in this shell; inherited Python path and cache overrides are cleared until Disable-EogPythonLocal. Run the installer Verify action before use.')
} @args
