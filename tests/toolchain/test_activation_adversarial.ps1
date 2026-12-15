$ErrorActionPreference='Stop'
if (-not $env:EOG_TEST_ACTIVATOR -or -not $env:EOG_TEST_TAG) { throw 'fixture_configuration_required' }
$origMachine=[Environment]::GetEnvironmentVariable('PYTHONPYCACHEPREFIX','Machine')
$origUser=[Environment]::GetEnvironmentVariable('PYTHONPYCACHEPREFIX','User')
$env:PYTHONPYCACHEPREFIX='C:\outside-eog-cache'
$env:PYTHONUSERBASE='C:\outside-eog-userbase'
$env:PYTHONHOME='C:\outside-eog-home'
$env:PYTHONPATH='C:\outside-eog-pythonpath'
$originalPath=$env:PATH
function Activate-InNestedScope {
    $root='root-original'; $install='install-original'; $venv='venv-original'; $current='current-original'; $name='name-original'; $Tag='tag-original'
    . $env:EOG_TEST_ACTIVATOR -Tag $env:EOG_TEST_TAG
    if ($args.Count -ne 1 -or $args[0] -ne 'argument-original') { throw 'caller_args_clobbered' }
    if ($root -ne 'root-original' -or $install -ne 'install-original' -or $venv -ne 'venv-original' -or $current -ne 'current-original' -or $name -ne 'name-original' -or $Tag -ne 'tag-original') { throw 'caller_variable_clobbered' }
    if ($env:PYTHONPYCACHEPREFIX -or $env:PYTHONUSERBASE -or $env:PYTHONHOME -or $env:PYTHONPATH) { throw 'inherited_override_not_cleared' }
}
Activate-InNestedScope 'argument-original'
if (-not (Get-Command Disable-EogPythonLocal -ErrorAction SilentlyContinue)) { throw 'nested_deactivation_missing' }
Disable-EogPythonLocal
if ($env:PYTHONPYCACHEPREFIX -ne 'C:\outside-eog-cache' -or $env:PYTHONUSERBASE -ne 'C:\outside-eog-userbase' -or $env:PYTHONHOME -ne 'C:\outside-eog-home' -or $env:PYTHONPATH -ne 'C:\outside-eog-pythonpath' -or $env:PATH -ne $originalPath) { throw 'nested_restoration_failed' }
if ([Environment]::GetEnvironmentVariable('PYTHONPYCACHEPREFIX','Machine') -cne $origMachine -or [Environment]::GetEnvironmentVariable('PYTHONPYCACHEPREFIX','User') -cne $origUser) { throw 'persistent_environment_changed' }
function global:Disable-EogPythonLocal { 'original-command' }
try { . $env:EOG_TEST_ACTIVATOR -Tag $env:EOG_TEST_TAG; throw 'collision_accepted' } catch { if ($_.Exception.Message -notmatch 'activation_already_present') { throw } }
if ((Disable-EogPythonLocal) -ne 'original-command') { throw 'existing_function_replaced' }
Remove-Item Function:\Disable-EogPythonLocal
Write-Output 'nested_scope_and_overrides_passed'
