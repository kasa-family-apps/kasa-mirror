# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Appearance choice: Windows default, light, dark, remembered; menu entries; readable text. Uses a temporary settings folder."""
import os, sys, tempfile
from pathlib import Path
tmp = tempfile.mkdtemp(prefix="kasa_theme_")
os.environ["LOCALAPPDATA"] = tmp                       # the app's own settings go here, never to the real profile
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings
from kasamirror.arms.language import LanguageArm
from kasamirror.arms.workspace import WorkspaceArm
from kasamirror.arms.workspace import theme
from kasamirror.ports import Device

fails = []
def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else "")); 
    if not ok: fails.append(name)

app = QApplication([])
from kasamirror.arms.icons import IconsArm  # noqa: E402

IconsArm()                                  # every icon of the program comes from the icon arm (the brain makes it in the real program)
import tempfile
_s = QSettings(tempfile.mkdtemp() + "/lang.ini", QSettings.Format.IniFormat); _s.setValue("language/code", "tr"); _s.setValue("language/explicit", True)
ws = WorkspaceArm(LanguageArm(_s)); ws.apply_look(app); ws.set_devices([Device("SERIAL1", "device", "Test-Model", "Test cihazı", 36, "phone")])
look = ws.look
check("default is Retro Walnut 98", look.mode == theme.WALNUT)
# "Windows ayarını kullan": the palette must be the one of the scheme Windows reports (the app no longer lets a test
# override it: the Look hands the scheme back to Windows). Same check twice, also after a manual choice and back.
def follows_windows():
    windows_dark = app.styleHints().colorScheme() == Qt.ColorScheme.Dark
    window_light = app.palette().color(QPalette.ColorRole.Window).lightness()
    return (window_light < 80) if windows_dark else (window_light > 200)

look.choose(theme.SYSTEM); app.processEvents()
check("system -> palette follows what Windows reports", look.mode == theme.SYSTEM and follows_windows())
look.choose(theme.LIGHT); look.choose(theme.SYSTEM); app.processEvents()
check("back to system after a manual choice -> follows Windows again", follows_windows())
look.choose(theme.DARK); app.styleHints().setColorScheme(Qt.ColorScheme.Light); app.processEvents()
check("manual dark stays dark whatever Windows says", app.palette().color(QPalette.ColorRole.Window).lightness() < 80)
look.choose(theme.LIGHT); app.styleHints().setColorScheme(Qt.ColorScheme.Dark); app.processEvents()
check("manual light stays light whatever Windows says", app.palette().color(QPalette.ColorRole.Window).lightness() > 200)
ini = Path(tmp) / "KASA Mirror" / "settings.ini"
check("choice written to the app's own settings file", ini.exists() and "light" in ini.read_text())
# a new start reads it back
app2_look = theme.Look(app); check("remembered after restart", app2_look.mode == theme.LIGHT)
settings_menu = next(a.menu() for a in ws.window.menuBar().actions() if a.text().replace("&", "") == "Ayarlar")
check("the theme is chosen in Settings: the Ayarlar menu holds no theme submenu", not any(a.menu() for a in settings_menu.actions()))
# readable muted text in both themes (contrast of placeholder text on window colour)
def lum(c): 
    f=lambda v: (v/255/12.92) if v/255<=0.03928 else (((v/255)+0.055)/1.055)**2.4
    return 0.2126*f(c.red())+0.7152*f(c.green())+0.0722*f(c.blue())
for mode in (theme.LIGHT, theme.DARK):
    look.choose(mode); p = app.palette(); a, b = lum(p.color(QPalette.ColorRole.PlaceholderText)), lum(p.color(QPalette.ColorRole.Window))
    ratio = (max(a,b)+.05)/(min(a,b)+.05); check(f"{mode}: muted text contrast >= 4.5", ratio >= 4.5, f"{ratio:.1f}")
ws.show(); ws.window.resize(560, 420)
shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
if shots:
    for mode in (theme.LIGHT, theme.DARK):
        look.choose(mode); app.processEvents(); ws.window.grab().save(str(shots / f"theme_{mode}.png"))
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
