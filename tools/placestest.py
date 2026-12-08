# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Where screenshots and recordings are saved (KAYIT-KONUMU-01):  python tools/placestest.py   (no phone, no real folder is touched)
  * the defaults are Windows' own folders asked from Windows (Pictures/Screenshots, Videos), never a fixed path or a user name written in the program
  * the two places are independent, the choice is kept (also an earlier version's recording-folder choice), a name never overwrites another file
  * "Aç" opens the folder, with the last saved file selected when it is in that folder; a folder that cannot be opened is reported, not hidden
  * (the window that shows them is the Settings window: see settingstest)
  * the menu: the new entry is there, the old "also save" switch and "Recording folder" are gone, the quality list begins with Automatic"""
import os
import re
import sys
import tempfile
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import QSettings, QStandardPaths  # noqa: E402
from PySide6.QtWidgets import QApplication, QFileDialog  # noqa: E402

from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.workspace import menus  # noqa: E402
from kasamirror.host import save_places, userdata  # noqa: E402
from kasamirror.ports import texts  # noqa: E402

app = QApplication([])
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


lang = {"code": "tr"}
texts.install(lambda key, **v: catalog.load(lang["code"]).get(key, key).format(**v))

# ---- defaults, from Windows
pictures = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation))
videos = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.MoviesLocation))
check("default for screenshots: <Windows Pictures>/Screenshots", save_places.default_folder(save_places.SHOTS) == pictures / "Screenshots" and save_places.folder(save_places.SHOTS) == pictures / "Screenshots", str(save_places.folder(save_places.SHOTS)))
check("default for recordings: the Windows Videos folder", save_places.default_folder(save_places.VIDEOS) == videos and save_places.folder(save_places.VIDEOS) == videos, str(save_places.folder(save_places.VIDEOS)))
source = "".join(p.read_text(encoding="utf-8", errors="replace") for p in (ROOT / "kasamirror").rglob("*.py"))
user = os.environ.get("USERNAME", "")
check("no user name and no fixed PC path is written in the program", (not user or user.lower() not in source.lower()) and not re.search(r"[A-Za-z]:\\\\?Users", source))

# ---- choosing: independent, kept
shots_dir, video_dir = Path(tempfile.mkdtemp(prefix="kasa_s_")), Path(tempfile.mkdtemp(prefix="kasa_v_"))
save_places.choose(save_places.SHOTS, shots_dir)
check("choosing the screenshot folder leaves the video folder as it was", save_places.folder(save_places.SHOTS) == shots_dir and save_places.folder(save_places.VIDEOS) == videos)
save_places.choose(save_places.VIDEOS, video_dir)
check("choosing the video folder leaves the screenshot folder as it was", save_places.folder(save_places.VIDEOS) == video_dir and save_places.folder(save_places.SHOTS) == shots_dir)
fresh = QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)
check("both choices are in the settings file (they survive a restart)", fresh.value("capture/folder") == str(shots_dir) and fresh.value("recording/folder") == str(video_dir))
old = Path(tempfile.mkdtemp(prefix="kasa_old_"))
s = QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat)
s.setValue("recording/folder", str(old))
s.sync()
check("a recording folder chosen in an earlier version is kept", save_places.folder(save_places.VIDEOS) == old)
save_places.choose(save_places.VIDEOS, video_dir)
first = save_places.unique_file(shots_dir, "A_20261125_120000", ".png")
first.write_bytes(b"1")
second = save_places.unique_file(shots_dir, "A_20261125_120000", ".png")
check("a name already taken gets _2, _3 ... instead of being overwritten", first.name == "A_20261125_120000.png" and second.name == "A_20261125_120000_2.png")

# ---- opening
calls = []
real_popen, real_start = save_places.subprocess.Popen, getattr(os, "startfile", None)
save_places.subprocess.Popen = lambda args, *a, **k: calls.append(("select", list(args)))
os.startfile = lambda path: calls.append(("folder", path))
save_places._last.clear()
check("no file saved yet: the folder opens (nothing is selected)", save_places.open_folder(save_places.SHOTS) and calls[-1] == ("folder", str(shots_dir)), str(calls))
save_places.saved(save_places.SHOTS, first)
save_places.open_folder(save_places.SHOTS)
check("a file was saved: Explorer is asked to show the folder with that file selected (a list, no shell line)", calls[-1] == ("select", ["explorer.exe", "/select,", str(first)]), str(calls[-1]))
elsewhere = Path(tempfile.mkdtemp(prefix="kasa_e_")) / "x.png"
elsewhere.write_bytes(b"1")
save_places.saved(save_places.SHOTS, elsewhere)
save_places.open_folder(save_places.SHOTS)
check("the last file is in another folder than the chosen one: only the folder opens", calls[-1] == ("folder", str(shots_dir)), str(calls[-1]))
check("the video place is separate: its last file is its own", save_places.last_file(save_places.VIDEOS) is None)
missing = Path(tempfile.mkdtemp(prefix="kasa_m_")) / "later" / "videos"
save_places.choose(save_places.VIDEOS, missing)
check("a folder that does not exist yet is made when opened", save_places.open_folder(save_places.VIDEOS) and missing.is_dir())


def boom(_):
    raise OSError("no")


os.startfile = boom
check("a folder that cannot be opened returns False (the window says so)", save_places.open_folder(save_places.VIDEOS) is False)
save_places.subprocess.Popen = real_popen
if real_start is not None:
    os.startfile = real_start
save_places.choose(save_places.VIDEOS, video_dir)

# ---- the recorder uses the video place, and never asks
from PySide6.QtCore import QObject, Signal  # noqa: E402
from kasamirror.arms.recorder import RecorderFeature  # noqa: E402


class FakeLink(QObject):
    stopped = Signal(str)
    serial = "FAKE-0001"
    native_size = (0, 0)
    parameter_sets = None

    def subscribe(self, *a):
        pass

    unsubscribe = subscribe

    def request_audio(self, *a):
        pass

    def request_key_frame(self):
        pass


asked_folder = []
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: asked_folder.append(a) or "")
rec = RecorderFeature(FakeLink(), "Galaxy S25", None)
save_places.choose(save_places.VIDEOS, video_dir)
started = rec.start()
rec.stop()
for _ in range(20):
    app.processEvents()
check("a recording starts in the chosen video folder and no folder question is asked", started and rec._folder == video_dir and asked_folder == [])
check("the recorder no longer has its own folder chooser (the Settings window does it)", not hasattr(rec, "choose_folder") and not hasattr(rec, "saved_folder") and all(a.label != "rec.folder" for a in rec.actions()))
screens_before = save_places.folder(save_places.SHOTS)
check("the two places stay independent after a recording", save_places.folder(save_places.SHOTS) == screens_before == shots_dir)

# ---- the menu and the texts
capture = menus.LAYOUT["capture"]
check("the Capture menu has no old switch, no old folder entry and no old folder window (the folders live in the Settings window)", "places.menu" not in capture and "capture.save" not in capture and "rec.folder" not in capture, str(capture))
quality = next(i for i in menus.LAYOUT["view"] if isinstance(i, tuple) and i[0] == "sub" and i[1] == "menu.quality")      # (the rotation submenu now comes before it: find the resolution one by its title)
check("resolution menu: Automatic first, then Full, High, Medium, Low", [x for x in quality[2] if isinstance(x, str)] == ["quality.general", "quality.auto", "quality.full", "quality.high", "quality.medium", "quality.low"], str(quality[2]))
tr_ = catalog.load("tr")
check("the five names the owner asked for", [tr_[k] for k in quality[2] if isinstance(k, str) and k != "quality.general"] == ["Otomatik (önerilen)", "Tam (en keskin)", "Yüksek", "Orta", "Düşük (en akıcı)"], str(quality[2]))
codes = ["en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"]
keys = ["places.shots", "places.videos", "places.open", "places.open_tip", "places.choose_shots", "places.choose_videos", "places.open_failed"]
check("the seven texts of the folder rows exist in all 15 languages, none empty", all(catalog.load(c).get(k) for c in codes for k in keys))
check("the old texts are gone from every language", all(k not in catalog.load(c) for c in codes for k in ("capture.save", "capture.save_tip", "rec.folder", "rec.folder_tip", "rec.choose_folder", "rec.folder_set", "rec.no_folder")))
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
