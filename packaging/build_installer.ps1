# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
# Builds build\installer\KASA-Mirror-Setup.exe. Needs: py -m pip install pyinstaller, and Inno Setup 6 (free).
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
Set-Location $PSScriptRoot
# one version number: kasamirror\__init__.py; the file properties, the information pages and the MSIX default follow it
py version_tool.py --write
$version = (py version_tool.py).Trim()
# which source this Setup is built from (the Store package writes the same stamp; `py version_tool.py --same ..\build\installer ..\build\msix` compares them before release)
py version_tool.py --stamp "$root\build\installer"
# the work folder goes too: PyInstaller kept an earlier program file (with the earlier icon inside) when only the icon file had changed
foreach ($old in "$root\build\dist", "$root\build\work") { if (Test-Path $old) { Remove-Item $old -Recurse -Force } }
py -m PyInstaller kasamirror.spec --noconfirm --distpath "$root\build\dist" --workpath "$root\build\work"
$iscc = "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
if (-not (Test-Path $iscc)) { $iscc = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" }
& $iscc "/DAppVersion=$version" installer.iss
Get-Item "$root\build\installer\KASA-Mirror-Setup.exe" | Select-Object FullName, Length
