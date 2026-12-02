# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
# Builds the three FFmpeg libraries KASA Mirror ships (packaging\ffmpeg\bin\avcodec-63.dll, avutil-61.dll, swscale-10.dll) from the OFFICIAL source.
#   powershell -ExecutionPolicy Bypass -File packaging\ffmpeg\build-ffmpeg.ps1 [-WorkDir <folder>] [-Msys2 C:\msys64]
# What it does, in order: checks the free tools (MSYS2 UCRT64 gcc, make, NASM, GnuPG) -> downloads ffmpeg-9.0.1.tar.xz and its signature from ffmpeg.org
# -> checks the pinned SHA-256 AND the OpenPGP signature of the FFmpeg release key (pinned fingerprint) -> unpacks -> runs build-ffmpeg.sh
# (the LGPL configuration: --disable-gpl --disable-nonfree, H.264 decoder + swscale + Direct3D 11 / DXVA2 only) -> checks the three DLLs exist.
# Nothing is installed and no administrator rights are needed. If a tool is missing, the exact pacman command is printed and the script stops.
param(
    [string]$WorkDir = (Join-Path $env:TEMP 'kasa-mirror-ffmpeg'),
    [string]$Msys2 = 'C:\msys64'
)
$ErrorActionPreference = 'Stop'
$version = '9.0.1'
$sha256 = 'cf38e0e28c7e5605942c4a77755349b0145804a397af37eb1fb4c77cb237f635'   # ffmpeg-9.0.1.tar.xz, also published in THIRD_PARTY_NOTICES.md
$fingerprint = 'FCF986EA15E6E293A5644F10B4322F04D67658D8'                       # FFmpeg release signing key (https://ffmpeg.org/ffmpeg-devel.asc)
$here = $PSScriptRoot
$bash = Join-Path $Msys2 'usr\bin\bash.exe'
if (-not (Test-Path $bash)) { throw "MSYS2 not found at $Msys2. Install it from https://www.msys2.org/ (free) or pass -Msys2 <folder>." }
$missing = @('ucrt64\bin\gcc.exe', 'ucrt64\bin\nasm.exe', 'usr\bin\make.exe', 'usr\bin\gpg.exe', 'usr\bin\tar.exe', 'usr\bin\xz.exe') | Where-Object { -not (Test-Path (Join-Path $Msys2 $_)) }
if ($missing) {
    throw ("Missing in MSYS2: $($missing -join ', '). In an MSYS2 UCRT64 shell run: pacman -S --needed mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-nasm make diffutils gnupg tar xz")
}
New-Item -ItemType Directory -Force $WorkDir | Out-Null
$tar = Join-Path $WorkDir "ffmpeg-$version.tar.xz"
foreach ($f in @(@("ffmpeg-$version.tar.xz", $tar), @("ffmpeg-$version.tar.xz.asc", "$tar.asc"))) {
    if (-not (Test-Path $f[1])) { Invoke-WebRequest "https://ffmpeg.org/releases/$($f[0])" -OutFile $f[1] -UseBasicParsing }
}
$key = Join-Path $WorkDir 'ffmpeg-devel.asc'
if (-not (Test-Path $key)) { Invoke-WebRequest 'https://ffmpeg.org/ffmpeg-devel.asc' -OutFile $key -UseBasicParsing }
$hash = (Get-FileHash $tar -Algorithm SHA256).Hash.ToLower()
if ($hash -ne $sha256) { throw "SHA-256 of $tar is $hash, expected $sha256. Delete it and try again; do not build from an unverified source." }
Write-Host "SHA-256 of the source matches the pinned value."

function ToMsys([string]$p) { '/' + $p.Substring(0, 1).ToLower() + ($p.Substring(2) -replace '\\', '/') }
$env:MSYSTEM = 'UCRT64'; $env:CHERE_INVOKING = '1'
$env:PATH = "$Msys2\ucrt64\bin;$Msys2\usr\bin;$env:SystemRoot\system32"
$w = ToMsys $WorkDir
$gnupg = Join-Path $WorkDir 'gnupg-home'
if (Test-Path $gnupg) { Remove-Item $gnupg -Recurse -Force }
New-Item -ItemType Directory $gnupg | Out-Null
$check = @"
set -e
export GNUPGHOME=$(ToMsys $gnupg)
chmod 700 "`$GNUPGHOME"
gpg --batch --quiet --import $w/ffmpeg-devel.asc
gpg --batch --status-fd 1 --verify $w/ffmpeg-$version.tar.xz.asc $w/ffmpeg-$version.tar.xz 2>&1 | grep -q 'VALIDSIG $fingerprint'
echo SIGNATURE_OK
"@
$out = & $bash -l -c ($check -replace "`r", '') 2>&1
if (($out | Out-String) -notmatch 'SIGNATURE_OK') { throw "The OpenPGP signature of the source is not valid for the pinned FFmpeg key.`n$out" }
Write-Host "OpenPGP signature is valid for key $fingerprint."

$src = Join-Path $WorkDir "ffmpeg-$version"
if (-not (Test-Path $src)) { & $bash -l -c "cd $w && tar -xf ffmpeg-$version.tar.xz"; if ($LASTEXITCODE) { throw 'unpacking failed' } }
$script = ToMsys (Join-Path $here 'build-ffmpeg.sh')
& $bash -l -c "cd $(ToMsys $here) && ./build-ffmpeg.sh $w/ffmpeg-$version $w/build $w/out"
if ($LASTEXITCODE) { throw "build-ffmpeg.sh failed (exit $LASTEXITCODE)" }
$dlls = 'avcodec-63.dll', 'avutil-61.dll', 'swscale-10.dll'
$bin = Join-Path $here 'bin'
$gone = $dlls | Where-Object { -not (Test-Path (Join-Path $bin $_)) }
if ($gone) { throw "Not produced: $($gone -join ', ')" }
$dlls | ForEach-Object { Get-Item (Join-Path $bin $_) | Select-Object Name, Length }
Write-Host "Done: $bin"
