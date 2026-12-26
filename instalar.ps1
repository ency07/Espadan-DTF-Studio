# Gets Gedox DTF Studio ready on any Windows PC. Safe to run again: it repairs what is missing.
$ErrorActionPreference = 'Stop'
trap { Write-Host $_; Write-Host 'Mientras tanto puedes usar la web: https://gedox-dtf-studio.vercel.app'; exit 1 }
$here = $PSScriptRoot
Set-Location $here

function Find-Python {
    $check = 'import sys; print(sys.executable if (3, 10) <= sys.version_info[:2] < (3, 14) else "")'.Replace('"', "'")
    $tries = @(@('py', '-3.12'), @('py', '-3.13'), @('py', '-3.11'), @('py', '-3.10'), @('python'),
               @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"))
    foreach ($try in $tries) {
        $rest = @($try | Select-Object -Skip 1)
        try { $found = & $try[0] @rest -c $check 2>$null } catch { continue }
        if ($found) { return $found }
    }
}

Write-Host '1 de 4: buscando Python...'
$python = Find-Python
if (-not $python) {
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        Write-Host 'No esta. Instalando Python 3.12 (necesita internet)...'
        winget install -e --id Python.Python.3.12 --scope user --silent --accept-package-agreements --accept-source-agreements
        $python = Find-Python
    }
    if (-not $python) {
        Write-Host 'Instala Python 3.12 desde https://www.python.org/downloads/release/python-31210/ y vuelve a abrir este archivo.'
        exit 1
    }
}

Write-Host '2 de 4: preparando el programa...'
$env_python = Join-Path $here 'dtf_env\Scripts\python.exe'
$works = $false
if (Test-Path $env_python) { try { & $env_python -c 'pass' 2>$null; $works = $LASTEXITCODE -eq 0 } catch {} }
if (-not $works) {
    # A dtf_env copied from another computer does not run: make a new one.
    if (Test-Path (Join-Path $here 'dtf_env')) { Remove-Item (Join-Path $here 'dtf_env') -Recurse -Force }
    & $python -m venv (Join-Path $here 'dtf_env')
}

Write-Host '3 de 4: descargando componentes (la primera vez tarda unos minutos)...'
& $env_python -m pip install --disable-pip-version-check -q -r requirements.txt
if ($LASTEXITCODE -ne 0) { Write-Host 'No se pudieron descargar. Revisa tu internet y vuelve a abrir este archivo.'; exit 1 }
& $env_python -c 'import numpy, PIL, webview, desktop_web'
if ($LASTEXITCODE -ne 0) { Write-Host 'La instalacion quedo incompleta.'; exit 1 }

$webview2 = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
$installed = @("HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\$webview2",
               "HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\$webview2",
               "HKCU:\Software\Microsoft\EdgeUpdate\Clients\$webview2") | Where-Object { Test-Path $_ }
if (-not $installed) {
    Write-Host 'Falta un componente de Windows (WebView2). Instalalo desde https://developer.microsoft.com/microsoft-edge/webview2/'
}

Write-Host '4 de 4: creando el icono en el escritorio...'
$desktop = [Environment]::GetFolderPath('Desktop')
$old = Join-Path $desktop 'Espadan DTF Studio.lnk'  # the name it had before
if (Test-Path $old) { Remove-Item $old }
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop 'Gedox DTF Studio.lnk'))
$link.TargetPath = Join-Path $here 'dtf_env\Scripts\pythonw.exe'
$link.Arguments = '"' + (Join-Path $here 'desktop_web.py') + '"'
$link.WorkingDirectory = $here
$link.IconLocation = Join-Path $here 'gedox.ico'
$link.Save()
try { ie4uinit.exe -show } catch {}  # Windows keeps old icons in memory
Write-Host 'Listo: abre "Gedox DTF Studio" desde el escritorio.'
Write-Host 'Tambien puedes usarlo sin instalar nada: https://gedox-dtf-studio.vercel.app'
