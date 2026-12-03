# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
# Builds the Microsoft Store package: build\msix\KASA-Mirror_<version>_x64.msix. BUILD ONLY: nothing is installed, signed, uploaded or submitted, and the
# Setup in build\installer is not touched (Inno Setup is not used). The Store signs the package after certification.
#   powershell -ExecutionPolicy Bypass -File packaging\msix\build_msix.ps1
# Needs the same inputs as the Setup (packaging\ffmpeg\bin, server\kasamirror-server.jar, PyInstaller) and a Windows 10/11 SDK (makepri.exe, makeappx.exe).
# The identity below is the one Partner Center issued for the product "KASA Mirror"; it is part of every package and is not a secret.
param(
    [string]$OutDir = (Join-Path (Split-Path (Split-Path $PSScriptRoot)) 'build\msix'),
    [string]$IdentityName = 'KASAFamilyApps.KASAMirror',
    [string]$Publisher = 'CN=EA6303B0-32F6-4FC0-932E-3AA5526E0B9C',
    [string]$PublisherDisplayName = 'KASA Family Apps',
    [string]$Version = '1.1.0.0'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot)
function Invoke-Checked([string]$what, [scriptblock]$command) {
    $output = & $command
    if ($LASTEXITCODE -ne 0) { $output | Select-Object -Last 20 | Write-Host; throw "$what failed (exit $LASTEXITCODE)" }
    $output
}
$kit = Get-ChildItem "${env:ProgramFiles(x86)}\Windows Kits\10\bin" -Directory | Where-Object { (Test-Path "$($_.FullName)\x64\makeappx.exe") -and (Test-Path "$($_.FullName)\x64\makepri.exe") } | Sort-Object Name | Select-Object -Last 1
if (-not $kit) { throw 'Windows SDK (makeappx.exe, makepri.exe) not found' }

# 1. the program folder, from this source (the same PyInstaller recipe as the Setup)
Set-Location (Join-Path $root 'packaging')
Invoke-Checked 'version check' { py version_tool.py --check } | Out-Null
Invoke-Checked 'source stamp' { py version_tool.py --stamp $OutDir } | Out-Null          # the same stamp the Setup build writes: the two packages can be proven to come from one source
$dist = Join-Path $root 'build\dist'
foreach ($old in $dist, (Join-Path $root 'build\work')) { if (Test-Path $old) { Remove-Item $old -Recurse -Force } }      # (a kept work folder kept the earlier icon in the program file)
$ErrorActionPreference = 'Continue'          # PyInstaller writes its progress to the error stream
Invoke-Checked 'PyInstaller' { py -m PyInstaller kasamirror.spec --noconfirm --distpath $dist --workpath (Join-Path $root 'build\work') 2>&1 } | Out-Null
$ErrorActionPreference = 'Stop'
$program = Join-Path $dist 'KASA Mirror'
if (-not (Test-Path "$program\KASA Mirror.exe")) { throw 'PyInstaller produced no program folder' }

# 2. the package folder: program, notices and licences, icons, resource index, manifest
$stage = Join-Path $OutDir 'layout'
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }          # only the working folders: earlier packages in this folder are kept
New-Item -ItemType Directory $stage -Force | Out-Null
Copy-Item "$program\*" $stage -Recurse -Force
Copy-Item (Join-Path $root 'LICENSE') $stage
Copy-Item (Join-Path $root 'THIRD_PARTY_NOTICES.md') $stage
Copy-Item (Join-Path $root 'licenses') "$stage\licenses" -Recurse
Copy-Item (Join-Path $PSScriptRoot 'assets') "$stage\Assets" -Recurse          # the approved logo at every size Windows asks for (scales and target sizes)
$m = Get-Content (Join-Path $PSScriptRoot 'AppxManifest.xml') -Raw -Encoding UTF8
$m = $m.Replace('@IDENTITY_NAME@', $IdentityName).Replace('@PUBLISHER@', $Publisher).Replace('@PUBLISHER_DISPLAY_NAME@', $PublisherDisplayName).Replace('@VERSION@', $Version)
[IO.File]::WriteAllText("$stage\AppxManifest.xml", $m, (New-Object Text.UTF8Encoding $false))

# the resource index covers the icons only (the program's own language files are not Windows resources), in one resources.pri (no split resource packages)
$pri = Join-Path $OutDir 'pri'
New-Item -ItemType Directory $pri -Force | Out-Null
Copy-Item "$stage\Assets" "$pri\Assets" -Recurse
$config = Join-Path $OutDir 'priconfig.xml'
Invoke-Checked 'makepri createconfig' { & "$($kit.FullName)\x64\makepri.exe" createconfig /cf $config /dq en-US /o } | Out-Null
[xml]$xml = Get-Content $config -Raw
$split = $xml.resources.SelectSingleNode('packaging')
if ($split) { [void]$xml.resources.RemoveChild($split); $xml.Save($config) }
Invoke-Checked 'makepri new' { & "$($kit.FullName)\x64\makepri.exe" new /pr $pri /cf $config /mn "$stage\AppxManifest.xml" /of "$stage\resources.pri" /o } | Out-Null
Remove-Item $pri -Recurse -Force

# 3. the package (makeappx checks the manifest against its schema and refuses a faulty one)
$out = Join-Path $OutDir "KASA-Mirror_${Version}_x64.msix"
Invoke-Checked 'makeappx pack' { & "$($kit.FullName)\x64\makeappx.exe" pack /d $stage /p $out /o } | Select-Object -Last 3
Get-Item $out | Select-Object FullName, Length, @{n = 'SHA256'; e = { (Get-FileHash $_.FullName).Hash } } | Format-List
