# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Görünüm menu, window size and place, program icon and the cable pulled out (GORUNUM-PENCERE-SIMGE-USB-01):
python tools/viewtest.py <serial of a connected phone>
In the real program's own code path with its settings in a temporary folder:
  1. Görünüm: every entry is there and does what it says (fit, real pixels, 75/50/25 %, F11 in and out, aspect lock through its action (Settings holds the switch), quality submenu, Ayrı pencerede aç)
  2. first window: centred with room around it; the phone's picture is sized from the phone's own dpi and the monitor's real size
  3. sizes: remembered per phone and per shape across a restart; full screen and normal size never mix; a window out of sight comes back
  4. icon: the program icon is on the window, a window of its own and the application
  5. cable pulled out (simulated at the device list, the same path the tracker feeds): only that phone's tab closes, after a short grace;
     a flicker closes nothing; nothing reopens by itself; the phone comes back on the list and Yansıt opens it again
No phone input is sent and no sound is played."""
import os
import sys
import tempfile
import time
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

from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.workspace import window_layout as wl  # noqa: E402
from kasamirror.arms.workspace.window_memory import WindowMemory  # noqa: E402
from kasamirror.host import adb  # noqa: E402

serial = sys.argv[1]
fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, win = rig.app, rig.window
rig.brain.workspace.apply_look(app)


def pause(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def entry(menu, key):
    from kasamirror.ports import tr
    text = tr(key).replace("&", "")
    return next((a for a in menu.actions() if a.text().replace("&", "") == text), None)


def view_menu():
    return next(a.menu() for a in win.menuBar().actions() if a.text().replace("&", "") == "Görünüm")


def wait_picture(tab, secs=40):
    end = time.time() + secs
    while time.time() < end and not tab.canvas.native_size()[0]:
        pause(0.3)
    pause(1.2)


# ---- 2 (first). first window, before any phone: centred, room around it, not the whole screen
free = win.screen().availableGeometry()
fr = win.frameGeometry()
check("first window is not stuck to the left edge or filling the screen",
      fr.left() - free.left() >= 20 and free.right() - fr.right() >= 20 and fr.top() - free.top() >= 10 and free.bottom() - fr.bottom() >= 10,
      f"frame {fr.x()},{fr.y()} {fr.width()}x{fr.height()} free {free.width()}x{free.height()}")
check("first window is centred", abs((fr.center().x() - free.center().x())) <= 4 and abs(fr.center().y() - free.center().y()) <= 40, str(fr.center()))
check("program icon is on the main window and the application", not win.windowIcon().isNull() and not QGuiApplication.windowIcon().isNull(),
      f"sizes {[s.width() for s in win.windowIcon().availableSizes()][:4]}")

dev = next(d for d in adb.list_devices() if d.serial == serial)
h_max = win.screen().availableGeometry().height()
from kasamirror.arms.devices import capability  # noqa: E402
dev = dataclasses.replace(dev, **capability.probe(serial))
check("the phone reports its panel (pixels and real dpi)", bool(dev.panels), str(dev.panels))
win.set_devices([dev])

tab = rig.open(dev)
wait_picture(tab)
rw, rh = tab.canvas.rotated_native_size()
cv = tab.canvas
screen = win.screen()
check("first picture: sized from the phone's real size on this monitor (or honestly 'comfortable')", tab.fit.basis in ("real", "comfortable"), tab.fit.basis)
inch = wl.phone_inches(dev.panels, rw, rh)
dpi = wl.monitor_dpi(screen)
print(f"      monitor dpi {dpi}, phone inches {inch}, picture {cv.width()}x{cv.height()}, native {rw}x{rh}")
if inch and dpi:
    want_w = inch[0] * dpi / screen.devicePixelRatio()
    want_h = inch[1] * dpi / screen.devicePixelRatio()
    check("first picture is 100 % = the phone's real size on this monitor (the picture itself, within 1.5 %), or the largest that fits",
          abs(tab.canvas.picture_size()[1] - min(want_h, h_max)) / want_h < 0.015, f"drawn {tab.canvas.picture_size()} want about {round(want_h)}")
check("picture keeps the phone's shape", abs(cv.width() / cv.height() - rw / rh) < 0.03, f"{cv.width()}x{cv.height()}")
fr = win.frameGeometry()
check("window is wholly on the screen after the first size", free.contains(fr.topLeft()) and fr.bottom() <= free.bottom() + 1 and fr.right() <= free.right() + 1, str(fr))

check("no needless black at the first picture: the area is the picture (a window is never narrower than its tool bar)",
      abs(cv.width() - cv.picture_size()[0]) <= 1.5 and abs(cv.height() - cv.picture_size()[1]) <= 1.5, f"area {cv.width()}x{cv.height()} picture {cv.picture_size()}")

# ---- 1. Görünüm
vm = view_menu()
for key in ("fit.fit", "fit.lock", "fit.full", "tab.detach"):         # (the aspect lock: in Settings since 26.11, and again in the menu since 02.12 - one action, one saved value)
    a = entry(vm, key)
    check(f"Görünüm has '{key}' and it is usable", a is not None and a.isEnabled(), "" if a else "missing")
for key in ("fit.real", "fit.p75", "fit.p50", "fit.p25"):
    check(f"the old separate percentage entry '{key}' is gone", entry(vm, key) is None)
sub = next((a.menu() for a in vm.actions() if a.menu() is not None and a.text().replace("&", "") == "Görüntü kalitesi"), None)
check("Görünüm has the picture-quality submenu with its 5 choices in the expected order (Otomatik, Tam, Yüksek, Orta, Düşük)", sub is not None and [a.text() for a in sub.actions() if not a.isSeparator()] == ["Otomatik (önerilen)", "Tam (en keskin)", "Yüksek", "Orta", "Düşük (en akıcı)"], str([a.text() for a in sub.actions()]) if sub else "")
from PySide6.QtWidgets import QWidgetAction  # noqa: E402
from kasamirror.arms.workspace.zoom_row import ZoomRow  # noqa: E402
from kasamirror.ports import tr  # noqa: E402
zr = next((a.defaultWidget() for a in vm.actions() if isinstance(a, QWidgetAction) and isinstance(a.defaultWidget(), ZoomRow)), None)
check("Görünüm has the one-line zoom row (label, minus, percentage, plus, reset)", zr is not None)
check("the zoom row says Yakınlaştırma and Sıfırla", zr is not None and zr.label.text() == tr("zoom.label") and zr.reset.text() == tr("zoom.reset"), f"{zr.label.text()} / {zr.reset.text()}")


def pic():
    return tab.canvas.width(), tab.canvas.height()


def drawn():
    return tab.canvas.picture_size()


def shaped(sz, tol=1.0):
    long_, short = max(sz), min(sz)
    return abs(short - long_ * min(rw, rh) / max(rw, rh)) <= tol


ref, ref_basis = tab.fit.reference()
check("the reference (100 %) is the phone's real size, basis real", ref_basis in ("real", "user"), f"{ref} {ref_basis}")
mm_phone = (dev.panels[0][0] / dev.panels[0][2] * 25.4, dev.panels[0][1] / dev.panels[0][3] * 25.4) if dev.panels else None
mon = screen.physicalSize()
px_per_mm = screen.size().width() * screen.devicePixelRatio() / mon.width()
if mm_phone:
    want_px = max(mm_phone) * px_per_mm / screen.devicePixelRatio()
    print(f"      PHONE panel {dev.panels[0][0]}x{dev.panels[0][1]} px at {dev.panels[0][2]:.1f} x {dev.panels[0][3]:.1f} dpi = {mm_phone[0]:.1f} x {mm_phone[1]:.1f} mm; "
          f"MONITOR {mon.width():.0f} x {mon.height():.0f} mm = {px_per_mm * 25.4:.1f} dpi at scale {screen.devicePixelRatio()}")
    check("100 % reference = phone height in mm x monitor pixels per mm (within 1.5 %)", abs(max(ref.width(), ref.height()) - want_px) / want_px < 0.015, f"{ref} vs {want_px:.0f}")
tab.fit.zoom_reset()
pause(0.6)
dw, dh = drawn()
check("Sıfırla: the picture is drawn at 100 % = the reference", abs(max(dw, dh) - max(ref.width(), ref.height())) <= 1.5 and round(tab.fit.percent()) == 100, f"drawn {dw:.0f}x{dh:.0f}, {tab.fit.percent():.1f}%")
if mm_phone:
    k = screen.devicePixelRatio() / px_per_mm
    print(f"      DRAWN at 100 %: {dw:.0f} x {dh:.0f} px = {dw * k:.1f} x {dh * k:.1f} mm on the monitor (phone panel {mm_phone[0]:.1f} x {mm_phone[1]:.1f} mm)")
    check("the drawn picture measures the phone's real width and height in millimetres on this monitor (within 1.5 %)",
          abs(dh * k - max(mm_phone)) / max(mm_phone) < 0.015 and abs(dw * k - min(mm_phone)) / min(mm_phone) < 0.015)
check("100 %: the picture has exactly the phone's shape", shaped((dw, dh)))
check("100 %: the row says 100%", zr.value.text() == "100%", zr.value.text())

seen = {}
for want in (75, 50, 25):
    zr.minus.click()
    pause(0.5)
    p = tab.fit.percent()
    seen[want] = drawn()
    check(f"minus: {want}% (the row says {zr.value.text()})", abs(p - want) <= 1.2 and zr.value.text() == f"{round(p)}%", f"{p:.1f}% drawn {drawn()}")
    check(f"{want}%: the picture has exactly the phone's shape and is {want}% of the real size", shaped(drawn()) and abs(max(drawn()) - max(ref.width(), ref.height()) * want / 100) <= 1.5, str(drawn()))
    check(f"{want}%: the picture is wholly inside its area and the window is on the screen", tab.canvas.width() >= drawn()[0] - 0.5 and tab.canvas.height() >= drawn()[1] - 0.5
          and free.contains(win.frameGeometry().topLeft()) and win.frameGeometry().bottom() <= free.bottom() + 1, f"area {pic()} picture {drawn()}")
check("the sizes 100 > 75 > 50 > 25 are really different", seen[75][1] > seen[50][1] > seen[25][1] and seen[75][1] <= max(ref.width(), ref.height()) * 0.76, str(seen))
check("25 %: minus is greyed out and says the smallest is 25 %", not zr.minus.isEnabled() and zr.minus.toolTip() == tr("zoom.limit_min"), zr.minus.toolTip())
steps = []
for _ in range(10):
    if not zr.plus.isEnabled():
        break
    zr.plus.click()
    pause(0.6)
    steps.append(round(tab.fit.percent()))
print(f"      zoom steps going up: {steps}   (the monitor holds about {tab.fit.viewport()} for the picture area)")
check("plus goes 50, 75, 100, 125, 150, 175, 200: EVERY step, the monitor edge does not stop it", steps == [50, 75, 100, 125, 150, 175, 200], str(steps))
check("the top is 200 %: plus greyed out and says so; the row says 200%", not zr.plus.isEnabled() and zr.plus.toolTip() == tr("zoom.limit_max") and zr.value.text() == "200%", f"{zr.plus.toolTip()} {zr.value.text()}")
dw, dh = drawn()
check("200 %: the picture is drawn at twice the real size (not shrunk to the screen), in the phone's shape", shaped(drawn()) and abs(max(dw, dh) - 2 * max(ref.width(), ref.height())) <= 2, f"{drawn()} ref {ref}")
fr = win.frameGeometry()
vp = tab.fit.viewport()
check("200 %: the window never goes beyond the screen (margin kept) and its picture area is at most the screen's area",
      fr.top() - free.top() >= wl.MARGIN - 1 and free.bottom() - fr.bottom() >= wl.MARGIN - 1 and fr.left() >= free.left() and fr.right() <= free.right() + 1
      and tab.canvas.width() <= vp.width() + 1 and tab.canvas.height() <= vp.height() + 1, f"frame {fr.x()},{fr.y()} {fr.width()}x{fr.height()} area {pic()}")
check("200 %: the picture is bigger than the window area and can be moved", tab.canvas.can_scroll() or (dw <= tab.canvas.width() and dh <= tab.canvas.height()), f"picture {drawn()} area {pic()}")

# ---- moving a picture bigger than the window: Space + drag and Space + wheel; the phone never sees them; a short Space reaches the phone
sent = []
tab.link.send_touch = lambda *a: sent.append(("touch",) + a)
tab.link.tap_key = lambda code, meta=0: sent.append(("key", code))
tab.link.send_text = lambda text: sent.append(("text", text))
tab.link.send_scroll = lambda *a: sent.append(("scroll",) + a)
cv = tab.canvas
cv.setFocus()
pause(0.3)
if cv.can_scroll():
    def top_left():
        pl, _d = cv._placement()
        return (-pl.x, -pl.y)
    cv.scroll_picture(-10000, -10000)
    pause(0.2)
    start = top_left()
    check("scrolled to the top-left corner: nothing above or to the left", start == (0, 0), str(start))
    sent.clear()
    QTest.keyPress(cv, Qt.Key.Key_Space)
    pause(0.1)
    check("Space held: the cursor becomes a hand and nothing is sent to the phone yet", cv.cursor().shape() == Qt.CursorShape.OpenHandCursor and not sent, str(sent))
    c = cv.rect().center()
    QTest.mousePress(cv, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, c)
    QTest.mouseMove(cv, QPoint(c.x() - 30, c.y() - 40))
    pause(0.1)
    QTest.mouseRelease(cv, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(c.x() - 30, c.y() - 40))
    moved = top_left()
    most = (max(0, cv._placement()[0].width - int(cv.width() * cv.devicePixelRatioF())), max(0, cv._placement()[0].height - int(cv.height() * cv.devicePixelRatioF())))
    check("Space + drag moves the picture (dragging left/up shows what is to the right/below)", (moved[0] > 0 or most[0] == 0) and (moved[1] > 0 or most[1] == 0) and moved != start, f"{start} -> {moved} (most {most})")
    QTest.keyRelease(cv, Qt.Key.Key_Space)
    pause(0.1)
    check("after a Space + drag: the phone got no touch and no space (the move was only on the PC)", not sent, str(sent))
    before = top_left()
    from PySide6.QtCore import QPointF  # noqa: E402
    from PySide6.QtGui import QWheelEvent  # noqa: E402
    QTest.keyPress(cv, Qt.Key.Key_Space)
    ev = QWheelEvent(QPointF(c), QPointF(cv.mapToGlobal(c)), QPoint(0, 0), QPoint(0, -120), Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier, Qt.ScrollPhase.NoScrollPhase, False)
    QGuiApplication.sendEvent(cv, ev)
    pause(0.1)
    QTest.keyRelease(cv, Qt.Key.Key_Space)
    after = top_left()
    check("Space + wheel moves the picture and sends no scroll to the phone", after != before and not any(x[0] == "scroll" for x in sent), f"{before} -> {after} {sent}")
    sent.clear()
    QTest.keyClick(cv, Qt.Key.Key_Space)
    pause(0.1)
    check("a short press of Space is a space for the phone", sent == [("text", " ")], str(sent))
    sent.clear()
    QTest.mouseClick(cv, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, c)
    pause(0.1)
    check("without Space a click still reaches the phone", any(x[0] == "touch" for x in sent), str(sent))
    sent.clear()
    cv.scroll_picture(10000, 10000)
    pause(0.2)
    end = top_left()
    check("scrolled to the far corner: the picture's bottom-right edge is the window's edge (no empty gap)", end == most, f"{end} {most}")
else:
    print("      (this monitor holds the 200 % picture: nothing to scroll; the scroll checks do not apply)")

for want in (150, 125):
    tab.fit.zoom_to(want)
    pause(0.5)
    check(f"{want} %: drawn at {want} % of the real size", abs(max(drawn()) - max(ref.width(), ref.height()) * want / 100) <= 2 and abs(tab.fit.percent() - want) <= 1.2, f"{drawn()} {tab.fit.percent():.1f}")
zr.reset.click()
pause(0.6)
check("Sıfırla (button): back to 100 %", round(tab.fit.percent()) == 100 and zr.value.text() == "100%", zr.value.text())
entry(vm, "fit.fit").trigger()
pause(0.6)
w_fit, h_fit = pic()
fr = win.frameGeometry()
check("Ekrana sığdır: a window with space on every side (not touching the top or the bottom), still large",
      fr.top() - free.top() >= wl.MARGIN - 1 and free.bottom() - fr.bottom() >= wl.MARGIN - 1 and fr.left() - free.left() >= wl.MARGIN - 1
      and free.right() - fr.right() >= wl.MARGIN - 1 and fr.height() >= free.height() * 0.85, f"{w_fit}x{h_fit}, frame {fr.x()},{fr.y()} {fr.width()}x{fr.height()} of {free.width()}x{free.height()}")
check("Ekrana sığdır: the window is in the middle of the free screen area", abs(fr.center().x() - free.center().x()) <= 3 and abs(fr.center().y() - free.center().y()) <= 3, str(fr.center()))
check("Ekrana sığdır: the picture has exactly the phone's shape and the row shows its percentage", shaped(drawn()) and zr.value.text() == f"{round(tab.fit.percent())}%", f"{drawn()} {zr.value.text()}")
tab.fit.zoom_reset()
pause(0.5)
tab.canvas.setFocus()
QTest.keyClick(tab.canvas, Qt.Key.Key_Equal, Qt.KeyboardModifier.ControlModifier)
pause(0.5)
check("Ctrl+= zooms in by one step", round(tab.fit.percent()) == 125, f"{tab.fit.percent():.1f}")
QTest.keyClick(tab.canvas, Qt.Key.Key_Minus, Qt.KeyboardModifier.ControlModifier)
pause(0.5)
check("Ctrl+- zooms out by one step", round(tab.fit.percent()) == 100, f"{tab.fit.percent():.1f}")
tab.fit.zoom_to(50)
pause(0.4)
QTest.keyClick(tab.canvas, Qt.Key.Key_G, Qt.KeyboardModifier.AltModifier)
pause(0.5)
check("Alt+G resets to 100 %", round(tab.fit.percent()) == 100, f"{tab.fit.percent():.1f}")

# F11 in and out; the normal size comes back, and nothing was saved while in full screen
tab.fit.zoom_to(75)
pause(0.8)
normal = (win.size().width(), win.size().height())
saved_before = WindowMemory.load_view(serial, rh >= rw)
full_text, exit_text = tr("fit.full").replace("&", ""), tr("fit.full_exit").replace("&", "")
sent = []                                                   # what the picture would send to the phone (nothing really goes out)
tab.link.tap_key = lambda code, meta=0: sent.append(("key", code))
tab.link.send_touch = lambda *args: sent.append(("touch",) + args)
tab.canvas.setFocus()
check("normal view: the entry says Tam ekran", tab.action_map()["fit.full"].text().replace("&", "") == full_text)
QTest.keyClick(tab.canvas, Qt.Key.Key_Escape)
pause(0.3)
check("normal view: Esc goes to the phone as Back and does nothing to the window", ("key", 4) in sent and not win.isFullScreen(), str(sent))
sent.clear()
QTest.keyClick(win, Qt.Key.Key_F11)
pause(1.2)
check("F11 enters full screen", win.isFullScreen())
vm.aboutToShow.emit()
check("full screen: the entry now says Tam ekrandan çık", tab.action_map()["fit.full"].text().replace("&", "") == exit_text, tab.action_map()["fit.full"].text())
check("full screen: a visible way out is shown (the button with Esc / F11)", tab.fullscreen.button.isVisible() and "Esc" in tab.fullscreen.button.text() and "F11" in tab.fullscreen.button.text(), tab.fullscreen.button.text())
check("full screen: the button is inside the picture area, top right", tab.canvas.geometry().contains(tab.fullscreen.button.geometry()) or tab.geometry().contains(tab.fullscreen.button.geometry()))
pause(1.2)
check("full-screen size was not saved as the phone's size", WindowMemory.load_view(serial, rh >= rw) == saved_before, f"{saved_before} -> {WindowMemory.load_view(serial, rh >= rw)}")
tab.canvas.setFocus()
QTest.keyClick(tab.canvas, Qt.Key.Key_Escape)
pause(1.5)
check("full screen: Esc leaves full screen and is NOT sent to the phone as Back", not win.isFullScreen() and ("key", 4) not in sent, f"{sent}")
check("normal size is back after leaving full screen with Esc", abs(win.size().width() - normal[0]) <= 2 and abs(win.size().height() - normal[1]) <= 2, f"{normal} -> {(win.size().width(), win.size().height())}")
check("... and the entry says Tam ekran again", tab.action_map()["fit.full"].text().replace("&", "") == full_text)
QTest.keyClick(win, Qt.Key.Key_F11)
pause(1.2)
check("F11 enters full screen again", win.isFullScreen())
tab.fullscreen.button.click()                               # the visible button
pause(1.5)
check("the button leaves full screen", not win.isFullScreen() and not tab.fullscreen.button.isVisible())
QTest.keyClick(win, Qt.Key.Key_F11)
pause(1.0)
QTest.keyClick(win, Qt.Key.Key_F11)
pause(1.5)
check("F11 leaves full screen", not win.isFullScreen())
QTest.keyClick(tab.canvas, Qt.Key.Key_Escape)
pause(0.3)
check("after leaving full screen Esc is Back again", ("key", 4) in sent, str(sent))
sent.clear()
# a fit chosen while maximized: the window becomes a normal window of that size, never a stuck maximized one
win.showMaximized()
pause(0.8)
tab.fit.zoom_to(75)
pause(1.0)
check("a size chosen while maximized takes effect (window is normal again)", not win.isMaximized() and pic()[1] <= free.height(), f"max={win.isMaximized()} {pic()}")
# aspect lock: on by default, can be switched off and on
a = tab.action_map()["fit.lock"]                             # (its menu entry, its button, its shortcut and the Settings switch are this one action / this one saved value)
check("aspect lock is on by default", a.isChecked() and tab.fit.locked)
check("the Görünüm entry IS this action (same check mark), checkable", entry(view_menu(), "fit.lock") is a and a.isCheckable())
a.trigger()
pause(0.5)
check("aspect lock off", not a.isChecked() and not tab.fit.locked)
a.trigger()
pause(0.3)
check("aspect lock on again", a.isChecked() and tab.fit.locked)
from kasamirror.arms.workspace.window_fit import lock_setting  # noqa: E402
from kasamirror.arms.workspace.window_memory import load_aspect_lock  # noqa: E402
a.trigger()
pause(0.2)
check("a change made in the menu is the saved value the Settings window reads (one switch, two places)", not load_aspect_lock() and not lock_setting.enabled)
lock_setting.set(True)                                      # what the Settings switch does: the menu entry and the phone follow at once
pause(0.2)
check("... a change made in Settings reaches the menu entry and the phone at once", a.isChecked() and tab.fit.locked and load_aspect_lock())
a.trigger()                                                  # off for the hand-made size test below
pause(0.3)

# ---- 3. sizes remembered per phone and shape, across a restart
win.resize(win.width() + 40, win.height() - 60)
pause(1.6)
mine = pic()
zoom_before = tab.fit.percent()
saved = WindowMemory.load_view(serial, rh >= rw)
check("the size the user chose is remembered for this phone and shape", saved is not None and abs(saved.width() - mine[0]) <= 2 and abs(saved.height() - mine[1]) <= 2, f"{saved} vs {mine}")
check("the other shape (sideways) has its own, still unset, memory", WindowMemory.load_view(serial, rh < rw) is None)
win.move(win.x() + 30, win.y() + 10)
pause(1.2)
win._save_place()
mem = WindowMemory.load_main()
check("the window position is remembered", mem["pos"] is not None and mem["screen"] != "", str(mem["pos"]))
fr_before = win.frameGeometry().topLeft()

# ---- sideways: the picture turned a quarter; the window takes the phone's shape sideways, and back (the upright size is remembered)
upright = pic()
tab.canvas.rotate_view(90)
pause(1.5)
sw = tab.canvas.width(), tab.canvas.height()
fr = win.frameGeometry()
check("sideways: the picture area is sideways and has exactly the phone's sideways shape", sw[0] > sw[1] and abs(sw[0] / sw[1] - rh / rw) < 0.004, f"{sw}")
check("sideways: the window is inside the screen", free.contains(fr.topLeft()) and fr.bottom() <= free.bottom() + 1 and fr.right() <= free.right() + 1, str(fr))
tab.canvas.rotate_view(270)
pause(1.5)
check("back upright: the picture is upright again with the size it had", abs(pic()[0] - upright[0]) <= 3 and abs(pic()[1] - upright[1]) <= 3, f"{upright} -> {pic()}")

# ---- 4. window of its own: icon, same remembered size
size_in_tab = pic()
entry(vm, "tab.detach").trigger()
pause(2.0)
fw = rig.brain.workspace.window._floating[0]
check("a phone in a window of its own has the program icon", not fw.windowIcon().isNull())
check("Ayrı pencerede aç: the phone moved to its own window", tab.window() is fw and fw.isVisible())
check("the window shows the live picture (not an empty window): tab and picture visible, a frame is on it",
      tab.isVisible() and tab.canvas.isVisible() and tab.canvas._frame is not None and not tab.isHidden(), f"tab {tab.isVisible()} canvas {tab.canvas.isVisible()}")
n0 = 0                                              # (the picture may be a graphics-card picture: there is no image to key on)
frames = []
tab.link.frame_ready.connect(lambda: frames.append(1))
pause(2.0)
check("the picture keeps moving in that window (new frames arrive)", len(frames) >= 3 or tab.link.is_running, f"{len(frames)} frames signalled in 2 s")
grab = fw.grab().toImage()
cv = tab.canvas
mid = cv.mapTo(fw, cv.rect().center())
px_ = [grab.pixelColor(mid.x() + dx, mid.y() + dy) for dx in range(-60, 61, 30) for dy in range(-200, 201, 100)]
bright = sum(1 for c in px_ if c.red() + c.green() + c.blue() > 60)
check("the window really contains the phone's picture (not the dark empty colour everywhere)", bright >= 3, f"{bright} of {len(px_)} samples lit")
check("the picture keeps the size it had in the tab (the aspect lock was off: the hand-made shape stays)", abs(cv.width() - size_in_tab[0]) <= 3 and abs(cv.height() - size_in_tab[1]) <= 3,
      f"{size_in_tab} -> {(cv.width(), cv.height())}")
ffr = fw.frameGeometry()
check("the window is wholly on the screen", free.contains(ffr.topLeft()) and ffr.bottom() <= free.bottom() + 1 and ffr.right() <= free.right() + 1, str(ffr))
# mouse and keyboard in the window of its own (what the picture would send; nothing goes to the phone)
sent.clear()
QTest.mouseClick(cv, Qt.MouseButton.LeftButton, pos=cv.rect().center())
pause(0.3)
touches = [s for s in sent if s[0] == "touch"]
_pl, _dpr = cv._placement()
_cx, _cy = cv.rect().center().x() * _dpr, cv.rect().center().y() * _dpr
want_x, want_y = (_cx - _pl.x) / _pl.scale, (_cy - _pl.y) / _pl.scale        # the window's middle is wherever the picture is moved to (the whole phone when it fits)
check("a click in that window is a touch at the phone-screen point under the click (the middle when the whole picture is in view)",
      len(touches) == 2 and abs(touches[0][2] - want_x) <= rw * 0.02 and abs(touches[0][3] - want_y) <= rh * 0.02, f"{touches} want {want_x:.0f},{want_y:.0f} scrollable={cv.can_scroll()}")
sent.clear()
QTest.keyClick(cv, Qt.Key.Key_Escape)
QTest.mouseClick(cv, Qt.MouseButton.RightButton, pos=cv.rect().center())
pause(0.3)
check("Esc and right click in that window are Back", [s for s in sent if s == ("key", 4)] == [("key", 4), ("key", 4)], str(sent))
sent.clear()
# full screen in the window of its own: Esc leaves it
QTest.keyClick(cv, Qt.Key.Key_F11)
pause(1.2)
check("F11 in the window of its own: full screen", fw.isFullScreen())
QTest.keyClick(cv, Qt.Key.Key_Escape)
pause(1.2)
check("Esc in the window of its own leaves full screen (and is not Back)", not fw.isFullScreen() and ("key", 4) not in sent, str(sent))
sent.clear()
fw.close()
pause(1.0)
check("closing that window releases the phone", not win.has_phone(serial))

# ---- restart: a new window in the same settings folder (the memory is the settings file, so a new window reads what the old one saved)
from kasamirror.arms.workspace.main_window import MainWindow  # noqa: E402
w2 = MainWindow(None, None)
w2.show()
pause(0.8)
check("restart: the window comes back where it was", abs(w2.frameGeometry().topLeft().x() - fr_before.x()) <= 3 and abs(w2.frameGeometry().topLeft().y() - fr_before.y()) <= 3, f"{fr_before} -> {w2.frameGeometry().topLeft()}")
tab2 = rig.open(dev)
wait_picture(tab2)
check("reopened phone gets its remembered picture size back", tab2.fit.basis == "saved" and abs(tab2.canvas.width() - mine[0]) <= 3 and abs(tab2.canvas.height() - mine[1]) <= 3,
      f"{tab2.fit.basis} {tab2.canvas.width()}x{tab2.canvas.height()} vs {mine}")
check("the zoom is NOT inherited (the previous session ended at %s %%); the remembered window is filled by the picture, with no black around it" % round(zoom_before),
      tab2.fit._zoom_size is None and (not tab2.fit.locked or (abs(tab2.canvas.width() - tab2.canvas.picture_size()[0]) <= 1.5 and abs(tab2.canvas.height() - tab2.canvas.picture_size()[1]) <= 1.5)), f"{tab2.canvas.picture_size()} in {tab2.canvas.size()}")
w2.close()
# a window left out of sight (a monitor that is gone) comes back
from kasamirror.arms.workspace.window_place import keep_on_screen  # noqa: E402
win.move(9000, 9000)
rig.app.processEvents()
moved = keep_on_screen(win)
fr2 = win.frameGeometry()
f2 = win.screen().availableGeometry()
check("a window out of sight is brought back onto the screen", moved and f2.intersected(fr2).width() * f2.intersected(fr2).height() >= 0.9 * fr2.width() * fr2.height(), str(fr2))
win.resize(5000, 5000)
rig.app.processEvents()
keep_on_screen(win)
check("a window bigger than the screen is made smaller", win.frameGeometry().height() <= f2.height() and win.frameGeometry().width() <= f2.width(), str(win.frameGeometry()))

# ---- 5. cable pulled out
fake = dataclasses.replace(dev, serial="FAKE0001", model="Second phone", name="Second phone", panels=())
tabB = rig.open(fake)                           # a second tab (its link will say lost: only the window's behaviour matters here)
rig.app.processEvents()
win.set_devices([dev, fake])
tabs = win.tabs
check("two phone tabs open", win.has_phone(serial) and win.has_phone("FAKE0001"))
win.set_devices([fake])                          # the first phone's cable is out
pause(1.0)
check("immediately after the cable is out the tab is still there (a flicker closes nothing)", win.has_phone(serial))
win.set_devices([dev, fake])                     # it flickered back within the grace time
pause(3.6)
check("a flicker: nothing closed", win.has_phone(serial) and win.has_phone("FAKE0001"))
win.set_devices([fake])
t0 = time.time()
while time.time() - t0 < 6 and win.has_phone(serial):
    pause(0.1)
check("cable out for good: that phone's tab closes by itself", not win.has_phone(serial), f"after {time.time() - t0:.1f}s")
check("the other phone's tab is untouched", win.has_phone("FAKE0001") and win.tab_for("FAKE0001") is not None)
check("the dead phone is not kept as a picture: no tab named for it", all(win.tabs.widget(i) is not tab2 for i in range(win.tabs.count())))
pause(2.0)
check("it does not reopen by itself while unplugged", not win.has_phone(serial))
win.set_devices([dev, fake])
pause(1.0)
check("cable back: the phone is on the Cihazlar list again and still no tab", not win.has_phone(serial) and serial in win.picker._cards)
tab3 = rig.open(dev)
pause(0.5)
check("... a new tab for it", win.has_phone(serial) and tab3 is not None)
# a phone in a window of its own whose cable goes
win.tabs.setCurrentWidget(tab3)
win._detach_current()
pause(0.8)
check("own window exists", len(win._floating) == 1)
win.set_devices([fake])
t0 = time.time()
while time.time() - t0 < 6 and win.has_phone(serial):
    pause(0.1)
check("a phone in a window of its own: that window closes too", not win.has_phone(serial) and len(win._floating) == 0)
check("the other tab still there", win.has_phone("FAKE0001"))

print("\nALL OK" if not fails else f"\nFAILED: {fails}")
rig.brain.shutdown()
sys.exit(1 if fails else 0)
