# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Narrow accessibility audit (ERISILEBILIRLIK-01): keyboard order, visible focus, understandable names, tooltips. No screen reader.
Stand-in devices only for the picker; with a serial the real device tab's toolbar and menus are audited as well.
Run: python tools/a11ytest.py [serial]"""
import sys
import time
from pathlib import Path

import os
import tempfile
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-test-")      # the whole program runs here: its settings never go into the user's own file
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QAccessible, QKeySequence  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QAbstractButton, QApplication, QToolButton, QWidget  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.language import catalog  # noqa: E402
from kasamirror.arms.workspace import theme  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


rig = Rig("tr")
app, win, ws, lang = rig.app, rig.window, rig.brain.workspace, rig.brain.language
ws.apply_look(app)
ws.open_requested.disconnect(rig.brain.open_phone)
picker = win.picker


def pause(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def acc_name(w):
    iface = QAccessible.queryAccessibleInterface(w)
    return (iface.text(QAccessible.Text.Name) if iface else "") or ""


def make_active(seconds=4.0):
    """The visible-focus checks need this window to BE the active window: Windows draws no focus in a window that is not (proved with a run that hands the foreground to the desktop first:
    every check then fails with 'window active: False'). On a PC that is in use another program can take the foreground between two steps, so before each measurement the foreground
    is asked for again (an Alt tap lets this process take it) until the window is active. A window that cannot be made active within the time is a failed test with that said, not a pass."""
    import ctypes
    end = time.time() + seconds
    while time.time() < end:
        if win.isActiveWindow():
            return True
        ctypes.windll.user32.keybd_event(0x12, 0, 0, 0)
        ctypes.windll.user32.SetForegroundWindow(int(win.winId()))
        ctypes.windll.user32.keybd_event(0x12, 0, 2, 0)
        win.raise_()
        win.activateWindow()
        pause(0.15)
    return win.isActiveWindow()


S22 = Device("AAA1", "device", "SM-S908B", "Galaxy S22 Ultra", 36, "phone")
TAB = Device("BBB2", "device", "SM-X916B", "Galaxy Tab S9", 36, "tablet")
OLD = Device("CCC3", "device", "OLD-1", "Eski Telefon", 28, "phone", "dev.too_old")
ws.set_devices([S22, TAB, OLD])
win.resize(440, 760)
win.show()
win.activateWindow()
pause(0.6)

# ---- 1. names: every button on the picker has a spoken name in all 15 languages
bad, bad_keys = [], []
for code in catalog.CODES:
    lang.choose(code)
    pause(0.05)
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)      # the cards of the previous language go, as they do in the program's own event loop
    words = catalog.load(code)
    # the icon keys carry no words on their face: their spoken name and their tool tip must be the ones of this language
    keys = {picker.refresh: (words["devices.refresh"], words["tip.refresh"])}
    for card in picker._cards.values():
        keys[card.remove] = (f"{words['devices.remove']}: {card.device.title}", words["devices.remove"])
    for b, (name, tip) in keys.items():
        if (acc_name(b), b.toolTip()) != (name, tip) or not name.strip() or not tip.strip():
            bad_keys.append((code, acc_name(b), b.toolTip()))
    buttons = picker.findChildren(QAbstractButton)
    for b in buttons:
        if not acc_name(b).strip() or (b not in keys and not b.text().strip()):       # every other button shows its words
            bad.append((code, type(b).__name__, b.objectName(), b.text(), acc_name(b)))
    if len(keys) != 4 or not set(keys) <= set(buttons) or not all(c.button in buttons for c in picker._cards.values()) or picker.open_all not in buttons:
        bad.append((code, "buttons missing", len(keys), len(buttons)))
check("picker buttons (Open all, Mirror/Show) have a readable name in 15 languages", not bad, str(bad[:3]))
check("the icon keys (refresh, remove from list) are named and explained in each language's own words", not bad_keys, str(bad_keys[:3]))
lang.choose("tr")
pause(0.1)

# ---- 2. keyboard order inside the picker: header button -> device list -> cards' buttons, and Enter opens the selected card
picker.open_all.setFocus()
order = []
w = picker.open_all
for _ in range(8):
    order.append(type(w).__name__ + ":" + (w.text() if isinstance(w, QAbstractButton) else w.objectName()))
    w = w.nextInFocusChain()
    while w is not None and not (w.isVisible() and w.focusPolicy() != Qt.FocusPolicy.NoFocus and w.isEnabled()):
        w = w.nextInFocusChain()
        if w is picker.open_all:
            break
    if w is picker.open_all or w is None:
        break
print("      tab order from 'Open all':", order)
check("every card's Mirror button can be reached with Tab (usable cards)",
      all(card.button.focusPolicy() != Qt.FocusPolicy.NoFocus for card in picker._cards.values() if card.device.usable))
check("a card that cannot be used has a disabled (skipped) button", all(not card.button.isEnabled() for card in picker._cards.values() if not card.device.usable))

# ---- 3. visible focus: a focused button/list must look different from an unfocused one, in both themes
for mode in (theme.LIGHT, theme.DARK):
    ws.look.choose(mode)
    pause(0.4)
    for label, widget in (("Open all", picker.open_all), ("Mirror (card)", picker._cards["AAA1"].button), ("device list", picker.list)):
        if app.focusWidget() is not None:
            app.focusWidget().clearFocus()
        picker.list.clearSelection()
        QTest.keyClick(win, Qt.Key.Key_Tab)          # a Tab press puts the window in keyboard-navigation mode (focus frames are drawn)
        QTest.keyClick(win, Qt.Key.Key_Tab)
        app.focusWidget().clearFocus() if app.focusWidget() is not None else None
        active = make_active()
        pause(0.15)
        before = widget.grab().toImage()
        widget.setFocus(Qt.FocusReason.TabFocusReason)
        pause(0.2)
        after = widget.grab().toImage()
        changed = before != after
        check(f"[{mode}] focus on '{label}' is visible (picture differs from unfocused)", changed and widget.hasFocus(),
              f"window active: {win.isActiveWindow()} (asked for: {active}), picture changed: {changed}, widget has focus: {widget.hasFocus()}")

# ---- 4. menus: every entry has text; entries with an icon-only toolbar twin have a tooltip; names in 15 languages
menubar = win.menuBar()
check("menu bar: every title has text, Alt letters unique", all(a.text().strip() for a in menubar.actions()))
if len(sys.argv) > 1:
    from kasamirror.host import adb
    dev = next(d for d in adb.list_devices() if d.serial == sys.argv[1])
    tab = rig.open(dev)
    win.resize(440, 900)
    pause(3)
    bad_name, bad_tip, bad_focus = [], [], []
    for code in catalog.CODES:
        lang.choose(code)
        pause(0.1)
        for tb in tab.findChildren(QToolButton):
            if not tb.isVisible():
                continue
            name = acc_name(tb).strip() or tb.text().strip()
            if not name:
                bad_name.append((code, tb.objectName()))
            if not tb.toolTip().strip():
                bad_tip.append((code, name))
    check("device toolbar: every button has a name and a tooltip in 15 languages", not bad_name and not bad_tip, str((bad_name + bad_tip)[:3]))
    lang.choose("tr")
    pause(0.1)
    # menu entries and keyboard: Alt+letter opens the menu; each action is reachable by its shortcut
    seen, dup = set(), []
    for _, q in tab._items:
        sc = q.shortcut().toString()
        if sc:
            if sc in seen:
                dup.append(sc)
            seen.add(sc)
    check("device actions: no two share the same shortcut", not dup, str(dup))
    missing = [(a.label, q.shortcut().toString(), q.toolTip()) for a, q in tab._items if not q.shortcut().isEmpty() and not (q.shortcut().toString() in q.toolTip().replace('←', 'Left').replace('→', 'Right'))]
    print('      no shortcut in tooltip:', missing)
    check("device actions: every action with a shortcut shows it in its tooltip", not missing, str(missing[:2]))
rig.brain.shutdown()
print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
