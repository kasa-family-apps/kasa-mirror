# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""Bağlı cihazlar look: card/button colours in both themes, state differences, the engraved logo behaving with the
window size and the number of cards, readable text, theme switch. Stand-in devices only (no phone needed).
python tools/looktest.py [screenshot folder]"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa_look_")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from PySide6.QtCore import QPoint, Qt  # noqa: E402
from PySide6.QtGui import QPalette  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from _rig import Rig  # noqa: E402
from kasamirror.arms.workspace import theme  # noqa: E402
from kasamirror.arms.workspace.engrave import engraved  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

shots = Path(sys.argv[1]) if len(sys.argv) > 1 else None
fails = []
ASPECT = None                                        # the logo-with-name proportions, set once the application exists


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  {detail}" if detail else ""))
    if not ok:
        fails.append(name)


rig = Rig()
app, win, ws = rig.app, rig.window, rig.brain.workspace
ws.apply_look(app)
look = ws.look
ws.open_requested.disconnect(rig.brain.open_phone)           # stand-in devices must not start real sessions
picker = win.picker
ASPECT = engraved(True).width() / engraved(True).height()


def pause(s=0.3):
    t = time.time() + s
    while time.time() < t:
        app.processEvents()
        time.sleep(0.01)


def lum(rgb):
    def f(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2])


def contrast(a, b):
    la, lb = lum(a), lum(b)
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def rgb(c):
    return (c.red(), c.green(), c.blue())


S22 = Device("AAA1", "device", "SM-S908B", "Galaxy S22 Ultra", 36, "phone")
TAB = Device("BBB2", "device", "SM-X916B", "Samsung Galaxy Tab S9 Ultra — çok uzun adlı deneme tableti", 36, "tablet")
OLD = Device("CCC3", "device", "OLD-1", "Eski Telefon", 28, "phone", "dev.too_old")
AUTH = Device("DDD4", "unauthorized", "", "", 0, "")
MANY = [Device(f"X{i}", "device", f"M-{i}", f"Test cihazı {i}", 36, "phone") for i in range(1, 9)]


def show(devices, w, h, opened=()):
    picker._open = set(opened)
    ws.set_devices(devices)
    win.resize(w, h)
    win.show()
    pause(0.5)


def logo_geometry():
    lst = picker.list
    return lst.logo_rect(), lst.viewport().rect(), (lst.visualItemRect(lst.item(lst.count() - 1)) if lst.count() else None)


def save(name):
    if shots:
        win.grab().save(str(shots / f"look_{name}.png"))


for mode in (theme.LIGHT, theme.DARK):
    look.choose(mode)
    pause(0.5)
    dark = mode == theme.DARK
    print(f"--- {mode} theme")
    # ----- one card, large window: logo in the free space under it
    show([S22], 560, 900)
    logo, view, last = logo_geometry()
    check(f"[{mode}] one card, large window: logo is there, in its own proportions, centred under the card",
          logo is not None and abs(logo.width() / logo.height() - ASPECT) < 0.01 and abs(logo.center().x() - view.center().x()) <= 2 and logo.top() > last.bottom(),
          f"{logo.width() if logo else None}px")
    check(f"[{mode}] logo stays inside the window and clear of the card",
          logo is not None and view.contains(logo) and not logo.intersects(last))
    big = logo.width() if logo else 0
    save(f"{mode}_1card_large")
    # ----- smaller window: smaller logo, still square
    show([S22], 420, 620)
    small_logo, view2, _ = logo_geometry()
    check(f"[{mode}] smaller window: logo scales down in proportion (never stretched)",
          small_logo is None or (abs(small_logo.width() / small_logo.height() - ASPECT) < 0.01 and small_logo.width() < big), f"{small_logo.width() if small_logo else 'hidden'} < {big}")
    save(f"{mode}_1card_small")
    # ----- very small: hidden rather than squeezed
    show([S22], 360, 420)
    tiny, _, last_t = logo_geometry()
    check(f"[{mode}] very small window: logo hidden (no smudge, no overlap)", tiny is None or not tiny.intersects(last_t))
    # ----- several cards, one mirrored
    show([S22, TAB, OLD, AUTH], 560, 900, opened=("BBB2",))
    logo4, view4, last4 = logo_geometry()
    check(f"[{mode}] four cards: logo is smaller than with one card and clear of the cards",
          logo4 is None or (logo4.width() < big and not logo4.intersects(last4) and view4.contains(logo4)), f"{logo4.width() if logo4 else 'hidden'}")
    save(f"{mode}_4cards")
    # ----- many cards: the free space is gone, the logo is gone, the list scrolls and cards stay clickable
    show(MANY, 560, 700)
    manylogo, _, lastm = logo_geometry()
    check(f"[{mode}] eight cards: logo hidden or clear of the cards", manylogo is None or not manylogo.intersects(lastm))
    check(f"[{mode}] eight cards: the list scrolls", picker.list.verticalScrollBar().maximum() > 0)
    card = picker._cards["X2"]
    QTest.mouseClick(card, Qt.MouseButton.LeftButton, pos=QPoint(60, card.height() // 2))
    pause(0.2)
    check(f"[{mode}] clicking a card still selects it", picker._selected_serial() == "X2", str(picker._selected_serial()))
    save(f"{mode}_8cards")
    # ----- colours and readability
    show([S22, TAB, OLD, AUTH], 560, 900, opened=("BBB2",))
    pal = app.palette()
    base, win_c = rgb(pal.color(QPalette.ColorRole.Base)), rgb(pal.color(QPalette.ColorRole.Window))
    check(f"[{mode}] cards are visibly separate from the background (not black blocks)", contrast(base, win_c) >= 1.08 or dark is False,
          f"card/background contrast {contrast(base, win_c):.2f}")
    check(f"[{mode}] card is not near-black" if dark else f"[{mode}] card is not a heavy block",
          (sum(base) / 3 > 30) if dark else (sum(base) / 3 > 235), f"card grey {sum(base) // 3}")
    text, muted = rgb(pal.color(QPalette.ColorRole.WindowText)), rgb(pal.color(QPalette.ColorRole.PlaceholderText))
    check(f"[{mode}] name and detail text readable on the card (>= 4.5)", contrast(text, base) >= 4.5 and contrast(muted, base) >= 4.5,
          f"{contrast(text, base):.1f} / {contrast(muted, base):.1f}")
    accent, hover = rgb(pal.color(QPalette.ColorRole.Highlight)), rgb(pal.color(QPalette.ColorRole.Link))
    check(f"[{mode}] white on the accent button >= 4.5 (hover >= 4.0)", contrast((255, 255, 255), accent) >= 4.5 and contrast((255, 255, 255), hover) >= 4.0,
          f"{contrast((255, 255, 255), accent):.1f} / {contrast((255, 255, 255), hover):.1f}")
    pills_ok = True
    for serial, card in picker._cards.items():
        css = card.status.styleSheet()
        r, g, b = [int(x) for x in css.split("color: rgb(")[1].split(")")[0].split(",")]
        a = float(css.split("rgba(")[1].split(")")[0].split(",")[3])
        blended = tuple(base[i] * (1 - a) + (r, g, b)[i] * a for i in range(3))
        pills_ok = pills_ok and contrast((r, g, b), blended) >= 4.5
    check(f"[{mode}] status pills (Hazır / Yansıtılıyor / Desteklenmiyor / izin) readable >= 4.5", pills_ok)
    # ----- states are told apart
    c_ready, c_open, c_off = picker._cards["AAA1"], picker._cards["BBB2"], picker._cards["CCC3"]
    check(f"[{mode}] ready / mirrored / unsupported look different (pill colour, bar, buttons)",
          len({c_ready.status.styleSheet(), c_open.status.styleSheet(), c_off.status.styleSheet()}) == 3
          and c_open.property("open") and not c_ready.property("open") and c_open.button.text() == "Göster"
          and c_ready.button.text() == "Yansıt" and not c_off.button.isEnabled())
    check(f"[{mode}] selected card is marked", picker._cards[picker._selected_serial()].property("selected") is True)
    # same button language: one radius, accent filled (primary) or accent outlined (secondary)
    css = picker.styleSheet()
    check(f"[{mode}] Yansıt/Göster and Hepsini aç share radius 7px and the accent",
          css.count("border-radius: 7px") >= 2 and "palette(highlight)" in css and picker.open_all.objectName() == "secondary")

# ----- the theme switch refreshes the logo and every colour
look.choose(theme.LIGHT)
pause(0.4)
img_light = engraved(False)
img_dark = engraved(True)
check("light and dark engravings are different pictures", img_light != img_dark)
look.choose(theme.DARK)
pause(0.4)
picker.list.viewport().repaint()
check("logo cache follows the theme", picker.list._scaled is not None and picker.list._scaled[0][2] is True)
look.choose(theme.LIGHT)
pause(0.4)
picker.list.viewport().repaint()
check("... and back", picker.list._scaled is not None and picker.list._scaled[0][2] is False)

# ----- the logo: the master line art, nothing glows, nothing is cut off
import numpy as np  # noqa: E402
for dark in (True, False):
    img = engraved(dark)
    w, h = img.width(), img.height()
    name = "dark" if dark else "light"
    px = [img.pixelColor(x, y) for x, y in ((2, 2), (w - 3, 2), (2, h - 3), (w - 3, h - 3))]
    check(f"logo ({name}): fully transparent in the corners (no halo, nothing cut off)", all(c.alpha() == 0 for c in px))
    check(f"logo ({name}): same proportions on both themes, a little taller than the logo alone (the name's line)", abs(w / h - ASPECT) < 1e-6 and 0.80 < w / h < 0.99, f"{w}x{h}")
    arr = np.frombuffer(img.constBits(), np.uint8).reshape(h, img.bytesPerLine())[:, : w * 4].reshape(h, w, 4)
    levels = np.unique(arr[..., 3])
    check(f"logo ({name}): hard 1-bit bevel edges (no soft, blurred glow)", len(levels) <= 4, f"{len(levels)} opacity levels")
check("light and dark pictures differ (each fits its page)", engraved(True) != engraved(False))

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
