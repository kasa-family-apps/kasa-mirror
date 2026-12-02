# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
# Builds the Android server (dex inside a jar, ready for app_process): server\kasamirror-server.jar
#   powershell -ExecutionPolicy Bypass -File server\build.ps1 [-OutJar <path>]
# Developer tools only (never needed by end users): a JDK with javac (JAVA_HOME, PATH or Android Studio's bundled JBR) and an
# Android SDK (ANDROID_HOME / ANDROID_SDK_ROOT, else %LOCALAPPDATA%\Android\Sdk) with a platform android.jar and build-tools (d8).
param([string]$OutJar = '')
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not $OutJar) { $OutJar = Join-Path $root 'kasamirror-server.jar' }

function Fail([string]$what) { throw "server build: $what" }

# --- Android SDK
$sdk = @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, (Join-Path $env:LOCALAPPDATA 'Android\Sdk')) |
    Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
if (-not $sdk) { Fail 'Android SDK not found. Set ANDROID_HOME (or install it through Android Studio).' }
$platforms = Join-Path $sdk 'platforms'
$androidJar = $null
if (Test-Path -LiteralPath $platforms) {
    $androidJar = Get-ChildItem $platforms -Directory | Where-Object { $_.Name -match '^android-(\d+)$' } |
        Sort-Object { [int]($_.Name -replace '\D', '') } -Descending |
        ForEach-Object { Join-Path $_.FullName 'android.jar' } | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}
if (-not $androidJar) { Fail "no platforms\android-N\android.jar under $sdk (install an Android SDK Platform)." }
$buildTools = Get-ChildItem (Join-Path $sdk 'build-tools') -Directory -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -Last 1
if (-not $buildTools) { Fail "no build-tools under $sdk (install Android SDK Build-Tools)." }
$d8 = Join-Path $buildTools.FullName 'lib\d8.jar'
if (-not (Test-Path -LiteralPath $d8)) { Fail "d8.jar not found in $($buildTools.FullName)." }

# --- JDK
$javac = $null
if ($env:JAVA_HOME -and (Test-Path -LiteralPath (Join-Path $env:JAVA_HOME 'bin\javac.exe'))) { $javac = Join-Path $env:JAVA_HOME 'bin\javac.exe' }
if (-not $javac) { $javac = (Get-Command javac -ErrorAction SilentlyContinue).Source }
if (-not $javac) {
    $studio = Join-Path $env:ProgramFiles 'Android\Android Studio\jbr\bin\javac.exe'
    if (Test-Path -LiteralPath $studio) { $javac = $studio }
}
if (-not $javac) { Fail 'javac not found. Install a JDK or Android Studio, or set JAVA_HOME.' }
$java = Join-Path (Split-Path $javac) 'java.exe'

$out = Join-Path ([IO.Path]::GetTempPath()) ("kasamirror-server-build-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory $out | Out-Null
try {
    $sources = Get-ChildItem (Join-Path $root 'src') -Recurse -Filter *.java | ForEach-Object { $_.FullName }
    & $javac --release 8 -Xlint:-options -classpath $androidJar -d "$out\classes" $sources
    if ($LASTEXITCODE -ne 0) { Fail 'javac failed' }
    $classes = Get-ChildItem "$out\classes" -Recurse -Filter *.class | ForEach-Object { $_.FullName }
    & $java -cp $d8 com.android.tools.r8.D8 --min-api 29 --lib $androidJar --output $OutJar $classes
    if ($LASTEXITCODE -ne 0) { Fail 'd8 failed' }
    Write-Host "Built $OutJar (SDK $sdk, $(Split-Path (Split-Path $androidJar) -Leaf), build-tools $($buildTools.Name), javac $javac)"
} finally {
    Remove-Item $out -Recurse -Force -ErrorAction SilentlyContinue
}
