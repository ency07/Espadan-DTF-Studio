@echo off
cd /d "%~dp0"
"dtf_env\Scripts\python.exe" -c "import numpy, PIL, webview" >nul 2>&1
if errorlevel 1 (
    echo Falta instalar algo. Abriendo el instalador...
    call "Instalar Espadan.bat"
    if errorlevel 1 exit /b 1
)
start "" "dtf_env\Scripts\pythonw.exe" "%~dp0desktop_web.py"
