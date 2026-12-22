<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# Building KASA Mirror from source

Users do not need any of this: they use the released app from the Microsoft Store (an unsigned standalone Setup is also available on GitHub Releases). The build uses free tools and official sources. The public source contains no prebuilt binaries: the FFmpeg libraries and the phone helper are built from source.

These steps use the build scripts in the repository. Independent reproduction of the current source build on a second clean computer has not been confirmed.

## 1. Tools

| For | Tool | Source |
|---|---|---|
| PC application | Python 3.14, 64-bit | https://www.python.org/downloads/ |
| Run-time package | `py -m pip install -r requirements.txt` (PySide6 6.12.0) | PyPI |
| Packaging | `py -m pip install -r requirements-build.txt` (PyInstaller) | PyPI |
| FFmpeg libraries | MSYS2; in an MSYS2 UCRT64 shell: `pacman -S --needed mingw-w64-ucrt-x86_64-gcc mingw-w64-ucrt-x86_64-nasm make diffutils gnupg tar xz` | https://www.msys2.org/ |
| Phone helper | A JDK with `javac`, and an Android SDK with a platform (`android.jar`) and build-tools (`d8`) | https://developer.android.com/studio |
| `kasamirror` command | the C# compiler that is part of Windows (.NET Framework 4); nothing to install | |
| Setup | Inno Setup 6 | https://jrsoftware.org/isinfo.php |
| Microsoft Store package (MSIX) | Windows 10/11 SDK (`makeappx.exe` and `makepri.exe`) | https://developer.microsoft.com/windows/downloads/windows-sdk/ |
| Optional measurement tools | `py -m pip install -r requirements-dev.txt` | PyPI |

The tools used only for building, measuring and testing, with their versions and licences, are listed in [packaging/DEVELOPMENT-TOOLS.md](packaging/DEVELOPMENT-TOOLS.md). None of them is part of the program.

## 2. Get the source

```powershell
git clone https://github.com/kasa-family-apps/kasa-mirror.git kasa-mirror
```

```powershell
cd kasa-mirror
```

## 3. Build

Run from the repository folder, in this order.

**FFmpeg libraries.** Downloads the official FFmpeg 9.0.1 source, checks its SHA-256 and OpenPGP signature, and builds a small LGPL configuration (`--disable-gpl --disable-nonfree`: H.264 decoder, scaler, Direct3D 11 / DXVA2). Output: three DLLs in `packaging\ffmpeg\bin\`.

```powershell
powershell -ExecutionPolicy Bypass -File packaging\ffmpeg\build-ffmpeg.ps1
```

**Phone helper.** Output: `server\kasamirror-server.jar`.

```powershell
powershell -ExecutionPolicy Bypass -File server\build.ps1
```

**Program folder and Setup.** Output: `build\installer\KASA-Mirror-Setup.exe`.

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_installer.ps1
```

**Microsoft Store package (MSIX).** Do the FFmpeg and phone helper steps above first. The script builds the same program folder as the Setup (PyInstaller) and packs it with the package identity that Partner Center issued for the product (the identity is part of every package and is not a secret). It installs, signs and uploads nothing. Output: `build\msix\KASA-Mirror_<version>_x64.msix`. A package you build yourself is unsigned, so Windows does not install it until you sign it with your own certificate, and it is not the Store package (the Store signs its own package after certification).

```powershell
powershell -ExecutionPolicy Bypass -File packaging\msix\build_msix.ps1
```

Version 1.2.0 adds the `kasamirror` command alias and local agent tools. A developer-mode registration of the unpacked MSIX has been used to check the alias; this is not installation or certification of the Store-signed package. The latter must be checked separately. Do not treat a local registration as Store acceptance.

### Run from source

After the first two build steps:

```powershell
py -m pip install -r requirements.txt
```

```powershell
py -m kasamirror
```

## 4. Replacing the LGPL libraries

Qt/PySide6 and FFmpeg stay separate DLL files. You may use your own modified, interface-compatible builds of the same version. A copy installed by the Setup can be changed in place. The files of a Microsoft Store installation are read-only, so with that edition you build your own program folder from the source of the same version (check out its tag) and change the libraries there.

Build the program folder (Inno Setup is not needed). Do the FFmpeg and phone helper steps of section 3 first and install the packages of section 1, then:

```powershell
py packaging\version_tool.py --write
```

```powershell
py -m PyInstaller packaging\kasamirror.spec --noconfirm --distpath build\dist --workpath build\work
```

The program is now in `build\dist\KASA Mirror\`. Put your libraries into it and start `KASA Mirror.exe` from that folder:

| Library | Replace in `build\dist\KASA Mirror\` |
|---|---|
| FFmpeg (`avcodec-63.dll`, `avutil-61.dll`, `swscale-10.dll`) | `_internal\ffmpeg\` |
| Qt and PySide6 | `_internal\PySide6\` and `_internal\shiboken6\` |

Instead of replacing files afterwards you can build with your libraries: `packaging\ffmpeg\build-ffmpeg.sh` is the FFmpeg recipe (its libraries go to `packaging\ffmpeg\bin\`), and the packaging step takes the PySide6 that is installed in your Python. Only one KASA Mirror runs at a time, so close an installed copy first; your build uses the same settings folder.

## 5. Version number

Edit only `__version__` in `kasamirror\__init__.py`. The build script updates the derived files.

```powershell
py packaging\version_tool.py --check
```

## 6. Checks

Choose the checks that belong to your change; the whole suite is not needed for every small change. Run phone-free checks through `tools\nophone.py`, which puts a stand-in in place of adb so that no real phone can be reached. Give it the names of the checks:

```powershell
py tools\nophone.py architecture_check languagetest
```

Without names, `nophone.py` runs its whole phone-free list (some checks depend on the computer's fonts and display or need `requirements-dev.txt`). Scripts that need a real device are listed as not run; start them only on purpose, with the device owner's permission.

Relevant phone-free checks include `agenttest`, `integrationstest`, `agentfilestest`, `agentlooktest`, `menusynctest`, `menupolishtest`, `installercheck`, `uninstalldatatest`, `privacytest` and `privacypagetest`. The separate `agentphonetest`, `clipboardtest`, `qualitytest` and `autoqualitytest` require a real phone; do not run them as phone-free tests. Check the current runner's supported list before running named checks. These names do not constitute a passing result.

## 7. Automatic build

`.github/workflows/build-setup.yml` is a manually started workflow that builds the Setup on a GitHub Windows runner and keeps it as a temporary artifact (7 days). It publishes no release, signs nothing and uses no secret. The workflow has not been run yet.

## 8. Signing

The recommended Windows release is the **Microsoft Store edition**: the Store signs its own package after certification. A standalone Setup (`KASA-Mirror-Setup.exe`) is also published on GitHub Releases, with the same version and features; it is **unsigned**, is never presented as signed, and is published with its SHA-256 checksum. The project applied to the free code-signing programme of the SignPath Foundation, which declined the application on 3 December 2026 (insufficient public recognition); no paid signing service will be used. Local build output is not an official release. Certificates and private keys must never be committed.

The workflow `.github/workflows/build-setup.yml` builds and tests the unsigned Setup only; it has no signing step and needs no secret.

## 9. Licences

KASA Mirror's source, including these build scripts, is licensed under GPL-3.0-or-later (`LICENSE`). If you distribute a build, changed or unchanged, the GPL requires you to make the corresponding source available under its terms and to keep the notices. Third-party components keep their own licences, including the replaceable LGPL libraries; see `THIRD_PARTY_NOTICES.md`. The icon code in `kasamirror/arms/icons/` (KEIS, owned by KASA Family Apps) is part of that GPL source, with no added restriction; unpublished parts of the shared KEIS library remain private and are not needed to build. The KASA name and logos are not covered by the code licence and are handled separately (`TRADEMARKS.md`); no trademark registration is claimed. adb is not distributed with the program.
