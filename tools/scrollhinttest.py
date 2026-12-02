# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The how-to-move helper for a picture bigger than the window (KAYDIRMA-YARDIM-01):
python tools/scrollhinttest.py <serial of a connected phone> [folder for screenshots]
In the real program's own code path with its settings in a temporary folder (no phone input is sent, no sound is played):
  * Görünüm has "Kaydırma yardımını göster": a tick, ON by default, saved in settings.ini, one choice for every phone; off = no helper and no status note
  * the picture does not fit: the helper is at the bottom middle, ABOVE where the phone's navigation buttons are, and it stays
  * the animation plays about 3.5 s, then it stands still and more see-through; it never disappears by itself
  * only its X takes a click (the mouse goes through the rest); the X closes this showing only: it comes back at the next enlargement step,
    or when the picture stops fitting again after it had fitted; switching the option off and on again shows it at once if the picture does not fit
  * Space + drag, Space + wheel, a short Space and the phone controls are unchanged
  * the words exist in all 15 languages and fit the helper (wrapped, never cut)"""
import json
import os
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kasamirror.host import adb as _adb  # noqa: E402

REAL_ADB = _adb.find_adb()
DATA = tempfile.mkdtemp()
os.environ["LOCALAPPDATA"] = DATA
if REAL_ADB:
    os.environ["KASA_MIRROR_ADB"] = REAL_ADB
_adb.reset_adb_cache()
import dataclasses  # noqa: E402

from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PySide6.QtGui import QFont, QFontMetrics, QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.workspace import scroll_hint as sh  # noqa: E402
from kasamirror.host import adb, userdata  # noqa: E402
from kasamirror.ports import tr  # noqa: E402

serial = sys.argv[1]
SHOTS = Path(sys.argv[2]) if len(sys.argv) > 2 else None
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, win = rig.app, rig.window
sh.setting.reload()


def pause(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def view_entry():
    vm = next(a.menu() for a in win.menuBar().actions() if a.text().replace("&", "") == "Görünüm")
    text = tr("scrollhint.menu").replace("&", "")
    return next((a for a in vm.actions() if a.text().replace("&", "") == text), None)


def saved_value():
    from PySide6.QtCore import QSettings
    v = QSettings(str(userdata.settings_file()), QSettings.Format.IniFormat).value("view/scroll_hint")
    return None if v is None else str(v).lower()


from kasamirror.arms.devices import capability  # noqa: E402

dev = next(d for d in adb.list_devices() if d.serial == serial)
dev = dataclasses.replace(dev, **capability.probe(serial))
win.set_devices([dev])
tab = rig.open(dev)
end = time.time() + 40
while time.time() < end and not tab.canvas.native_size()[0]:
    pause(0.3)
pause(1.5)
cv = tab.canvas
hint = tab.scroll_hint
xb = hint.close_button
counts = Counter()
for name in ("send_touch", "send_scroll", "send_text", "tap_key"):
    def wrap(*a, _n=name, **k):
        counts[_n] += 1
        return None                            # nothing is sent to the phone
    setattr(tab.link, name, wrap)

# ---- the menu option
a = view_entry()
check("Görünüm has 'Kaydırma yardımını göster'", a is not None, "" if a else "missing")
check("it is a tick option and ON by default", a is not None and a.isCheckable() and a.isChecked() and sh.setting.enabled)
check("the picture fits at first: no helper", not hint.isVisible() and not cv.can_scroll(), f"picture {cv.picture_size()} area {cv.width()}x{cv.height()}")

# ---- the picture does not fit: shown, bottom middle, above the navigation buttons, stays
tab.fit.zoom_to(200)
pause(0.8)
check("the picture is now bigger than the window", cv.can_scroll(), f"{cv.picture_size()} in {cv.width()}x{cv.height()}")
check("the helper is shown", hint.isVisible() and hint.active and xb.isVisible())
r = hint.geometry()
pic_h = cv.picture_size()[1]
check("it is at the bottom middle of the picture area, inside it", abs(r.center().x() - cv.width() / 2) <= 3 and r.top() >= 0 and r.left() >= 0 and r.right() <= cv.width(),
      f"{r.x()},{r.y()} {r.width()}x{r.height()} in {cv.width()}x{cv.height()}")
check("it stays ABOVE the phone's navigation buttons (at least 5 % of the picture's height clear at the bottom)", cv.height() - r.bottom() >= 0.05 * pic_h,
      f"clear {cv.height() - r.bottom()} px of {pic_h:.0f}")
check("it is small and see-through", r.width() <= 360 * sh.px(1) and r.height() <= cv.height() / 4 and sh.PANEL.alpha() < 200, f"{r.width()}x{r.height()}")
check("the X is in its top-right corner, inside the helper", hint.geometry().contains(xb.geometry()) and xb.geometry().center().x() > r.center().x() and xb.geometry().center().y() < r.center().y(),
      f"{xb.geometry()}")
check("the mouse goes through the helper, only the X takes it", cv.childAt(r.center()) is None and cv.childAt(xb.geometry().center()) is xb)
check("nothing takes the keyboard", hint.focusPolicy() == Qt.FocusPolicy.NoFocus and xb.focusPolicy() == Qt.FocusPolicy.NoFocus)
check("the X has its short balloon in the language", xb.toolTip() == tr("scrollhint.close") and bool(xb.toolTip()))
if SHOTS:
    SHOTS.mkdir(parents=True, exist_ok=True)
    cv.grab().save(str(SHOTS / "moving.png"))

# ---- it plays about 3.5 s, then stands still and more see-through, and stays
pause(3.9)
check("after the animation it STANDS STILL (no frames, only watching) and is shown", hint.isVisible() and hint._timer.interval() == sh.IDLE_MS)
check("... and more see-through than while it moved", abs(hint._opacity - sh.REST_OPACITY) < 0.05, f"opacity {hint._opacity:.2f}")
if SHOTS:
    cv.grab().save(str(SHOTS / "still.png"))
pause(4.0)
check("it does not disappear by itself (8 s later it is still there)", hint.isVisible() and hint.active)

# ---- Space + drag / Space + wheel / short Space / clicks are unchanged
cv.setFocus()
counts.clear()
before = cv._scroll
QTest.keyPress(cv, Qt.Key.Key_Space)
mid = QPoint(cv.width() // 2, hint.geometry().center().y())              # right where the helper is
QTest.mousePress(cv, Qt.MouseButton.LeftButton, pos=mid)
QTest.mouseMove(cv, QPoint(mid.x(), mid.y() - 120))
QTest.mouseRelease(cv, Qt.MouseButton.LeftButton, pos=QPoint(mid.x(), mid.y() - 120))
app.sendEvent(cv, QWheelEvent(QPointF(mid), QPointF(cv.mapToGlobal(mid)), QPoint(0, 0), QPoint(0, -120), Qt.MouseButton.NoButton,
                              Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False))
QTest.keyRelease(cv, Qt.Key.Key_Space)
check("Space + drag and Space + wheel (on the helper's place) moved the picture", cv._scroll != before, f"{before} -> {cv._scroll}")
check("... and the phone saw none of it, and the held Space was not typed", not counts, str(dict(counts)))
counts.clear()
QTest.mouseClick(cv, Qt.MouseButton.LeftButton, pos=mid)
check("a plain click on the helper's place reaches the phone as a touch", counts["send_touch"] >= 1, str(dict(counts)))
counts.clear()
QTest.keyClick(cv, Qt.Key.Key_Space)
check("a short tap of Space is still a space for the phone", counts["send_text"] == 1, str(dict(counts)))

# ---- the X closes this showing only
counts.clear()
QTest.mouseClick(xb, Qt.MouseButton.LeftButton)
pause(0.6)
check("the X closes the helper", not hint.isVisible() and not xb.isVisible() and not hint.active)
check("... and the click on the X did not touch the phone", not counts, str(dict(counts)))
pause(1.0)
check("closed: it stays closed while nothing changes", not hint.isVisible())
tab.fit.zoom_to(175)
pause(0.6)
check("a smaller step does not bring it back", not hint.isVisible() and cv.can_scroll(), str(cv.picture_size()))
tab.fit.zoom_to(200)
pause(0.6)
check("the next enlargement step shows it again (and it plays again)", hint.isVisible() and hint._clock.elapsed() < 2000)
QTest.mouseClick(xb, Qt.MouseButton.LeftButton)
pause(0.4)
tab.fit.zoom_to(100)
pause(0.8)
check("the picture fits again: no helper", not cv.can_scroll() and not hint.isVisible())
tab.fit.zoom_to(200)
pause(0.8)
check("it stops fitting again: the helper is shown again (the X was only for that showing)", hint.isVisible() and hint.active)

# ---- the option: off = no helper and no status note; on again = shown at once
tab._flash_until = 0.0
a = view_entry()
a.trigger()
pause(0.5)
check("option off: the helper is gone at once", not hint.isVisible() and not xb.isVisible())
check("option off: the choice is saved in settings.ini", saved_value() == "false", str(saved_value()))
sh.setting.reload()
check("option off: it is the choice after a restart too (read again from settings.ini)", sh.setting.enabled is False)
tab.fit.zoom_to(100)
pause(0.5)
tab.fit.zoom_to(200)
pause(0.8)
check("option off: a picture that does not fit shows no helper", cv.can_scroll() and not hint.isVisible())
check("option off: and no short note in the status line either", tab._flash_until < time.monotonic())
check("the entry shows the choice (not ticked)", not view_entry().isChecked())
view_entry().trigger()
pause(0.8)
check("option on again: the helper is shown at once for the picture that does not fit", hint.isVisible() and hint.active and cv.can_scroll())
check("option on again: saved", saved_value() == "true", str(saved_value()))
check("... and the entry is ticked", view_entry().isChecked())
check("the option is one for all phones: it lives in the shared setting, not in a tab", sh.setting.enabled and sh.load_scroll_hint())

# ---- the words: 15 languages, wrapped inside the helper
base = Path(__file__).resolve().parent.parent / "kasamirror" / "arms" / "language" / "locales"
f = QFont(hint.font())
f.setPointSizeF(max(8.0, f.pointSizeF() * 0.9))
fm = QFontMetrics(f)
bad = []
for code in ("en", "tr", "de", "fr", "es", "it", "pt-BR", "pl", "nl", "ru", "ar", "ja", "ko", "zh-Hans", "id"):
    d = json.loads((base / f"{code}.json").read_text(encoding="utf-8"))
    text, key, menu, close = (d.get(k, "") for k in ("scrollhint.text", "scrollhint.key", "scrollhint.menu", "scrollhint.close"))
    lines = fm.boundingRect(0, 0, sh.MAX_WIDTH - 2 * sh.PAD, 1000, int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignHCenter), text).height() / fm.lineSpacing()
    if not (text and key and menu and close) or lines > 4 or fm.horizontalAdvance(key) + 16 > 66:
        bad.append((code, bool(text), bool(key), bool(menu), bool(close), round(lines, 1), fm.horizontalAdvance(key)))
check("all 15 languages have the words, the key name, the menu name and the X's balloon; at most four lines; the key name fits", not bad, str(bad))

print("\nALL OK" if not fails else f"\nFAILED: {fails}")
sys.exit(1 if fails else 0)
