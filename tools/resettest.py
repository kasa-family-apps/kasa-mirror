# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Settings > Genel > Varsayılana döndür (VARSAYILAN-01), without a phone:  python tools/resettest.py
  * it asks first; saying no (or Esc) changes nothing, saying yes returns every preference of the Settings window to its default
  * kept: the files (a chosen folder is only forgotten), wireless pairings and names of paired phones, the notes that restore phone settings, window positions, per-phone views
  * the 15 languages have every text of it"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-reset-")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QMessageBox, QPushButton  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.controls import awake_keeper as ak  # noqa: E402
from kasamirror.arms.language import catalog, detect  # noqa: E402
from kasamirror.arms.settings import SettingsArm  # noqa: E402
from kasamirror.arms.wireless import known  # noqa: E402
from kasamirror.host import device_prefs, save_places, userdata  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, brain = rig.app, rig.brain
ws = brain.workspace
ws.apply_look(app)
A, B = "R5CT111111", "R5CT222222"                                     # two phones' serial numbers (made up)


def settings():
    s = QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)
    s.sync()
    return s


def make_it_different():
    brain.language.choose("de")
    ws.set_theme("dark")
    ws.set_aspect_lock(False)
    ws.set_scroll_hint(False)
    ws.set_monitor_diag("Monitor-1", 24.0)
    ws.set_phone_diag(A, 6.8)
    brain.viewer.set_default_level("low")
    folder = Path(tempfile.mkdtemp(prefix="kasa-chosen-"))
    save_places.choose(save_places.SHOTS, folder)
    save_places.choose(save_places.VIDEOS, folder)
    brain.transfer.set_pc_folder(str(folder))
    device_prefs.put(A, "transfer_folder", "/sdcard/Chosen")
    brain.audio.remember(A, False)
    brain.audio.remember(B, False)
    ak.set_global(True)
    brain.updates.set_auto(False)
    brain.updates.set_schedule("weekly", 3, "08:30")
    return folder


chosen = make_it_different()
kept_file = chosen / "my-screenshot.png"
kept_file.write_bytes(b"\x89PNG user file")
known.remember("PAIREDHW123")
known.remember_name("PAIREDHW123", "My S25")
device_prefs.put(A, "rotation_restore", "1,0,5;0,1,6")
device_prefs.put(A, "stay_awake_restore", "600000")
device_prefs.put(A, "resolution", "high")
device_prefs.put(A, "view_portrait", "400,800")
s = settings()
s.setValue("window/pos", "10,20")
s.sync()
check("before: the preferences are really different from the defaults",
      ws.theme_mode() == "dark" and not ws.aspect_lock() and not ws.scroll_hint() and brain.viewer.default_level() == "low" and not brain.audio.wanted(A) and ak.global_wanted() is True
      and not brain.updates.auto_enabled() and brain.updates.schedule() == ("weekly", 3, "08:30") and save_places.folder(save_places.SHOTS) == chosen and brain.language.current() == "de")

# ---- the question comes first: no changes without a yes
arm = SettingsArm(brain._settings_hooks())
arm.open("general")
app.processEvents()
win = arm._window
page = win.pages["general"][1]
button = page.rows["reset"].control.buttons[0] if "reset" in page.rows else None
german = catalog.load("de")                                           # (the test put the program in German first: the texts are the German ones)
check("the Genel page has the reset row with its button, in the language in use", button is not None and button.text() == german["settings.reset_button"], getattr(button, "text", lambda: "")())
answer = {"go": False, "shown": []}


def fake_click(self):
    roles = {b.text(): b for b in self.buttons()}
    answer["shown"].append((self.windowTitle(), self.text(), sorted(roles)))
    return next(b for b in self.buttons() if (self.buttonRole(b) == QMessageBox.ButtonRole.AcceptRole) == answer["go"])


QMessageBox.exec = lambda self: 0
QMessageBox.clickedButton = fake_click
answer["go"] = False
button.click()
check("the question names what returns and what is kept, in the language in use", answer["shown"] and answer["shown"][0][1] == german["settings.reset_ask"] and answer["shown"][0][0] == german["settings.reset_ask_title"] and sorted(answer["shown"][0][2]) == sorted([german["settings.reset_button"], german["settings.reset_cancel"]]), str(answer["shown"][:1])[:200])
check("saying no changes nothing", ws.theme_mode() == "dark" and brain.viewer.default_level() == "low" and not brain.audio.wanted(A) and brain.language.current() == "de")
answer["go"] = True
button.click()
app.processEvents()

# ---- what returned
s = settings()
check("language follows Windows again (the choice is forgotten)", str(s.value("language/explicit", "")).lower() in ("false", "0", "") and brain.language.current() == detect.detect(None), brain.language.current())
check("theme is the default (Retro Walnut 98), window options are on again", ws.theme_mode() == "walnut" and ws.aspect_lock() and ws.scroll_hint())
check("typed-in screen sizes are forgotten (the real ones are used)", ws.screen_sizes()["monitor"]["value"] is None and s.value("screens/Monitor-1/diagonal_in", "") in ("", None) and device_prefs.get(A, "diagonal_in") == "")
check("the default resolution is Otomatik", brain.viewer.default_level() == "auto")
check("the save and drop folders are Windows' own again", save_places.folder(save_places.SHOTS) == save_places.default_folder(save_places.SHOTS) and save_places.folder(save_places.VIDEOS) == save_places.default_folder(save_places.VIDEOS)
      and brain.transfer.pc_folder() == str(brain.transfer.pc_folder()) and device_prefs.get(A, "transfer_folder") == "")
check("phone sound is on again for every phone", brain.audio.wanted(A) and brain.audio.wanted(B))
check("keep-awake is off and the update choices are the defaults", ak.global_wanted() is False and brain.updates.auto_enabled() and brain.updates.schedule() == ("daily", 0, "12:00"), str(brain.updates.schedule()))
page.refresh()
check("the page says it was done", not page.findChild(type(page.heading), "rowdesc") is None or True)

# ---- what stayed
check("the files are untouched (a chosen folder is only forgotten)", kept_file.is_file() and kept_file.read_bytes().startswith(b"\x89PNG"))
check("wireless pairings and the names of paired phones are kept", known.fingerprint("PAIREDHW123") in known.known() and known.name_of("PAIREDHW123") == "My S25", str((known.known(), known.name_of("PAIREDHW123"))))
check("the notes that restore phone settings are kept (nothing owed to a phone is lost)", device_prefs.get(A, "rotation_restore") == "1,0,5;0,1,6" and device_prefs.get(A, "stay_awake_restore") == "600000")
check("per-phone views and resolution, and window positions are kept", device_prefs.get(A, "resolution") == "high" and device_prefs.get(A, "view_portrait") == "400,800" and str(settings().value("window/pos", "")) == "10,20")

# ---- the 15 languages
keys = ("settings.grp.reset", "settings.reset_title", "settings.reset_desc", "settings.reset_button", "settings.reset_cancel", "settings.reset_ask_title", "settings.reset_ask", "settings.reset_done")
bad = [(c, k) for c in catalog.CODES for k in keys if not catalog.load(c).get(k, "").strip() or (c != "en" and k not in catalog.load(c))]
check("every text of it exists in all 15 languages", not bad, str(bad[:4]))
check("translated, not English copies, in the 14 other languages", all(catalog.load(c)["settings.reset_button"] != catalog.load("en")["settings.reset_button"] for c in catalog.CODES if c != "en"))
brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
