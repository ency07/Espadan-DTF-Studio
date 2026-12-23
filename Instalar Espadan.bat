@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar.ps1"
set RESULT=%errorlevel%
if not defined CI pause
exit /b %RESULT%
