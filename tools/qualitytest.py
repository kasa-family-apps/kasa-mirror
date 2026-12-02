# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Resolution choice per phone (COZUNURLUK-SECIMI-01): Full / High / Medium / Low, default Full, remembered for each phone separately,
only the chosen phone reconnects, picture size and touch mapping stay right, texts in 15 languages.
Offline part (no phone) always runs; with serials the real phones are used:  python tools/qualitytest.py [serial1 [serial2]]
The settings of the test go to a temporary folder, never the user's own settings file."""
import os
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402
_real_adb = _adb.find_adb()                                # found with the real folders, kept for the test
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp()          # before anything reads the settings file
if _real_adb:
    os.environ["KASA_MIRROR_ADB"] = _real_adb
_adb.reset_adb_cache()
from kasamirror.host import userdata as _ud  # noqa: E402
from PySide6.QtCore import QSettings as _QS  # noqa: E402
_s = _QS(str(_ud.settings_file()), _QS.Format.IniFormat)
_s.setValue("resolution/default", "full")       # an installation that already had settings keeps Full as its default
_s.sync()
from _rig import Rig  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.viewer import quality  # noqa: E402
from kasamirror.host import device_prefs, userdata  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


# ---- offline: levels, default, memory per phone, privacy of the key, texts
check("four levels, Full is the phone's own size and the default", list(quality.LEVELS) == ["full", "high", "medium", "low"] and quality.LEVELS["full"] == 0 and quality.DEFAULT == "full")
check("levels get smaller", quality.LEVELS["high"] > quality.LEVELS["medium"] > quality.LEVELS["low"] > 0)
check("a phone nobody chose for is Full", quality.saved_level("PHONE-A") == "full")
device_prefs.put("PHONE-A", quality.PREF, "low")
device_prefs.put("PHONE-B", quality.PREF, "medium")
check("each phone remembers its own choice", quality.saved_level("PHONE-A") == "low" and quality.saved_level("PHONE-B") == "medium" and quality.saved_level("PHONE-C") == "full")
raw = userdata.settings_file().read_text(encoding="utf-8")
check("the settings file holds a fingerprint, not the serial number", "PHONE-A" not in raw and "resolution=low" in raw.replace(" ", ""), raw[:120].replace("\n", " | "))
device_prefs.put("PHONE-A", quality.PREF, "nonsense")
check("an unknown stored value falls back to Full", quality.saved_level("PHONE-A") == "full")
bad = []
for code in catalog.CODES:
    import json
    data = json.loads((catalog.LOCALES / f"{code}.json").read_text(encoding="utf-8"))
    for k in ("quality.full", "quality.high", "quality.medium", "quality.low", "quality.tip"):
        if not data.get(k, "").strip() or k in catalog.missing(code):
            bad.append((code, k))
check("5 new texts complete in 15 languages", not bad, str(bad[:3]))
check("translated (14 languages differ from English)", all(json.loads((catalog.LOCALES / f"{c}.json").read_text(encoding="utf-8"))["quality.high"] != "High" for c in catalog.CODES if c != "en"))

# ---- with phones
serials = sys.argv[1:]
if serials:
    from kasamirror.host import adb
    rig = Rig("tr")
    app, win = rig.app, rig.window

    def pause(s):
        t = time.time() + s
        while time.time() < t:
            app.processEvents()
            time.sleep(0.01)

    devices = {d.serial: d for d in adb.list_devices()}
    tabs = {}
    for s in serials:
        if s not in devices:
            check(f"phone {s} is connected", False)
            continue
        tabs[s] = rig.open(devices[s])
    pause(6)
    links = {s: rig.brain._phones[s][0] for s in tabs}

    def size(s):
        return links[s].native_size

    def wait_size(s, pred, timeout=25):
        t = time.time() + timeout
        while time.time() < t:
            app.processEvents()
            if pred(size(s)):
                return True
            time.sleep(0.05)
        return False

    first = serials[0]
    full = size(first)
    check(f"[{first}] opens at Full: the phone's own size", full[0] > 0 and max(full) > 1300, str(full))
    items = {a.label: q for a, q in tabs[first]._items}
    check(f"[{first}] the View menu has the four entries, Full checked, exclusive", all(f"quality.{n}" in items for n in quality.LEVELS) and items["quality.full"].isChecked() and not items["quality.low"].isChecked())
    before_other = {s: (size(s), id(links[s]._pipeline)) for s in links if s != first}
    t0 = time.time()
    for level, limit in (("medium", 1280), ("low", 960), ("high", 1920), ("full", 0)):
        items[f"quality.{level}"].setChecked(True)
        ok = wait_size(first, (lambda sz, lim=limit: max(sz) <= lim + 8 and max(sz) > lim - 16) if limit else (lambda sz: sz == full), 30)
        got = size(first)
        ratio_ok = abs(got[0] / got[1] - full[0] / full[1]) < 0.01
        check(f"[{first}] {level}: longest side {'<= %d' % limit if limit else 'back to full'}, same picture shape", ok and ratio_ok, f"{got} (full {full})")
        one_checked = [n for n in quality.LEVELS if items[f'quality.{n}'].isChecked()] == [level]
        check(f"[{first}] {level}: exactly that entry is checked", one_checked)
        check(f"[{first}] {level}: the choice is stored for this phone", quality.saved_level(first) == level)
    for s, (sz, pid) in before_other.items():
        check(f"[{s}] the other phone was not touched (same picture, same decoder, still running)", size(s) == sz and id(links[s]._pipeline) == pid and links[s].is_running)
    items["quality.low"].setChecked(True)
    wait_size(first, lambda sz: max(sz) <= 968)
    pause(1.5)
    # touch mapping at Low: a tap on the very top edge, horizontally in the middle of the picture, must reach the phone's display
    # at its real middle (the server scales the picture's coordinates back to the display's)
    lk = links[first]
    fw, fh = size(first)
    disp = full                                          # the phone's own size = display size at Full
    lk.server_log.clear()
    lk.send_touch(0, fw // 2, 1, fw, fh)
    pause(0.1)
    lk.send_touch(1, fw // 2, 1, fw, fh)
    pause(1.0)
    import re as _re
    hit = [m for line in lk.server_log for m in [_re.search(r"MotionEvent .*? x\[0\]=([\d.]+), y\[0\]=([\d.]+)", line)] if m]
    ok = bool(hit) and abs(float(hit[0].group(1)) - disp[0] / 2) <= 3 and float(hit[0].group(2)) <= 6
    check(f"[{first}] Low: a tap in the middle of the top edge reaches the display's middle top ({disp[0] // 2}, ~0)", ok, str([(h.group(1), h.group(2)) for h in hit][:1]))
    lf = links[first].take_frame()
    check(f"[{first}] a picture arrives after each switch and the connection stays up", lf is not None and links[first].is_running, str(None if lf is None else (lf.native_w, lf.native_h)))
    # a new session of the same phone starts with what it remembered (a link that is only built, not started)
    fresh = rig.brain.link.open(devices[first])
    rig.brain.viewer.create_canvas(fresh)
    check(f"[{first}] a new session starts at the remembered level", fresh._opts[0] == 960 and quality.saved_level(first) == "low", str(fresh._opts))
    rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
