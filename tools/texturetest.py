# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 KASA Family Apps (Emre Doğan)
"""The theme textures are drawn once and read afterwards (PERFORMANS-GECIKME-01), without phones:  python tools/texturetest.py
What is read back is the very same picture pixel for pixel, a kept picture is not drawn again, a damaged or outdated file is replaced (old versions do not pile up), a cache
that cannot be written only costs the drawing, and a changed drawing cannot go unnoticed (its recipe number has to be raised). The cache of the test is a temporary folder."""
import hashlib
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-tex-")
from PySide6.QtCore import qVersion
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
from kasamirror.arms.icons import frames  # noqa: E402
from kasamirror.arms.workspace import walnut_wood  # noqa: E402
from kasamirror.host import picture_cache  # noqa: E402

fails = []


def check(name, ok, detail=""):
    print(("OK    " if ok else "FAIL  ") + name + (f"  [{detail}]" if detail else ""), flush=True)
    if not ok:
        fails.append(name)


def pixels(image: QImage) -> str:
    image = image.convertToFormat(QImage.Format.Format_RGB32)
    return hashlib.sha256(bytes(image.constBits())).hexdigest()[:16]


RGB = QColor("#b89a5a").rgb()
DRAWINGS = {"walnut-grain": (walnut_wood.grain, walnut_wood._draw_grain, walnut_wood.WIDTH, walnut_wood.HEIGHT),
            f"metal-tile-{RGB:08x}": (lambda: frames._grain(RGB), lambda: frames._draw_grain(RGB), frames.TILE, frames.TILE),
            f"metal-sheet-{RGB:08x}": (lambda: frames._sheet_image(RGB), lambda: frames._draw_sheet(RGB), frames.SHEET_W, frames.SHEET_H)}


def forget():
    walnut_wood.grain.cache_clear()
    walnut_wood.sheet.cache_clear()
    frames.clear_cache()


for name, (get, draw, w, h) in DRAWINGS.items():
    fresh = pixels(draw())
    first = pixels(get())
    kept = list(picture_cache.folder().glob(f"{name}-r*.png"))
    forget()
    again = get()
    check(f"{name}: kept on the first use, and read back the very same pixels", first == fresh and pixels(again) == fresh and len(kept) == 1 and again.format() == QImage.Format.Format_RGB32,
          f"{fresh} {first} {pixels(again)} {len(kept)}")
drawn = []


def counting(width=8, height=8, colour="#102030"):
    drawn.append(1)
    image = QImage(width, height, QImage.Format.Format_RGB32)
    image.fill(QColor(colour))
    return image


a = picture_cache.kept("probe", 1, 8, 8, counting)
b = picture_cache.kept("probe", 1, 8, 8, counting)
check("a kept picture is not drawn again", len(drawn) == 1 and pixels(a) == pixels(b))
file = next(picture_cache.folder().glob("probe-r1-*"))
file.write_bytes(file.read_bytes()[:30])
c = picture_cache.kept("probe", 1, 8, 8, counting)
check("a damaged file is drawn anew and replaced", len(drawn) == 2 and pixels(c) == pixels(a) and not QImage(str(file)).isNull())
picture_cache.kept("probe", 2, 8, 8, lambda: counting(colour="#ffffff"))
check("a new recipe draws anew and removes the old version", len(drawn) == 3 and [p.name for p in picture_cache.folder().glob("probe-*")] == [f"probe-r2-qt{qVersion()}.png"])
picture_cache.kept("probe", 2, 16, 16, lambda: counting(16, 16))
check("a file of the wrong size is not used", len(drawn) == 4)
check("no half-written files are left", not list(picture_cache.folder().glob("*.partial")))
os.environ["LOCALAPPDATA"] = str(Path(tempfile.mkdtemp(prefix="kasa-tex-ro-")) / "a-file")
Path(os.environ["LOCALAPPDATA"]).write_text("not a folder", encoding="ascii")
d = picture_cache.kept("probe", 1, 8, 8, counting)
check("a cache that cannot be written only costs the drawing", len(drawn) == 5 and d.width() == 8)

# ---- a changed drawing must raise its recipe number, or computers would go on showing the picture they kept
PINNED_QT = "6.12.0"
PINNED = {("walnut-grain", 1): "7a8c9c6a443a5857", (f"metal-tile-{RGB:08x}", 1): "37eb13a3977f86ae", (f"metal-sheet-{RGB:08x}", 1): "b60c8a6c6f03f077"}
recipes = {"walnut-grain": walnut_wood.RECIPE, f"metal-tile-{RGB:08x}": frames.RECIPE, f"metal-sheet-{RGB:08x}": frames.RECIPE}
if qVersion() != PINNED_QT:
    print(f"      (drawings are pinned with Qt {PINNED_QT}; this is Qt {qVersion()}: not compared)")
else:
    for name, (_get, draw, _w, _h) in DRAWINGS.items():
        now = pixels(draw())
        check(f"{name}: the drawing is the one recipe {recipes[name]} stands for", PINNED.get((name, recipes[name])) == now, f"now {now}")

# ---- the whole program, whatever it wears: once every look has been shown, a new start draws no texture at all
os.environ["LOCALAPPDATA"] = tempfile.mkdtemp(prefix="kasa-tex-all-")
from PySide6.QtCore import QSettings  # noqa: E402

from kasamirror.arms.icons import IconsArm  # noqa: E402
from kasamirror.arms.language import LanguageArm  # noqa: E402
from kasamirror.arms.workspace import WorkspaceArm, theme  # noqa: E402
from kasamirror.ports import Device  # noqa: E402

made = []
for module, names in ((walnut_wood, ("_draw_grain",)), (frames, ("_draw_grain", "_draw_sheet"))):
    for name in names:
        setattr(module, name, (lambda real, label: lambda *a: (made.append(label), real(*a))[1])(getattr(module, name), name))
forget()
IconsArm()                                     # every icon and surface comes from the icon arm, as in the program
chosen = QSettings(tempfile.mkdtemp() + "/lang.ini", QSettings.Format.IniFormat)
ws = WorkspaceArm(LanguageArm(chosen))
ws.apply_look(app)
ws.set_devices([Device("AAA111", "device", "M1", "Phone A", 36, "phone"), Device("BBB222", "preparing", "M2")])
looks = [key for key, _title in ws.theme_choices()]


def show_every_look():
    for key in looks:
        ws.set_theme(key)
        for _ in range(5):
            app.processEvents()
        ws.window.grab()


show_every_look()
first_round = len(made)
forget()                                       # what a new start of the program knows: nothing but the kept files
made.clear()
show_every_look()
check(f"all {len(looks)} looks: textures are drawn only the first time, a later start reads every one of them", set(looks) >= {theme.WALNUT, theme.RETRO, theme.LIGHT, theme.DARK, theme.SYSTEM}
      and first_round > 0 and made == [], f"first {first_round}, again {made}")
ws.dispose_pictures()

print()
print("ALL OK" if not fails else f"{len(fails)} FAILED: {fails}")
sys.exit(1 if fails else 0)
