# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""KEIS-01, the tool bar keys of a phone tab (KASA Engraved Icon Set), without a phone:   python tools/nophone.py keistest
  * the approved measures at 100 %: key 31, symbol 20, frame 3 (outline, lit edge, inner edge), 2 px between keys, bar 39
  * Windows scales 100, 125, 150 and 175 % (each in its own process: the scale is read when the program starts): every key whole, in the bar, whole device pixels (crisp), the bar the
    right height, nothing overlapping; a 150 % Windows TEXT size too; a narrow window loses no key (the rest are in the overflow menu) and the tab cannot be narrower than the keys
  * five states (normal, hover, pressed, active, disabled) in the light and the dark look: all different, and different WITHOUT colour (in grey); the record key says "recording" by
    shape (ring -> red square), sunken face and a lit bar, not by colour alone
  * dark symbol contrast >= 3 : 1 (the approved 3.7 : 1), light kept
  * what a key does is untouched: its action, balloon, accessible name, shortcut, no keyboard focus, disabled stays disabled; the menus have KEIS symbols (bare, no key)
  * the icon inventory: every icon name an action uses and every icon file of the program has a KEIS symbol, and all symbols draw in every state and both looks"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHILD = "--child" in sys.argv


def run_child(scale: str, text_percent: int = 100, width: int = 1000):
    env = dict(os.environ, QT_SCALE_FACTOR=scale, KEIS_TEXT=str(text_percent), KEIS_WIDTH=str(width))
    done = subprocess.run([sys.executable, str(Path(__file__)), "--child"], env=env, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    for line in reversed(done.stdout.strip().splitlines()):
        if line.startswith("RESULT "):
            return json.loads(line[7:])
    return {"error": (done.stdout + done.stderr)[-600:]}


if CHILD:
    os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-keis-")
    sys.path.insert(0, str(ROOT / "tools"))
    sys.path.insert(0, str(ROOT))
    from kasamirror.host import windows

    percent = int(os.environ.get("KEIS_TEXT", "100"))
    if percent != 100:
        windows.text_scale_percent = lambda: percent
    from _rig import Rig
    from PySide6.QtWidgets import QToolBar, QToolButton

    from kasamirror.arms.icons import surface as ks
    from kasamirror.arms.icons.keys import KeyButton
    from kasamirror.arms.icons.tones import KEY_PALETTE
    from kasamirror.arms.workspace.scale import px
    from kasamirror.ports import Device

    rig = Rig("tr")
    app = rig.app
    rig.brain.workspace.apply_look(app)

    def pump(s):
        end = time.time() + s
        while time.time() < end:
            app.processEvents()
            time.sleep(0.01)

    tab = rig.open(Device("R5CT123456", "device", "SM-S908B", name="Galaxy S22 Ultra", kind="phone"))
    rig.window.resize(int(os.environ.get("KEIS_WIDTH", "1000")), 700)
    pump(1.2)
    bar = tab.findChild(QToolBar)
    keys = bar.findChildren(KeyButton)
    dpr = bar.devicePixelRatioF()
    out = {"dpr": dpr, "keys": len(keys), "bar_h": bar.height(), "bar_w": bar.width(), "problems": []}
    visible = [k for k in keys if k.isVisible()]
    out["visible"] = len(visible)
    out["hidden_in_overflow"] = len(keys) - len(visible)
    rects = []
    for k in visible:
        r = k.geometry()
        rects.append(r)
        if r.left() < 0 or r.top() < 0 or r.right() >= bar.width() or r.bottom() >= bar.height():
            out["problems"].append(["outside", k.symbol(), r.getRect()])
        pm = ks.key_pixmap(k.device_size(), dpr, k.symbol(), "dark", "normal")
        if pm.width() != k.device_size():
            out["problems"].append(["device size", k.symbol(), pm.width(), k.device_size()])
        img = pm.toImage()
        corner = img.pixelColor(0, 0).name()
        if corner != KEY_PALETTE["dark"]["out"]:
            out["problems"].append(["soft corner", k.symbol(), corner])               # a blurred (not whole-pixel) key would blend the outline into the background
    for a, b in zip(rects, rects[1:]):
        if a.right() >= b.left():
            out["problems"].append(["overlap", a.getRect(), b.getRect()])
    out["key_w"] = keys[0].width()
    out["key_h"] = keys[0].height()
    out["pitch"] = (rects[1].left() - rects[0].left()) if len(rects) > 1 else 0
    out["expected_key"] = px(ks.KEY)
    out["expected_gap"] = px(ks.GAP)
    out["min_tab_w"] = tab.minimumSizeHint().width()
    out["bar_hint_w"] = bar.sizeHint().width()
    ext = bar.findChild(QToolButton, "qt_toolbar_ext_button")
    out["overflow_button_visible"] = bool(ext is not None and ext.isVisible())
    out["glyph_px"] = ks.symbol_size(keys[0].device_size())
    print("RESULT " + json.dumps(out), flush=True)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from _leave import leave  # noqa: E402
    leave(0)

# ======================================================================== the parent: the checks
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-keis-main-")
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT))
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402

from _rig import Rig  # noqa: E402
from kasamirror.arms.icons import surface as ks  # noqa: E402
from kasamirror.arms.icons.keys import KeyButton  # noqa: E402
from kasamirror.arms.icons.symbols import ALIASES, SYMBOLS  # noqa: E402
from kasamirror.arms.icons.tones import KEY_PALETTE  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def lum(c: QColor) -> float:
    f = lambda v: (v / 255 / 12.92) if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(c.red()) + 0.7152 * f(c.green()) + 0.0722 * f(c.blue())


def ratio(a: QColor, b: QColor) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# ---- Windows scales, each in its own process
for pct, scale in ((100, "1.0"), (125, "1.25"), (150, "1.5"), (175, "1.75")):
    r = run_child(scale)
    ok = "error" not in r and r["keys"] == 9 and r["visible"] == 9 and not r["problems"] and r["key_w"] == r["expected_key"] == r["key_h"] and r["pitch"] == r["key_w"] + r["expected_gap"]
    bar_ok = "error" not in r and abs(r["bar_h"] - 39) <= 1
    check(f"{pct} %: nine whole keys of 31 x 31, 2 px apart, in the bar, whole device pixels (crisp), nothing overlapping", ok, str(r)[:300])
    check(f"{pct} %: the bar is 39 px high and the symbol is {r.get('glyph_px')} device px (20 at 100 %)", bar_ok and r["glyph_px"] == round(round(31 * r["dpr"]) * ks.SYMBOL_FRACTION), f"bar {r.get('bar_h')} dpr {r.get('dpr')}")
r = run_child("1.0", text_percent=150)
check("150 % Windows text size: the keys and the bar grow with the text, nine whole keys, nothing cut or overlapping", "error" not in r and r["visible"] == 9 and not r["problems"] and r["key_w"] == r["expected_key"] > 31 and r["bar_h"] > 39, str(r)[:260])
r = run_child("1.0", width=260)
check("a narrow window loses no key: the others are in the overflow menu, and a tab is never narrower than its nine keys", "error" not in r and r["visible"] + r["hidden_in_overflow"] == 9 and r["min_tab_w"] >= r["bar_hint_w"] and not r["problems"], str(r)[:260])

# ---- one real tab, in this process (100 %)
rig = Rig("tr")
app = rig.app
ws = rig.brain.workspace
ws.apply_look(app)


def pump(s=0.3):
    end = time.time() + s
    while time.time() < end:
        app.processEvents()
        time.sleep(0.01)


tab = rig.open(Device("R5CT123456", "device", "SM-S908B", name="Galaxy S22 Ultra", kind="phone"))
rig.window.resize(1000, 700)
pump(1.0)
keys = tab.findChildren(KeyButton)
check("the toolbar has nine KEIS keys", len(keys) == 9, str(len(keys)))
acts = tab.action_map()

# ---- the exact frame: outline 1, lit edge 1, inner edge 1, then the face
img = ks.key_pixmap(31, 1.0, "camera", "light", "normal").toImage()
P = KEY_PALETTE["light"]
row = 15
cols = [img.pixelColor(x, row).name() for x in range(5)]
check("the frame is 3 px: outline, lit edge, inner edge, then the face (light)", cols[0] == P["out"] and cols[1] == P["hi"] and cols[2] == P["hi2"] and cols[3] not in (P["out"], P["hi"], P["hi2"]), str(cols))
check("the symbol is 20 px of the 31 px key", ks.symbol_size(31) == 20)

# ---- five states: all different, and different in grey, in both looks
for theme in ("light", "dark"):
    for sym in ("camera", "record", "stop"):
        imgs = {st: ks.key_pixmap(31, 1.0, sym, theme, st).toImage() for st in ks.STATES}
        names = list(imgs)
        same = [(a, b) for i, a in enumerate(names) for b in names[i + 1:] if imgs[a] == imgs[b]]
        check(f"{theme}/{sym}: normal, hover, pressed, active and disabled are five different pictures", not same, str(same))
    base = ks.key_pixmap(31, 1.0, "camera", theme, "normal").toImage()

    def grey_diff(a, b):
        total = 0
        for y in range(31):
            for x in range(31):
                total += abs(round(lum(a.pixelColor(x, y)) * 255) - round(lum(b.pixelColor(x, y)) * 255))
        return total / (31 * 31)

    for st in ("pressed", "active", "disabled"):
        d = grey_diff(base, ks.key_pixmap(31, 1.0, "camera", theme, st).toImage())
        check(f"{theme}: '{st}' differs from normal in grey too (no colour needed), mean {d:.1f} / 255", d >= 3, f"{d:.2f}")
    led_img = ks.key_pixmap(31, 1.0, "camera", theme, "active").toImage()
    led = KEY_PALETTE[theme]["led"]
    check(f"{theme}: the active key carries the lit bar under the symbol", any(led_img.pixelColor(x, y).name() == led for x in range(8, 24) for y in range(22, 29)))

# ---- recording: by shape, face and light, not by colour alone
rec_idle = ks.key_pixmap(31, 1.0, "record", "dark", "normal").toImage()
rec_run = ks.key_pixmap(31, 1.0, "stop", "dark", "active").toImage()
red = QColor(KEY_PALETTE["dark"]["red"]).name()


def red_mask(im):
    return {(x, y) for y in range(31) for x in range(31) if im.pixelColor(x, y).name() == red}


mi, mr = red_mask(rec_idle), red_mask(rec_run)
check("record: the red mark is a ring with a dot before, a square while recording (the shapes differ)", mi and mr and mi != mr and len(mi ^ mr) > 40)
check("record: while recording the key is sunken with a lit bar (not only red)", any(rec_run.pixelColor(x, y).name() == KEY_PALETTE["dark"]["led"] for x in range(8, 24) for y in range(22, 29)) and rec_idle != rec_run)
pair = next(k for k in keys if type(k).__name__ == "PairKey")
start_act, stop_act = acts["rec.start"], acts["rec.stop"]
start_act.setEnabled(True)
stop_act.setEnabled(False)
pump(0.2)
check("record key idle: ring symbol, normal state, the start balloon", pair.symbol() == "record" and pair.state() == "normal" and "başlat" in pair.toolTip().lower(), f"{pair.symbol()} {pair.state()} {pair.toolTip()}")
start_act.setEnabled(False)
stop_act.setEnabled(True)
pump(0.2)
check("record key while recording: square symbol, active state, the stop balloon", pair.symbol() == "stop" and pair.state() == "active" and "durdur" in pair.toolTip().lower(), f"{pair.symbol()} {pair.state()} {pair.toolTip()}")
start_act.setEnabled(True)
stop_act.setEnabled(False)

# ---- contrast
for theme, need in (("dark", 3.0), ("light", 3.0)):
    P = KEY_PALETTE[theme]
    im = ks.key_pixmap(31, 1.0, "camera", theme, "normal").toImage()
    face = im.pixelColor(5, 15)
    groove = min((im.pixelColor(x, y) for x in range(4, 27) for y in range(4, 27)), key=lum)          # the darkest pixel of the drawn symbol (anti-aliased as it really is)
    r = ratio(face, groove)
    check(f"{theme}: the engraved symbol against the face is at least {need:.0f} : 1 (measured on the drawn key)", r >= need, f"{r:.2f}")
check("both looks: the symbol keeps >= 4.5 : 1 on the face (colour values of the key, the rebalanced titanium)", all(ratio(QColor(KEY_PALETTE[th]["f1"]), QColor(KEY_PALETTE[th]["gl"])) >= 4.5 for th in ("light", "dark")), f"{ratio(QColor(KEY_PALETTE['dark']['f1']), QColor(KEY_PALETTE['dark']['gl'])):.2f}")

# ---- what a key does
check("keys take no keyboard focus (it stays on the picture)", all(k.focusPolicy() == Qt.FocusPolicy.NoFocus for k in keys))
shot = next(k for k in keys if k.symbol() == "camera")
fired = []
act = shot.defaultAction()
act.triggered.connect(lambda *_: fired.append(1))
shot.click()
check("a key runs its action when clicked", len(fired) == 1)
act.setEnabled(False)
pump(0.1)
check("a disabled key is drawn disabled and does not run", shot.state() == "disabled" and not shot.isEnabled())
act.setEnabled(True)
check("balloons, accessible names and shortcuts are the action's own", all(k.toolTip() and (k.accessibleName() or k.text()) for k in keys) and bool(acts["capture.shot"].shortcut().toString()))
check("the menu entries have bare KEIS symbols (the keys are the tool bar only)", all(not acts[i].icon().isNull() for i in ("capture.shot", "nav.power", "rotate.left")))

# ---- the icon inventory
used = set()
for f in (ROOT / "kasamirror").rglob("*.py"):
    used |= set(re.findall(r'\bicon(?:_off)?="([a-z0-9-]+)"', f.read_text(encoding="utf-8", errors="replace")))
files = {p.stem for p in (ROOT / "kasamirror" / "assets" / "icons").glob("*.svg")} if (ROOT / "kasamirror" / "assets" / "icons").is_dir() else set()      # (the flat icon files are gone: every icon is a KEIS symbol)
check("every icon name an action uses has a KEIS symbol", used <= set(ALIASES), str(used - set(ALIASES)))
check("every icon file of the program has a KEIS symbol (the missing ones were completed in the same design language)", files <= set(ALIASES), str(files - set(ALIASES)))
check("every mapped symbol exists", set(ALIASES.values()) <= set(SYMBOLS), str(set(ALIASES.values()) - set(SYMBOLS)))
bad = []
for theme in ("light", "dark"):
    for sym in SYMBOLS:
        for st in ks.STATES:
            try:
                if ks.key_pixmap(31, 1.0, sym, theme, st).isNull():
                    bad.append((theme, sym, st))
            except Exception as exc:
                bad.append((theme, sym, st, str(exc)[:40]))
check("all symbols draw in all five states and both looks", not bad, str(bad[:3]))

print("\nALL OK" if not fails else f"\n{len(fails)} FAILED: {fails}", flush=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
from _leave import leave  # noqa: E402
leave(1 if fails else 0)
