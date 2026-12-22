# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
# PyInstaller recipe: a folder build (onedir), so the Qt and FFmpeg libraries stay as separate, replaceable DLLs (LGPL).
import sys
from pathlib import Path

ROOT = Path(SPECPATH).parent
import PySide6
QT = Path(PySide6.__file__).parent

# The H.264 decoder loads KASA Mirror's own small LGPL FFmpeg build (H.264 decoder, scaler, Direct3D 11 video decoding; made by packaging/ffmpeg/build-ffmpeg.sh)
# from a folder of its own beside the program (see kasamirror/arms/link/ffdecode.py). PySide6's big FFmpeg (for Qt Multimedia, which is not used) stays out.
FFMPEG = ROOT / "packaging" / "ffmpeg" / "bin"
ffmpeg = [(str(FFMPEG / n), "ffmpeg") for n in ("avcodec-63.dll", "avutil-61.dll", "swscale-10.dll")]

# the `kasamirror` command of a Setup installation: a small program that hands its command line on untouched (packaging/command/kasamirror.cs); host/command_path.py puts it into bin
sys.path[:0] = [str(ROOT), str(ROOT / "packaging" / "command")]
from build_command import build as build_command
from kasamirror import __version__
COMMAND = build_command(Path(workpath) / "command", __version__)

a = Analysis(
    [str(ROOT / "packaging" / "launcher.py")],
    pathex=[str(ROOT)],
    binaries=ffmpeg,
    datas=[
        (str(COMMAND), "command"),
        (str(ROOT / "kasamirror" / "assets" / "icon.ico"), "kasamirror/assets"),
        (str(ROOT / "kasamirror" / "assets" / "logo-256.png"), "kasamirror/assets"),
        (str(ROOT / "kasamirror" / "assets" / "logo-1024.png"), "kasamirror/assets"),
        (str(ROOT / "kasamirror" / "assets" / "engraved-dark.png"), "kasamirror/assets"),      # the engraved logo behind the device cards, finished (made by tools/make_engraved.py from logo-retro.webp)
        (str(ROOT / "kasamirror" / "assets" / "engraved-light.png"), "kasamirror/assets"),
        (str(ROOT / "kasamirror" / "assets" / "privacy"), "kasamirror/assets/privacy"),      # the privacy policy texts (Markdown, read offline)
        (str(ROOT / "kasamirror" / "arms" / "language" / "locales"), "kasamirror/arms/language/locales"),      # the 15 language catalogues (JSON)
        (str(ROOT / "kasamirror" / "arms" / "language" / "names.json"), "kasamirror/arms/language"),            # the 15 x 15 language-name table
        (str(ROOT / "server" / "kasamirror-server.jar"), "kasamirror/assets"),    # the Android server
    ],
    hiddenimports=["PySide6.QtSvg", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets"],
    excludes=["tkinter", "unittest", "pydoc", "numpy", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml",
              "PySide6.QtQuick", "PySide6.QtPdf", "PySide6.QtNetwork", "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtCharts",
              "PySide6.QtDataVisualization", "PySide6.QtSql", "PySide6.QtTest",
              "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtBluetooth", "PySide6.QtSensors", "PySide6.QtNfc",
              "ssl", "_ssl", "_hashlib"],
    noarchive=False,
)
# Package size (PAKET-BOYUTU-01): parts of Qt that this widgets application never uses are left out. Nothing here is loaded by KASA Mirror:
# OpenGL only for the graphics-card picture (QtOpenGL, QtOpenGLWidgets; no software OpenGL: opengl32sw.dll is left out, a computer without an OpenGL 3.3 driver
# keeps the processor path), no QML/Quick/PDF/virtual keyboard, no TLS backends of Qt (the only Internet
# access is Windows' WinHTTP, host/winhttp.py), no Qt translations (the program has its own 15 language catalogues), no unused image formats and
# platform plugins. Qt's network library is not used at all (the one running instance is kept with Windows' own named mutex and event, instancetest); the SVG image-format and icon-engine plugins are not
# loaded either, the program draws its icons with QSvgRenderer directly (QtSvg stays). OpenSSL is not shipped at all (OPENSSL-KALDIR-01): the program, Qt and FFmpeg do not use it (import tables of every binary, the whole phone-free suite with ssl, _ssl and _hashlib blocked: opensslfreetest);
# Python's hashlib then uses its own built-in digests (_md5, _sha1, _sha2, _sha3, _blake2) and hmac its built-in _hmac.
import os
DROP = {"opengl32sw.dll", "Qt6Quick.dll", "Qt6Qml.dll", "Qt6QmlModels.dll", "Qt6QmlMeta.dll", "Qt6QmlWorkerScript.dll", "Qt6Pdf.dll",
        "Qt6VirtualKeyboard.dll", "libssl-3-x64.dll", "libcrypto-3-x64.dll", "libssl-3.dll", "libcrypto-3.dll",
        "qdirect2d.dll", "qminimal.dll", "qoffscreen.dll", "qtuiotouchplugin.dll", "qtvirtualkeyboardplugin.dll", "qnetworklistmanager.dll",
        "qcertonlybackend.dll", "qopensslbackend.dll", "qschannelbackend.dll",
        "Qt6Network.dll", "qsvg.dll", "qsvgicon.dll", "qgif.dll", "qicns.dll", "qpdf.dll", "qtga.dll", "qtiff.dll", "qwbmp.dll", "qwebp.dll"}      # (qwebp: nothing in the program reads WebP: 566 KB and one more third-party library less; qjpeg.dll is KEPT: the file window shows the phone's JPEG photos as small pictures, DOSYA-GORUNUM-01, 593 KB)
# avutil-61.dll: the program loads KASA Mirror's own FFmpeg from the "ffmpeg" folder by full path (ffdecode.py) and that copy is the one avcodec uses; PyInstaller's dependency scan
# also put an identical copy in the top folder (1.1 MB twice). Only the top-level copy is dropped.
a.binaries = [b for b in a.binaries if os.path.basename(b[0]) not in DROP and b[0].replace("\\", "/") != "avutil-61.dll"]
a.datas = [d for d in a.datas if "translations" not in d[0].replace("\\", "/").split("/")]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="KASA Mirror", console=False,
          icon=str(ROOT / "kasamirror" / "assets" / "icon.ico"), version=str(ROOT / "packaging" / "version_info.txt"),
          manifest=str(ROOT / "packaging" / "app.manifest"))      # DPI awareness declared (Setup and Store package alike)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="KASA Mirror")
