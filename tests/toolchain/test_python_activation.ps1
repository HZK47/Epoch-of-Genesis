$ErrorActionPreference='Stop'
if (-not $env:EOG_TEST_ROOT -or -not $env:EOG_TEST_ACTIVATOR -or -not $env:EOG_TEST_TAG) { throw 'fixture_configuration_required' }
$expected=Join-Path $env:EOG_TEST_ROOT ('.tools\python-local\installs\'+$env:EOG_TEST_TAG+'\venv')
. $env:EOG_TEST_ACTIVATOR -Tag $env:EOG_TEST_TAG
if ($env:VIRTUAL_ENV -ne $expected) { throw 'activation_failed' }
$python=Join-Path $env:VIRTUAL_ENV 'Scripts\python.exe'
& $python -I -c "import sys,os,nbtlib,numpy; assert os.path.normcase(sys.prefix)==os.path.normcase(os.environ['VIRTUAL_ENV']); assert nbtlib.__version__=='2.0.4' and numpy.__version__=='2.2.6'; print(sys.executable,sys.base_prefix)"
if ($LASTEXITCODE -ne 0) { throw 'activation_probe_failed' }
