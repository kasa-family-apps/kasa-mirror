# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Compiles kasamirror.cs into kasamirror.exe with the C# compiler that is part of Windows (.NET Framework 4):  build(folder, "1.2.3") -> the program's path."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
CSC = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "Microsoft.NET" / "Framework64" / "v4.0.30319" / "csc.exe"


def build(folder: Path, version: str) -> Path:
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    numbers = folder / "version.cs"
    numbers.write_text(f'[assembly: System.Reflection.AssemblyVersion("{version}.0")]\n[assembly: System.Reflection.AssemblyInformationalVersion("{version}")]\n', encoding="ascii")
    out = folder / "kasamirror.exe"
    subprocess.run([str(CSC), "/nologo", "/target:exe", "/platform:x64", "/optimize+", "/warnaserror+", "/codepage:65001", f"/out:{out}",
                    f"/win32icon:{HERE.parent.parent / 'kasamirror' / 'assets' / 'icon.ico'}", str(HERE / "kasamirror.cs"), str(numbers)], check=True)
    return out
