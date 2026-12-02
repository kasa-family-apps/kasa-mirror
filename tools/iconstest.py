# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The common icon arm (ORTAK-KEIS-IKON-01), without phones:  python tools/nophone.py iconstest
  * one icon system: no screen outside the icon arm draws an icon (no polyline/arc icon, no SVG renderer, no icon file), and the flat icon files are gone
  * the catalogue is whole: every old name maps to a symbol that exists, every symbol draws in every key state and both looks, bare glyphs draw in every tone
  * the colours come from one place: the light and dark titanium are one metal (the faces are close, the symbol keeps >= 4.5 : 1 in both), tones follow the theme (no stale picture after
    a theme change), the disabled look differs
  * the file-type pictures exist for every kind in both looks
Narrow on purpose: it looks at the icon arm and at the source for stray icon definitions; the screens that use the icons have their own tests."""
import os
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-icons-")
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import IconsArm
from kasamirror.arms.icons.surface import STATES, key_pixmap
from kasamirror.arms.icons.symbols import ALIASES, RED, SYMBOLS
from kasamirror.arms.icons.tones import FIXED, KEY_PALETTE, TONES
from kasamirror.arms.workspace.theme import Look
from kasamirror.ports import icons

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def lum(c: QColor) -> float:
    f = lambda v: (v / 255 / 12.92) if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(c.red()) + 0.7152 * f(c.green()) + 0.0722 * f(c.blue())


def ratio(a: QColor, b: QColor) -> float:
    x, y = sorted((lum(a), lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


# ---- one icon system: no stray icon definitions outside the icon arm
stray = []
pattern = re.compile(r"drawPolyline|drawArc|QSvgRenderer|_stroke_icon|themed_icon|themed_pixmap|\.svg[\"']")
for f in (ROOT / "kasamirror").rglob("*.py"):
    rel = f.relative_to(ROOT / "kasamirror").as_posix()
    if rel.startswith("arms/icons/"):
        continue
    for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
        if pattern.search(line) and not line.lstrip().startswith("#"):
            stray.append(f"{rel}:{n}")
check("no screen draws an icon of its own (no polyline/arc icons, no SVG renderer, no icon files named in code)", not stray, str(stray[:6]))
check("the flat icon files are gone (assets/icons does not exist)", not (ROOT / "kasamirror" / "assets" / "icons").exists())
check("the logo and the application icon are the only pictures left in assets (brand, not interface icons)", {p.name for p in (ROOT / "kasamirror" / "assets").iterdir() if p.is_file()} <= {
    "icon.ico", "logo-256.png", "logo-1024.png", "logo-retro.webp", "engraved-dark.png", "engraved-light.png"})

# ---- the catalogue
IconsArm()
check("every old icon name maps to a symbol that exists", set(ALIASES.values()) <= set(SYMBOLS), str(set(ALIASES.values()) - set(SYMBOLS)))
check("the hub answers for every symbol and every alias", all(icons.has(s) for s in SYMBOLS) and all(icons.symbol_of(a) in SYMBOLS for a in ALIASES))
bad = [(s, t, st) for s in SYMBOLS for t in ("light", "dark") for st in STATES if key_pixmap(31, 1.0, s, t, st).isNull()]
check("every symbol draws as a key in every state in both looks", not bad, str(bad[:3]))
look = Look(app)
bad = []
for mode in ("light", "dark"):
    look.choose(mode)
    for s in SYMBOLS:
        for tone in list(TONES) + list(FIXED):
            if icons.glyph_pixmap(s, 20, tone).isNull():
                bad.append((s, tone, mode))
check("every symbol draws bare in every tone in both looks", not bad, str(bad[:3]))

# ---- colours from one place
for th in ("light", "dark"):
    p = KEY_PALETTE[th]
    check(f"[{th}] the symbol keeps >= 4.5 : 1 on the key face", ratio(QColor(p["f1"]), QColor(p["gl"])) >= 4.5, f"{ratio(QColor(p['f1']), QColor(p['gl'])):.1f}")
faces = ratio(QColor(KEY_PALETTE["light"]["f1"]), QColor(KEY_PALETTE["dark"]["f1"]))
check("the light and the dark titanium are one metal: the faces are within 3 : 1 of each other (the first palette was 4.4 : 1)", faces <= 3.0, f"{faces:.2f}")
look.choose("light")
img_l = icons.glyph_pixmap("close", 24, "text", 1.0).toImage()
look.choose("dark")
img_d = icons.glyph_pixmap("close", 24, "text", 1.0).toImage()
from collections import Counter  # noqa: E402
ink = lambda im: Counter(im.pixelColor(x, y).rgb() & 0xFFFFFF for x in range(24) for y in range(24) if im.pixelColor(x, y).alpha() > 240).most_common(1)[0][0]      # noqa: E731
check("a bare symbol follows the theme (no stale picture after a theme change)", ink(img_l) != ink(img_d))
check("the disabled look of a tone differs from its normal look", icons.glyph_pixmap("close", 24, "text", 1.0, True).toImage() != img_d)
check("a symbol on a dark plate and the colour of success do not change with the theme", icons.tone_color("on_plate") == QColor(FIXED["on_plate"]) and icons.tone_color("success") == QColor(FIXED["success"]))
check("the red mark belongs to the two record symbols only", RED == {"record", "stop"})

# ---- file-type pictures
kinds = ("dir", "image", "video", "audio", "doc", "archive", "apk", "file")
bad = []
for mode in ("light", "dark"):
    look.choose(mode)
    for k in kinds:
        ic = icons.folder_icon(20) if k == "dir" else icons.file_icon(k, 20)
        if ic.isNull() or ic.pixmap(20, 20).isNull():
            bad.append((k, mode))
check("the file-type pictures exist for every kind in both looks", not bad, str(bad))

print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
