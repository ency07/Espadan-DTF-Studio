$ErrorActionPreference = 'Stop'
$here = $PSScriptRoot
$desktop = [Environment]::GetFolderPath('Desktop')
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop 'Espadan DTF Studio.lnk'))
$link.TargetPath = Join-Path $here 'dtf_env\Scripts\pythonw.exe'
$link.Arguments = '"' + (Join-Path $here 'desktop_web.py') + '"'
$link.WorkingDirectory = $here
$link.IconLocation = Join-Path $here 'espadan.ico'
$link.Save()
