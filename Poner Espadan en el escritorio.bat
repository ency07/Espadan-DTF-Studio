@echo off
setlocal
cd /d "%~dp0"
if not exist "dtf_env\Scripts\pythonw.exe" (
    echo [ERROR] Primero abre "Ejecutar Espadan.bat" una vez para instalar el programa.
    pause
    exit /b 1
)
dtf_env\Scripts\python.exe -c "import webview" >nul 2>&1
if errorlevel 1 (
    echo Descargando el componente de la ventana, necesita internet...
    dtf_env\Scripts\python.exe -m pip install "pywebview>=6.2,<7"
    if errorlevel 1 (
        echo [ERROR] No se pudo descargar. Revisa tu internet y vuelve a abrir este archivo.
        pause
        exit /b 1
    )
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0acceso_directo.ps1"
if errorlevel 1 (
    echo [ERROR] No se pudo crear el icono. Toma una foto de este mensaje.
    pause
    exit /b 1
)
echo Listo: el icono "Espadan DTF Studio" esta en tu escritorio.
pause
endlocal
