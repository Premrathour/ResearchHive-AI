@echo off
setlocal
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\windows.ps1" -Action Setup %*
set "result=%errorlevel%"
if "%~1"=="" pause
exit /b %result%
