# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""A Store copy keeps its settings, adb and caches in its own package data area, apart from a Setup copy; both copies declare per-monitor DPI awareness. No phone, no adb,
a temporary data folder. Run: python tools/storedatatest.py"""
import os
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

base = Path(tempfile.mkdtemp(prefix="kasa-test-"))
os.environ["LOCALAPPDATA"] = str(base)
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QSettings, Qt  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from kasamirror.arms.updates import channel  # noqa: E402
from kasamirror.arms.viewer import ViewerArm  # noqa: E402
from kasamirror.host import adb, package, picture_cache, userdata  # noqa: E402

app = QApplication([])
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


setup = base / "KASA Mirror"
setup.mkdir()
(setup / "settings.ini").write_text("[appearance]\ntheme=dark\n", encoding="utf-8")
(setup / "platform-tools").mkdir()
(setup / "platform-tools" / "adb.exe").write_bytes(b"setup copy's adb")
snapshot = lambda: {p.relative_to(setup).as_posix(): p.read_bytes() for p in setup.rglob("*") if p.is_file()}
before = snapshot()

# ---- the Setup copy (and a run from the source): as it always was
check("this test process is not packaged: Windows says so", package.family_name() == "" and not package.packaged())
check("a Setup copy keeps its data in %LOCALAPPDATA%\\KASA Mirror", userdata.data_dir() == setup and adb.app_adb_dir() == setup / "platform-tools" and channel.install_channel() == "github")
ViewerArm.prepare()
check("... and leaves Qt's shader cache as it was", not app.testAttribute(Qt.ApplicationAttribute.AA_DisableShaderDiskCache))

# ---- the Store copy
FAMILY = "KASAFamilyApps.KASAMirror_8m73z84y3194r"
package.family_name, package.packaged = (lambda: FAMILY), (lambda: True)
own = base / "Packages" / FAMILY / "LocalState"
check("a Store copy keeps its data in its own package area", userdata.data_dir() == own and userdata.settings_file() == own / "settings.ini", str(userdata.data_dir()))
check("... also when the folder is asked for a given environment (the way adb is looked for)", adb.app_adb_dir({"LOCALAPPDATA": str(base)}) == own / "platform-tools" and picture_cache.folder() == own / "cache" / "textures")
check("... and knows it is the Store's", channel.install_channel() == "store")
found = adb.find_adb({"LOCALAPPDATA": str(base), "PATH": ""})
check("the Setup copy's adb is not looked at by a Store copy", found is None, str(found))
s = QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)
check("a Store copy starts without the Setup copy's settings", s.value("appearance/theme") is None)
s.setValue("appearance/theme", "light")
s.sync()


def draw():
    picture = QImage(8, 8, QImage.Format.Format_RGB32)
    picture.fill(0x123456)
    return picture


picture_cache.kept("probe", 1, 8, 8, draw)
check("settings and kept pictures are written to its own area", (own / "settings.ini").is_file() and any((own / "cache" / "textures").glob("probe-*.png")))
ViewerArm.prepare()
check("... and Qt writes no shader cache beside the other copy's data", app.testAttribute(Qt.ApplicationAttribute.AA_DisableShaderDiskCache))
check("nothing in the Setup copy's folder was added, changed or removed", snapshot() == before)

# ---- the DPI declaration, one manifest for both packages
ns = "{http://schemas.microsoft.com/SMI/2016/WindowsSettings}"
tree = ET.parse(ROOT / "packaging" / "app.manifest")
aware = [e.text for e in tree.iter(ns + "dpiAwareness")]
level = [e.get("level") for e in tree.iter("{urn:schemas-microsoft-com:asm.v3}requestedExecutionLevel")]
check("the program's manifest declares per-monitor (v2) DPI awareness and asks for no administrator rights", aware == ["PerMonitorV2, PerMonitor"] and level == ["asInvoker"], f"{aware} {level}")
check("the build recipe uses that manifest", 'manifest=str(ROOT / "packaging" / "app.manifest")' in (ROOT / "packaging" / "kasamirror.spec").read_text(encoding="utf-8"))
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
