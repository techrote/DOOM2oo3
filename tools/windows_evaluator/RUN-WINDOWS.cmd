@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Play-Windows.ps1" %*
set "doom_evaluator_exit=%errorlevel%"
if not "%doom_evaluator_exit%"=="0" pause
exit /b %doom_evaluator_exit%
