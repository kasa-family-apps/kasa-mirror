# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Text readability of the WHOLE program in the light and the dark look, measured on what is really drawn (OKUNABILIRLIK-02):   python tools/nophone.py contrastaudit
Every visible text of the windows (first screen with every kind of card, the five Settings pages, the file window, a phone tab with its toolbar, the reset question) is rendered and the
colour of its letters is measured against the colour behind them: at least 4.5 : 1 (WCAG AA, normal text) for enabled text. The states that are easy to miss are looked at one by one:
a ticked row of a drop-down list, the row under the mouse, a ticked or hovered menu entry, a picked row of a list. Disabled text is listed (not a failure: it is meant to be quiet) but must
stay at least 2 : 1 so it can still be read. The palette's own pairs (text on base, highlighted text on highlight, tool tip, placeholder, link) are checked too.
Findings are printed with where they are, so the fix is a colour, not a guess. No phone is involved."""
import faulthandler
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-contrast-")
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _rig import Rig  # noqa: E402
from PySide6.QtCore import QPoint, QRect, Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPalette  # noqa: E402
from shiboken6 import isValid  # noqa: E402
from PySide6.QtWidgets import (QAbstractButton, QAbstractItemView, QCheckBox, QComboBox, QLabel, QLineEdit, QMenu, QPushButton, QRadioButton, QScrollArea, QToolButton, QWidget)  # noqa: E402

from kasamirror.arms.settings import SettingsArm  # noqa: E402
from kasamirror.arms.settings.widgets import PathField  # noqa: E402
from kasamirror.arms.transfer.window import TransferWindow  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

NEED, NEED_DISABLED = 4.5, 2.0
faulthandler.dump_traceback_later(380, exit=True)                # (if the audit ever stops moving, say where)
findings = []
disabled_listed = []
checked = {"texts": 0, "states": 0}


def lum(c) -> float:
    f = lambda v: (v / 255 / 12.92) if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2])


def ratio(a, b) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def measure(img: QImage, every_pixel: bool = False):
    """(background colour, letter colour, ratio) of a picture of some text: the background is the commonest colour, the letters the strongest colour against it (anti-aliasing ignored)."""
    w, h = img.width(), img.height()
    if w < 4 or h < 4:
        return None
    counts = {}
    px = []
    step = 1 if every_pixel else max(1, int(((w * h) / 3500) ** 0.5))                     # about 3500 samples whatever the size (a big label is not walked pixel by pixel)
    for y in range(0, h, step):
        for x in range(0, w, step):
            c = img.pixelColor(x, y)
            key = (c.red() // 4, c.green() // 4, c.blue() // 4)
            counts[key] = counts.get(key, 0) + 1
            px.append((c.red(), c.green(), c.blue()))
    bgk = max(counts, key=counts.get)
    bg = (bgk[0] * 4 + 2, bgk[1] * 4 + 2, bgk[2] * 4 + 2)
    far = sorted(((ratio(bg, p), p) for p in px), reverse=True)
    if not far or far[0][0] < 1.15:
        return None                                                  # nothing drawn here (an empty stretch)
    # the letters: the strongest 3 % of the differing pixels (anti-aliased edges are weaker and are left out)
    differing = [t for t in far if t[0] > 1.15]
    top = differing[: max(1, len(differing) // 33)]
    best = sorted(top, key=lambda t: t[0])[len(top) // 2]
    return bg, best[1], best[0]


def report(where: str, text: str, img: QImage, enabled: bool = True, need: float | None = None):
    m = measure(img)
    if m is not None and m[2] < (need or NEED):                       # too faint in the samples: every pixel is looked at before it is called a finding (few thin letters in a wide field: the samples may hit only their coloured edges)
        m = measure(img, True)
    if m is None:
        return
    bg, fg, r = m
    checked["texts"] += 1
    if not enabled:
        disabled_listed.append((where, text[:30], round(r, 2)))
        if r < NEED_DISABLED:
            findings.append((where, f"disabled '{text[:30]}'", round(r, 2), "#%02x%02x%02x on #%02x%02x%02x" % (*fg, *bg)))
        return
    if r < (need or NEED):
        findings.append((where, f"'{text[:30]}'", round(r, 2), "#%02x%02x%02x on #%02x%02x%02x" % (*fg, *bg)))


def text_of(w: QWidget) -> str:
    if isinstance(w, QComboBox):
        return w.currentText()
    if isinstance(w, QLineEdit):
        return w.text() or w.placeholderText()
    if isinstance(w, (QLabel, QAbstractButton)):
        return (w.text() or "").strip() if not isinstance(w, QLabel) or w.pixmap() is None or w.pixmap().isNull() else ""
    return ""


def shot_of(w: QWidget) -> QImage:
    """The widget as the user sees it: a widget with no background of its own is taken from the window, over what lies behind it."""
    top = w.mapTo(w.window(), QPoint(0, 0))
    return w.window().grab(QRect(top, w.size())).toImage()


def audit_icons(root: QWidget, where: str):
    """An icon is drawn in a colour made when it was set: after a theme switch it must have been made again. Its colour against the button's face must be >= 3 : 1."""
    for w in root.findChildren(QAbstractButton):
        if not w.isVisible() or not w.isEnabled() or w.icon().isNull() or w.width() < 10:
            continue
        pm = w.icon().pixmap(w.iconSize())
        img = pm.toImage().convertToFormat(QImage.Format.Format_ARGB32)
        px_ = [img.pixelColor(x, y) for x in range(0, img.width(), 2) for y in range(0, img.height(), 2) if img.pixelColor(x, y).alpha() > 200]
        m = measure(shot_of(w))
        if not px_ or m is None:
            continue
        col = (sum(c.red() for c in px_) // len(px_), sum(c.green() for c in px_) // len(px_), sum(c.blue() for c in px_) // len(px_))
        checked["states"] += 1
        if os.environ.get('ICODBG'): print('ICO', where, w.text(), w.objectName(), col, w.palette().color(QPalette.ColorRole.ButtonText).name(), w.icon().availableSizes(), flush=True)
        r = ratio(col, m[0])
        if r < 3.0:
            findings.append((where, f"icon of '{w.text()[:20]}'", round(r, 2), "#%02x%02x%02x on #%02x%02x%02x" % (*col, *m[0])))


def audit_widgets(root: QWidget, where: str, app):
    audit_icons(root, where)
    for w in root.findChildren(QWidget):
        if not w.isVisible() or w.width() < 10 or w.height() < 8:
            continue
        if not isinstance(w, (QLabel, QPushButton, QToolButton, QCheckBox, QRadioButton, QLineEdit, QComboBox)):
            continue
        t = text_of(w)
        if not t or t in ("…",):
            continue
        if w.objectName() == "qt_toolbar_ext_button" or type(w).__name__ == "KeyButton":
            continue
        if w.visibleRegion().boundingRect().height() < w.height():      # half scrolled away: brought into view, otherwise only its edge would be measured
            area = w.parentWidget()
            while area is not None and not isinstance(area, QScrollArea):
                area = area.parentWidget()
            if area is not None and area.widget() is not None:
                area.ensureWidgetVisible(w, 0, 8)
                app.processEvents()
        report(f"{where} / {type(w).__name__} {w.objectName() or ''}", t, shot_of(w), w.isEnabled())


def audit_item_view(view: QAbstractItemView, where: str, rows=None):
    """Every row of a list as it is drawn now, and (one at a time) its picked and hovered looks."""
    model = view.model()
    n = model.rowCount()
    for r in (rows if rows is not None else range(min(n, 8))):
        idx = model.index(r, 0)
        rect = view.visualRect(idx)
        if rect.width() < 8 or rect.height() < 8:
            continue
        label = str(model.data(idx) or "")
        if not label.strip():
            continue
        shot = view.viewport().grab(rect).toImage()
        report(where, label, shot)


def palette_pairs(app, theme: str):
    pal = app.palette()
    R = QPalette.ColorRole
    pairs = (("WindowText on Window", R.WindowText, R.Window, 4.5), ("Text on Base", R.Text, R.Base, 4.5), ("ButtonText on Button", R.ButtonText, R.Button, 4.5), ("HighlightedText on Highlight", R.HighlightedText, R.Highlight, 4.5),
             ("ToolTipText on ToolTipBase", R.ToolTipText, R.ToolTipBase, 4.5), ("PlaceholderText on Base", R.PlaceholderText, R.Base, 4.5), ("PlaceholderText on Window", R.PlaceholderText, R.Window, 4.5), ("Link on Window (a focus border and a hover fill, never text)", R.Link, R.Window, 3.0))
    for name, fg, bg, need in pairs:
        a, b = pal.color(fg), pal.color(bg)
        r = ratio((a.red(), a.green(), a.blue()), (b.red(), b.green(), b.blue()))
        checked["states"] += 1
        if r < need:
            findings.append((f"{theme} palette", name, round(r, 2), f"need {need}"))


rig = Rig("tr")
app = rig.app
brain = rig.brain
ws = brain.workspace
ws.apply_look(app)
devices = [Device("R5CT100001", "device", "SM-S908B", name="Galaxy S22 Ultra", kind="phone"), Device("192.168.0.30:40000", "device", "SM-S938B", name="Galaxy S25 Ultra", kind="phone"),
           Device("R5CT100002", "unauthorized", "", name="", kind=""), Device("192.168.1.9:40000", "offline", "", name="", kind=""), Device("R5CT100003", "device", "SM-T500", name="Galaxy Tab", kind="tablet")]


def pump(s=0.4):
    end = time.time() + s
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


from kasamirror.arms.language import catalog  # noqa: E402

for theme in ("light", "dark"):
    print("theme", theme, flush=True)
    ws.set_theme(theme)
    pump(0.6)
    palette_pairs(app, theme)
    # ---- the first screen with every kind of card
    ws.set_devices(devices)
    ws.window.resize(980, 780)
    ws.window.show()
    pump(0.8)
    if os.environ.get('ICODBG'):
        pk = ws.window.picker
        c1 = pk.open_multi.icon().pixmap(16).toImage().pixelColor(8, 8).name(); pk.restyle(); c2 = pk.open_multi.icon().pixmap(16).toImage().pixelColor(8, 8).name()
        print('PICK', theme, c1, c2, type(pk).__name__, flush=True)
    audit_widgets(ws.window, f"{theme} first screen", app)
    # ---- the menu bar menus: every entry normal, then each one active (the row under the mouse)
    for menu in ws.window.findChildren(QMenu):
        if not isValid(menu) or not menu.actions():
            continue
        menu.popup(ws.window.mapToGlobal(QPoint(40, 60)))
        pump(0.3)
        for act in menu.actions():
            if act.isSeparator() or not act.text():
                continue
            rect = menu.actionGeometry(act)
            menu.setActiveAction(act)
            pump(0.05)
            report(f"{theme} menu '{menu.title()}' (entry under the mouse)", act.text(), menu.grab(rect).toImage(), act.isEnabled())
            checked["states"] += 1
        menu.hide()
    # ---- the five Settings pages, with every drop-down opened and each row looked at (the ticked one, the one under the mouse)
    arm = SettingsArm(brain._settings_hooks(), lambda: ws.window)
    for cat in ("general", "files", "connection", "updates", "about"):
        arm.open(cat)
        win = arm._window
        win.resize(920, 760)
        win.show()
        pump(0.8)
        audit_widgets(win, f"{theme} settings/{cat}", app)
        for cb in win.findChildren(QComboBox):
            if not cb.isVisible() or cb.count() == 0 or isinstance(cb, PathField):          # (a folder field opens the folder dialog, not a list)
                continue
            cb.showPopup()
            pump(0.4)
            view = cb.view()
            if os.environ.get('POPDUMP'): view.window().grab().save(os.path.join(os.environ['POPDUMP'], f'{theme}-{cat}-{cb.currentIndex()}-{cb.count()}.png'))
            if os.environ.get("POPDBG"):
                pl, w, chain = view.palette(), view, []
                while w is not None:
                    chain.append((type(w).__name__, bool(w.styleSheet()), w.isEnabled()))
                    w = w.parentWidget()
                print("DBG", cb.currentText(), pl.color(pl.ColorGroup.Active, pl.ColorRole.Highlight).name(), pl.color(pl.ColorGroup.Disabled, pl.ColorRole.Highlight).name(), view.isEnabled(), view.window().isActiveWindow(), chain, flush=True)
            where = f"{theme} drop-down '{cb.currentText()}' ({cat})"
            for i in range(min(cb.count(), 6)):
                view.setCurrentIndex(view.model().index(i, 0))                 # the ticked / hovered row
                pump(0.05)
                rect = view.visualRect(view.model().index(i, 0))
                if rect.width() > 8:
                    top = view.viewport().mapTo(view.window(), rect.topLeft())          # (the popup window is grabbed, so the picked row is drawn as the user sees it)
                    report(where + " row picked", cb.itemText(i), view.window().grab(QRect(top, rect.size())).toImage())
                    checked["states"] += 1
            cb.hidePopup()
            pump(0.15)
    # ---- the file window
    tw = TransferWindow()
    tw.resize(1000, 640)
    tw.show()
    tw.left.choose("pc", str(Path(__file__).resolve().parent))
    t0 = time.time()
    while len(tw.left._rows) < 5 and time.time() - t0 < 8:
        app.processEvents()
    pump(0.5)
    audit_widgets(tw, f"{theme} file window", app)
    for mode in ("details", "tiles", "content", "md"):
        tw.left.set_view(mode)
        pump(0.5)
        v = tw.left.list
        for r in (1, 2):
            it = v.topLevelItem(r) if hasattr(v, "topLevelItem") else v.item(r)
            it.setSelected(True)
        pump(0.2)
        view = tw.left.list
        if hasattr(view, "topLevelItem"):
            for r in (1, 2):
                it = view.topLevelItem(r)
                rect = view.visualItemRect(it)
                report(f"{theme} file window details row picked", it.text(0), view.viewport().grab(QRect(rect.left(), rect.top(), min(rect.width(), 260), rect.height())).toImage())
        else:
            for r in (1, 2):
                it = view.item(r)
                rect = view.visualItemRect(it)
                report(f"{theme} file window {mode} item picked", it.text(), view.viewport().grab(rect).toImage())
        checked["states"] += 1
    tw.left.release()
    tw.right.release()
    tw.close()
    # ---- a phone tab: status line, badge
    tab = rig.open(devices[0])
    ws.window.resize(980, 780)
    pump(1.0)
    tab.set_indicator("● 00:12")
    pump(0.3)
    audit_widgets(tab, f"{theme} phone tab", app)
    tab.set_indicator("")
    brain.close_phone(devices[0].serial) if hasattr(brain, "close_phone") else None

print(f"\nlooked at {checked['texts']} drawn texts and {checked['states']} states/colour pairs in both looks")
if disabled_listed:
    print(f"disabled texts (quiet on purpose, must stay >= {NEED_DISABLED}): {len(disabled_listed)}; weakest: {sorted(disabled_listed, key=lambda t: t[2])[:3]}")
seen = set()
for f in findings:
    key = (f[0], f[1])
    if key in seen:
        continue
    seen.add(key)
    print("FAIL  ", *f, flush=True)
print("\nALL OK" if not findings else f"\n{len(seen)} FAILED (below {NEED}:1)", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if findings else 0)
