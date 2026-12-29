@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
if exist "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" (
    "%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%download-binaries.ps1" %*
) else (
    pwsh -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%download-binaries.ps1" %*
)
exit /b %ERRORLEVEL%
