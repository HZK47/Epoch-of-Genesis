@echo off
setlocal
for %%I in ("%~dp0..\..") do set "EOG_ROOT=%%~fI"
set "APPDATA=%EOG_ROOT%\.tools\go-appdata"
set "GOPATH=%EOG_ROOT%\.tools\gopath"
set "GOMODCACHE=%EOG_ROOT%\.tools\gomodcache"
set "GOCACHE=%EOG_ROOT%\.tools\gocache"
set "GOBIN=%EOG_ROOT%\.tools\bin"
set "GOTOOLCHAIN=local"
set "GOENV=off"
set "TEMP=%EOG_ROOT%\.tmp"
set "TMP=%TEMP%"
if not exist "%APPDATA%" mkdir "%APPDATA%"
"%EOG_ROOT%\.tools\go\bin\go.exe" %*
exit /b %ERRORLEVEL%
