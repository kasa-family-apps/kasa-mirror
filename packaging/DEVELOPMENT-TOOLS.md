<!-- SPDX-License-Identifier: GPL-3.0-or-later -->
# KASA Mirror — tools used only during development

These tools build, measure and test KASA Mirror. They are not distributed with the program and the program does not import them. Parts of PyInstaller and Inno Setup that do end up in the shipped files are listed in `THIRD_PARTY_NOTICES.md`.

| Tool | Version | Licence | Used by |
|---|---|---|---|
| NumPy | 2.5.4 | BSD-3-Clause (with 0BSD, MIT, Zlib, CC0-1.0 parts) | measurement scripts in `tools/` only |
| Pillow | 13.0.0 | MIT-CMU | scripts in `tools/` (screenshots, sharpness), logo generation |
| markdown | 3.11.3 | BSD-3-Clause | `tools/build_privacy_page.py` |
| segno | 1.6.6 | BSD-3-Clause | `tools/wirelesstest.py` (reference QR encoder used only to check the program's own) |
| opencv-python-headless | 5.1.0.95 | Apache-2.0 (the wheel also contains FFmpeg and other libraries under their own licences) | `tools/wirelesstest.py` (QR decoder used only to read the drawn code back) |
| PyAV | 19.0.2 | BSD-3-Clause | `tools/decodecompare.py`, `tools/colorcheck.py` (reference decoder). **The program does not use PyAV.** Its ready-made Windows wheel is linked with GPL libraries (libx264, libx265), which is why it is never shipped |
| PyInstaller, pyinstaller-hooks-contrib, Inno Setup 6 (as build tools) | 6.x / 2026.10 / 6.x | see section B of `THIRD_PARTY_NOTICES.md` for the parts that end up in the shipped files; the contributed hooks have their own licences | building the package and the Setup |
| JDK (OpenJDK, GPLv2 + Classpath Exception), Android SDK build-tools and `android.jar` | — | GPLv2+CE / Android SDK License Agreement | building the device server only |
