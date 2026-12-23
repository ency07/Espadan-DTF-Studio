@echo off
setlocal
cd /d "%~dp0"
if not exist "dtf_env\Scripts\python.exe" (
    echo [ERROR] Primero abre "Ejecutar Espadan.bat" una vez para instalar el programa.
    pause
    exit /b 1
)
dtf_env\Scripts\python.exe -c "import webview" >nul 2>&1
if errorlevel 1 (
    echo Descargando el componente de la ventana. Solo pasa la primera vez, necesita internet...
    dtf_env\Scripts\python.exe -m pip install "pywebview>=6.2,<7"
    if errorlevel 1 (
        echo [ERROR] No se pudo descargar. Revisa tu internet y vuelve a abrir este archivo.
        pause
        exit /b 1
    )
)
echo Abriendo la ventana de prueba de Espadan...
dtf_env\Scripts\python.exe desktop_web.py
if errorlevel 1 (
    echo.
    echo [ERROR] La ventana termino con error. Toma una foto de este mensaje.
    pause
)
endlocal
