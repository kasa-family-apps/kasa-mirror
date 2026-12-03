<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# KASA Mirror — Third-Party Components and Licence Notices

This file ships inside every KASA Mirror package. The licence texts are in the `licenses` folder next to it.
(Türkçe özet: KASA Mirror'ın kendi kodu GPL-3.0-or-later ile lisanslıdır; birlikte dağıtılan üçüncü taraf bileşenler ve lisansları aşağıda listelenmiştir.)

## A. KASA Mirror's own code

| What | Where | Licence |
|---|---|---|
| Windows application | `kasamirror/*.py` in the source repository | **GPL-3.0-or-later** (full text: `LICENSE` in the repository, `licenses\GPL-3.0.txt` in the package) |
| Android device server | `server/src/dev/kasamirror/server/*.java` | **GPL-3.0-or-later** |
| Build scripts, installer script, measurement and test tools | `packaging/`, `tools/`, `docs/build_report.py` | **GPL-3.0-or-later** (tools and test scripts are not part of the installed program) |
| QR Code encoder for the wireless pairing code (ISO/IEC 18004; written for this project from the standard's rules, no library is shipped) | `kasamirror/arms/wireless/qrcode.py` | GPL-3.0-or-later |
| Texts and translations (15 interface languages) | `kasamirror/arms/language/locales/` | GPL-3.0-or-later |
| Interface icons (KEIS symbols) and file-type pictures drawn in code | `kasamirror/arms/icons/` | GPL-3.0-or-later, with no further restriction. KEIS (KASA Engraved Icon Set) is owned by KASA Family Apps; unpublished parts of the shared KEIS library are not part of this source and are not needed to build the program |
| Logo and app icon | `kasamirror/assets/` | The code licence does not cover the **KASA name and logos**, "KASA Mirror" included; they are handled separately (see `TRADEMARKS.md` in the repository). No trademark registration is claimed. The logo artwork was generated with an AI image model and edited by the owner. |

Copyright (C) 2026 KASA Family Apps (Emre Doğan). Every source file carries an `SPDX-License-Identifier: GPL-3.0-or-later` line.
KASA Mirror's mirroring system (device server, protocol, control, interface) was written for this project and is not derived from another mirroring project's code.

The complete corresponding source code of each released version is in the official KASA Mirror source repository, https://github.com/kasa-family-apps/kasa-mirror, in the tag that has the same number as the version. Building it is described in `BUILDING.md`.

## B. Third-party components distributed with the program

| Component | Version | Licence | Where in the package | Text |
|---|---|---|---|---|
| **Qt 6** and **PySide6 / Shiboken6** (Qt for Python) | 6.12.0 | LGPL-3.0 (Qt's open-source option; the commercial option is **not** used) | `_internal\PySide6\`: Qt6Core, Qt6Gui, Qt6OpenGL, Qt6OpenGLWidgets, Qt6Svg, Qt6Widgets, the matching `.pyd` modules and the plugins (platforms, styles, the ICO and JPEG image formats); `_internal\shiboken6\` | `licenses\LGPL-3.0.txt`, `licenses\GPL-3.0.txt` |
| **FFmpeg** libraries (libavcodec, libavutil, libswscale) | n9.0.1, KASA Mirror's own small build of the official, unmodified source | LGPL-2.1-or-later. Built with `--disable-gpl --disable-nonfree`; no libx264, libx265 or other GPL parts. Contains only the H.264 decoder, the scaler and Direct3D 11 / DXVA video decoding | `_internal\ffmpeg\avcodec-63.dll`, `avutil-61.dll`, `swscale-10.dll` (all three in the `ffmpeg` folder; the program loads them from there, and no second copy of `avutil-61.dll` is shipped in the top folder) | `licenses\LGPL-2.1.txt` (or LGPL-3.0) |
| **Python** runtime | 3.14.7 (`tags/v3.14.7:823f032`, 5 Aug 2026) | PSF License Version 2 (PSF LICENSE AGREEMENT FOR PYTHON 3.14.7, with the licences of Python's history) | `_internal\python314.dll` and the standard library | `licenses\Python-PSF-LICENSE.txt` (the licences of what the runtime incorporates are NOT in that file: see the next rows and `licenses\Python-bundled-components.txt`) |
| **PyInstaller** bootloader and loader modules | 6.x | GPL-2.0-or-later with the bootloader linking exception | inside `KASA Mirror.exe` | `licenses\PyInstaller-COPYING.txt` |
| **PyInstaller** run-time hooks and `_pyi_rth_utils` | 6.x | Apache-2.0 | inside `KASA Mirror.exe` | `licenses\Apache-2.0.txt`, `licenses\PyInstaller-COPYING.txt` |
| **Inno Setup** installer and uninstaller code | 6.x | Inno Setup License. Copyright (C) 1997-2026 Jordan Russell; portions Copyright (C) 2000-2026 Martijn Laan; https://jrsoftware.org/ | `KASA-Mirror-Setup.exe`, `unins000.exe` | `licenses\InnoSetup-LICENSE.txt` |
| **Python's bundled libraries** (official Python 3.14.7 build for Windows): bzip2 1.0.8 (`_bz2`), libffi 3.4.4 (`_ctypes`), libmpdec / mpdecimal 4.0.0 (`_decimal`), liblzma / xz 5.2.5 (`_lzma`), zlib-ng 2.2.4 (`zlib`), zstd 1.5.7 (`_zstd`), Expat 2.8.2 (`pyexpat`) | see left | bzip2 licence; MIT; BSD-2-Clause; public domain; zlib licence; BSD-3-Clause; MIT | `_internal\` | `licenses\Python-bundled-components.txt` (complete official texts; they are not in the PSF licence file) |
| **HACL\*** (formally verified hash code built into `python314.dll`: MD5, SHA-1, SHA-2, SHA-3, BLAKE2, HMAC for `hashlib` and `hmac`), upstream revision `8ba599b2f6c9701b3dc961db895b0856a2210f76` as vendored by CPython 3.14.7 | `python314.dll` | MIT (the generated C code; the upstream repository itself is Apache-2.0) | Copyright (c) 2016-2022 INRIA, CMU and Microsoft Corporation; Copyright (c) 2022-2023 HACL\* Contributors; the complete MIT text is in `licenses\Python-bundled-components.txt` |
| **Python's other incorporated software** (Mersenne Twister, SipHash24, strtod/dtoa, cfuhash, mimalloc, Unicode Character Database, sockets, cookie management and others) | `python314.dll`, `unicodedata.pyd`, the standard library | the licences Python itself publishes | the complete official text of each is in `licenses\Python-bundled-components.txt` |
| **Microsoft Visual C++ runtime** (`VCRUNTIME140*.dll`, `MSVCP140*.dll`, `api-ms-win-*.dll`, `ucrtbase.dll`) | — | Microsoft's redistributable terms, which allow shipping them with an application | `_internal\`, `_internal\PySide6\` | https://learn.microsoft.com/cpp/windows/redistributing-visual-cpp-files |

Python's `hashlib` and `hmac` use their own built-in implementations (HACL*, built into `python314.dll`, MIT licence; see the HACL* row above and `licenses\Python-bundled-components.txt`).

### B2. Components found inside the Qt libraries and the program's own executable

Qt 6.12.0 and the PyInstaller bootloader contain code of other projects. These were found by inspecting the files of the real package (`tools/licensetest.py` can repeat the check on a built package); each is distributed under its own licence, which allows use in this combination with the notice given here. Qt's documentation page "Licenses Used in Qt" and the `src/3rdparty` folders of the Qt source (available through section F) hold the complete lists and licence texts.

| Component | Found in | Licence | Notice |
|---|---|---|---|
| **FreeType** 2.15.0 (font rendering) | `Qt6Gui.dll` | FreeType Licence (FTL; BSD-style with a credit clause; also available under GPL-2.0) | Portions of this software are copyright © 2026 The FreeType Project (https://freetype.org). All rights reserved. This software is based in part on the work of the FreeType Team. |
| **HarfBuzz** 15.1.0 (text shaping) | `Qt6Gui.dll` | MIT ("Old MIT") | Copyright © Google, Inc., Behdad Esfahbod, Red Hat, Inc. and the other HarfBuzz authors; the full notice and the two paragraphs of the licence are in `licenses\Qt-bundled-components.txt`. |
| **PCRE2** 10.49 (regular expressions) | `Qt6Core.dll` | BSD-3-Clause with the PCRE2 exemption (SLJIT: BSD-2-Clause) | Copyright © University of Cambridge, Philip Hazel, Zoltan Herczeg; the full text is in `licenses\Qt-bundled-components.txt`. |
| **libpng** 1.6.58 as recorded by Qt 6.12.0 (PNG images; the shipped binary reports 1.6.59) | `Qt6Gui.dll` | libpng licence / PNG Reference Library License version 2 | Copyright (c) the PNG Reference Library Authors, Cosmin Truta, Glenn Randers-Pehrson and the other contributors named in the licence. The complete licence with its whole disclaimer is in `licenses\Qt-third-party-licenses.txt` (libpng section). |
| **libjpeg-turbo** 3.2.0 as recorded by Qt 6.12.0 (JPEG images: the small pictures of the file window) | `PySide6\plugins\imageformats\qjpeg.dll` | IJG licence and BSD 3-Clause licence (IJG AND BSD-3-Clause) | Copyright (C) 2009-2026 D. R. Commander and the other contributors, 1991-1998 Thomas G. Lane, 1991-2020 Thomas G. Lane and Guido Vollbeding, and the others named in the licence. The complete licence texts as shipped in Qt 6.12.0 are in `licenses\libjpeg-turbo-licenses.txt`. |
| **zlib** 1.3.2 | `KASA Mirror.exe` (PyInstaller bootloader); also used by libpng inside `Qt6Gui.dll` | zlib licence | Copyright (C) 1995-2026 Jean-loup Gailly and Mark Adler. The complete licence with its whole disclaimer is in `licenses\Qt-third-party-licenses.txt` (zlib section). |

The notices FreeType, HarfBuzz and PCRE2 require for binary distributions are reproduced in `licenses\Qt-bundled-components.txt`. The other components of the two Qt modules that carry them (QtCore, QtGui) are listed in section B3. The full licence texts of libpng, zlib, FreeType (FTL, zlib, BDF and PCF parts), double-conversion, MD4C, Pixman, TinyCBOR, RFC 6234 SHA-2, Easing Equations, Adobe Glyph List, the Vulkan, D3D12 and MiniEngine components, the Khronos headers, the sRGB profile, the Imlib2-derived scaling code and SHA-3 are copied unchanged from the official Qt 6.12.0 source (tag v6.12.0, `src/3rdparty` and the `src/corelib` and `src/gui` folders) into `licenses\Qt-third-party-licenses.txt`; for the components Qt records without a licence file (BLAKE2, MD4, MD5, SHA-1, SipHash, Wintab, Emoji Segmenter, tl::expected, Apache Tika) that file quotes Qt's attribution record. Qt's records give libpng 1.6.58, zlib 1.3.2 and the other versions listed there; the shipped binaries report slightly newer FreeType, HarfBuzz, libpng and PCRE2, with the same licences.

### B3. Other components Qt documents for the modules shipped here

Qt's documentation ("Licenses Used in Qt", Qt 6.12) lists these third-party components in QtCore and QtGui. Qt asks that only the components actually shipped are acknowledged; the modules are shipped, so the components are named here. Presence was confirmed by inspecting the binaries for TinyCBOR, BLAKE2, SHA-3 (Keccak), the Emoji Segmenter, the Vulkan and Direct3D 12 memory allocators, Wintab and the Adobe Glyph List; the rest follow from Qt's own list for the compiled module and were not each confirmed by inspection. Their copyright lines and licence texts are in the Qt source (`src/3rdparty/*`, section F) and in Qt's attribution pages.

| Module | Components (licence) |
|---|---|
| QtCore | zlib (zlib); double-conversion (BSD-3-Clause); BLAKE2 (CC0-1.0 or Apache-2.0); SHA-3 / Keccak (CC0-1.0, brg_endian BSD-2-Clause); SHA-384/512 (BSD-3-Clause); MD4, MD5, SHA-1 (public domain); SipHash (CC0-1.0); TinyCBOR (MIT); tl::expected (CC0-1.0); Easing Equations by Robert Penner (BSD-3-Clause); Unicode Character Database and CLDR (Unicode licence); Apache Tika MIME definitions (Apache-2.0); PCRE2 and SLJIT (above) |
| QtGui | FreeType and its rasterizer, BDF/PCF support and zlib (FTL or GPL-2.0; MIT; zlib); HarfBuzz (MIT); libpng (libpng licence / PNG Reference Library licence v2); MD4C (MIT); Pixman (MIT); Adobe Glyph List (BSD-3-Clause); Smooth Scaling Algorithm (BSD-2-Clause and Imlib2 licence); DejaVu fonts (Bitstream Vera Font Licence); Emoji Segmenter (Apache-2.0); Vulkan Memory Allocator, D3D12 Memory Allocator, D3D12 mipmap generator, OpenGL headers, WebGradients (MIT); Vulkan API registry (Apache-2.0 or MIT); sRGB ICC profile (International Color Consortium licence); Wintab API (LCS-Telegraphics licence) |
| QtWidgets, QtSvg, QtOpenGL, QtOpenGLWidgets | Qt's list names no third-party component for them |

The Inno Setup language files `packaging/languages/ChineseSimplified.isl` and `Indonesian.isl` were prepared for KASA Mirror's installer in the format of Inno Setup's own translations; their text is compiled into the Setup.

**Device server** (`kasamirror-server.jar`, installed in `_internal\kasamirror\assets\`): it uses only Android's own system interfaces and contains no third-party library. It was built with **D8 9.2.4-dev** (Android SDK Build-Tools 37.0.0; build `084a89126ae0596c599143df57a654646af28313`, which D8 records inside the DEX file). The only code of the R8 project in it is one small annotation class that D8 adds (`com.android.tools.r8.annotations.LambdaMethod`). R8/D8 is under the 3-clause BSD licence of the R8 project (Copyright (c) 2016, the R8 project authors); the complete, unchanged text taken from the R8 repository at that very commit is in `licenses\R8-LICENSE.txt`.

## C. A component that is not distributed: adb

**Android SDK Platform-Tools (adb)** is **not** shipped with KASA Mirror. The Android SDK License Agreement (https://developer.android.com/studio/terms, section 3.4) restricts redistribution. After the user has read and accepted that agreement, the program downloads the package from Google's server (`dl.google.com`, only that host, over HTTPS validated by Windows) and checks the size and the SHA-1 against Google's catalogue (a same-origin integrity check: the catalogue offers no stronger checksum and SHA-1 is weak, so it is NOT presented as an independent verification), unpacks it with limits, and verifies Windows' digital signature (publisher Google LLC, with the revocation status of the certificate chain) of `adb.exe` and its two DLLs and that `adb.exe` starts, BEFORE it replaces any adb copy that was installed earlier (the old copy is only set aside and is put back if anything fails). The acceptance is recorded in `%LOCALAPPDATA%\KASA Mirror\platform-tools\KASA-MIRROR-ACCEPTED.json`.

## D. Used only during development (not distributed, not imported by the program)

Build, measurement and test tools are not part of any KASA Mirror package. They are listed in `packaging/DEVELOPMENT-TOOLS.md` in the source repository.

## E. LGPL obligations and how they are met

Qt, PySide6 and FFmpeg are used under the LGPL. This is how each duty is met:

1. **Dynamic linking.** These libraries are separate DLL / PYD files in the installation folder; nothing is merged into one file.
2. **Notice and licence text.** This file and `licenses\LGPL-3.0.txt`, `GPL-3.0.txt` and `LGPL-2.1.txt` are in every package. The installer states that the program uses Qt (LGPL-3.0) and FFmpeg (LGPL-2.1+).
3. **Source code.** The source of the LGPL libraries is available (written offer, section F).
4. **Replaceability.** You may use the program with your own modified, interface-compatible builds of Qt / PySide6 (`_internal\PySide6\`, `_internal\shiboken6\`) and FFmpeg (`_internal\ffmpeg\`) of the same version. KASA Mirror itself does not lock, signature-check or hash-check these files. How you do it depends on the copy you have:
   - **A copy installed by the KASA Mirror Setup, or a program folder you built from the source:** these are ordinary files in the program folder. Close KASA Mirror, replace them and start it again.
   - **The Microsoft Store edition:** Windows keeps the installed files of a Store package read-only and does not start a package whose files have been changed, so the libraries **cannot** be replaced inside that installation. Instead, take the complete source of the same version (section A), build the program folder as described in `BUILDING.md`, section 4, put your libraries into that folder and run it. This needs only free tools and no key, account or approval from us. The built program uses the same settings folder as the installed one; close the Store copy first, because only one KASA Mirror runs at a time.

   Nothing in the licence of KASA Mirror forbids modifying the program or these libraries, rebuilding it, or reverse engineering for debugging such modifications.
5. **No restriction of LGPL rights.** Your rights under the LGPL (use, modify, distribute) are not limited for these libraries.

KASA Mirror itself is GPL-3.0-or-later. Qt (LGPL-3.0), FFmpeg (LGPL-2.1-or-later), the Python runtime (PSF) and the other components above are licences that may be combined with GPL-3.0 in one program. The PyInstaller bootloader's GPL exception allows the bundle.

## F. Written offer of source code

The complete source code of the LGPL libraries distributed in this package (Qt 6.12, PySide6 6.12.0, FFmpeg n9.0.1) is given to anyone for at least **3 years** from the date you received this software, from these addresses:

- PySide6 6.12.0: https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.12.0-src/ and https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.0
- Qt 6.12: https://download.qt.io/official_releases/qt/6.12/
- FFmpeg n9.0.1 (official, unmodified source): https://ffmpeg.org/releases/ffmpeg-9.0.1.tar.xz (SHA-256 `cf38e0e28c7e5605942c4a77755349b0145804a397af37eb1fb4c77cb237f635`, signing key FCF9 86EA 15E6 E293 A564 4F10 B432 2F04 D676 58D8) and https://github.com/FFmpeg/FFmpeg/tree/n9.0.1
- KASA Mirror's FFmpeg build script and settings (`--disable-everything` plus only the H.264 decoder, swscale and the D3D11 / DXVA2 hwaccels; `--disable-gpl --disable-nonfree`): `packaging/ffmpeg/build-ffmpeg.sh` (and its Windows wrapper `build-ffmpeg.ps1`, which downloads and verifies the official source) in the KASA Mirror source repository, https://github.com/kasa-family-apps/kasa-mirror.

The addresses were checked when this document was prepared. If they change, the distributor must provide the same source another way.

## G. A note on codecs

A software licence is not a patent licence. KASA Mirror decodes the H.264 video that the user's own phone produces and writes the phone's own AAC audio into MP4 files; it ships no H.264 or AAC encoder. Laws about video and audio codecs differ between countries and this notice does not grant or replace any such rights.
